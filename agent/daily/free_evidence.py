"""D-111 free evidence for the morning bundle: IEX HIST prices, GDELT metadata, Benzinga metadata, paper holdings.

Live calls run only when the morning wrapper has set INVEST_AGENT_DAILY_BOX_ENV=1 (or a caller passes fixtures).
Alpaca SIP bars are compared in memory and then dropped. The stored flag is status plus the relative difference.
Benzinga headlines are dropped by agent.broker.news.metadata_only before anything is returned.

The IEX path also keeps a multi-day close series (last 60 cached sessions when they exist, at least 20 expected)
for holdings symbols and for universe symbols that already carry a ticker or resolve through the SEC ticker map.
That series is IEX only. The SIP cross-check stays on the latest session.
On a box-env run the cache is filled forward from its last session (`iex_hist.ensure_recent`) before it is read.
The morning run does not download a history when the cache is empty, and it does not store the pcap.

SEC fails-to-deliver remains the offline check of IEX (D-095). This module does not download it.
Fed H.10/H.15 are read from the DDP adapter cache, and fetched on a box-env run only when the cache is empty.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ..adapters import gdelt as G
from ..broker.ledger import DEFAULT as BROKER_LEDGER_DEFAULT, PORTFOLIO_ID, BrokerLedger
from ..broker.news import evidence_item as benzinga_evidence, metadata_only
from ..debate.day_packet import calendar_block, calendar_for

NY = ZoneInfo("America/New_York")
REL_DIFF_MAX = 0.005
SERIES_MIN_DAYS = 20
SERIES_PREFERRED_DAYS = 60
GDELT_QUERY_ID = "macro"
GDELT_QUERY = "(\"Federal Reserve\" OR ECB OR FOMC)"   # phrase-quoted (28 Oct night)
# 2 Nov 2026: GDELT answered 429 to the first request of a run and even after 45 s idle (shared egress); the old
# 5/10 s backoff ran out in ~15 s. Gate matches the adapter's 10 s; backoff now spans ~4 minutes before giving up.
GDELT_GATE_S = 10.0
GDELT_BACKOFF_S = (15.0, 30.0, 60.0, 120.0)
GDELT_ATTEMPTS = 5
GDELT_CACHE_DIR = ("data-cache", "gdelt")   # under base; gitignored. Metadata rows only (adapter KEEP fields)
_CALENDAR_GAP_NAMES = ("bls", "earnings_8k", "fed_press", "ecb_press")
# Always in the IEX price set, held or not. MAC r2 (28 Oct 2026) abstained with UST/FX citeable but no duration or FX
# vehicle in the packet: TLT/IEF = long/intermediate Treasury duration, FXE = EUR/USD, UUP = broad USD.
MACRO_VEHICLE_SYMBOLS = ("TLT", "IEF", "FXE", "UUP")


def _aware(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def _le(ts: str | None, cutoff: str) -> bool:
    if not ts:
        return False
    try:
        return _aware(ts) <= _aware(cutoff)
    except ValueError:
        return False


def session_available_at(session: str) -> str:
    """Conservative publication time: midnight America/New_York on the next calendar day."""
    y, m, d = map(int, session.split("-"))
    nxt = date(y, m, d) + timedelta(days=1)
    return datetime(nxt.year, nxt.month, nxt.day, tzinfo=NY).isoformat()


def available_sessions(days: list[str], as_of: str, cutoff: str) -> list[str]:
    ok = []
    for d in days:
        if d > as_of:
            continue
        try:
            avail = session_available_at(d)
        except ValueError:
            continue
        if _le(avail, cutoff):
            ok.append(d)
    return sorted(set(ok))


def choose_session(days: list[str], as_of: str, cutoff: str) -> str | None:
    ok = available_sessions(days, as_of, cutoff)
    return ok[-1] if ok else None


def cross_check(iex_close: float, sip_close: float | None) -> dict:
    """Compare one IEX close with one in-memory SIP close. The SIP close is not copied into the result."""
    out = {"status": "unchecked", "threshold": REL_DIFF_MAX, "rel_diff": None, "feed": None}
    if sip_close is None or not iex_close:
        return out
    rel = abs(float(sip_close) - float(iex_close)) / abs(float(iex_close))
    out.update(status="fail" if rel > REL_DIFF_MAX else "pass", rel_diff=rel, feed="sip")
    return out


def price_records(session: str, bars: dict, sip: dict | None, cutoff: str) -> list[dict]:
    avail = session_available_at(session)
    if not _le(avail, cutoff):
        return []
    out = []
    for sym in sorted(bars):
        bar = bars[sym] or {}
        close = bar.get("close")
        if close is None or float(close) <= 0:
            continue
        sip_close = None if sip is None else sip.get(sym)
        out.append({"symbol": sym, "session": session, "close": float(close), "trades": bar.get("trades"),
                    "available_at": avail, "price_validation": cross_check(float(close), sip_close)})
    return out


def iex_symbol(symbol: str) -> str | None:
    """Class shares (BRK.B) stay. Crypto pairs such as ETHUSD are not IEX names."""
    s = str(symbol or "").upper().replace("/", "")
    compact = s.replace(".", "").replace("-", "")
    if compact.isalpha() and 1 <= len(compact) <= 5:
        return s
    return None


def equity_symbols(holdings: dict | None) -> list[str]:
    if not holdings:
        return []
    out = []
    for p in holdings.get("positions") or []:
        s = iex_symbol(p.get("symbol") or "")
        if s:
            out.append(s)
    return sorted(set(out))


def _row_symbol(row: dict, ticker_by_cik: dict | None) -> str | None:
    for key in ("ticker", "symbol"):
        sym = iex_symbol(row.get(key) or "")
        if sym:
            return sym
    for t in row.get("tickers") or []:
        sym = iex_symbol(t)
        if sym:
            return sym
    cik = row.get("cik")
    if ticker_by_cik and cik is not None:
        try:
            mapped = ticker_by_cik.get(int(cik))
        except (TypeError, ValueError):
            mapped = None
        if mapped:
            return iex_symbol(mapped)
    return None


def series_symbols(holdings: dict | None, universe: list | None = None, ticker_by_cik: dict | None = None) -> list[str]:
    """Holdings equity names plus universe names that already have a ticker or a CIK match."""
    out = set(equity_symbols(holdings))
    for row in universe or []:
        if not isinstance(row, dict):
            continue
        sym = _row_symbol(row, ticker_by_cik)
        if sym:
            out.add(sym)
    return sorted(out)


def unresolved_universe(universe: list | None, ticker_by_cik: dict | None) -> list:
    missing = []
    for row in universe or []:
        if not isinstance(row, dict):
            continue
        if _row_symbol(row, ticker_by_cik):
            continue
        missing.append(row.get("cik") if row.get("cik") is not None else row.get("name") or "?")
    return missing


def parse_ticker_map(body: bytes) -> dict[int, str]:
    """SEC company_tickers.json -> {cik: ticker}. Titles are dropped."""
    # Known gap: SEC omits CIK 34088 (XOM) from company_tickers; the 10-Q/10-K cover-page fallback resolves it (2026-11-02:
    # XOM priced). CIK 1618921 (WBA) went private in 2025 (no filing within COVER_MAX_AGE_D) and stays unmapped on
    # purpose: no guessed override, the gap line names it.
    data = json.loads(body)
    rows = data.values() if isinstance(data, dict) else data
    out = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        cik = row.get("cik_str", row.get("cik"))
        tic = row.get("ticker")
        if cik is None or not tic:
            continue
        sym = iex_symbol(str(tic).replace("-", "."))  # SEC writes BRK-B; IEX/Alpaca write BRK.B
        if not sym:
            continue
        try:
            out.setdefault(int(cik), sym)  # SEC lists the primary line first; later rows are preferreds/OTC lines
        except (TypeError, ValueError):
            continue
    return out


def iex_series(symbols: list[str], sessions: list[str], load, n: int = SERIES_PREFERRED_DAYS) -> dict[str, list]:
    """Last n IEX closes per symbol. `load(session)` returns the day map. No SIP field is accepted or stored."""
    chosen = list(sessions)[-n:]
    out = {s: [] for s in symbols}
    for sess in chosen:
        bars = load(sess) or {}
        avail = session_available_at(sess)
        for s in symbols:
            bar = bars.get(s)
            if not isinstance(bar, dict):
                continue
            close = bar.get("close")
            if close is None or float(close) <= 0:
                continue
            row = {"session": sess, "close": float(close), "trades": bar.get("trades"), "available_at": avail}
            if bar.get("high") is not None and bar.get("low") is not None:
                row["high"], row["low"] = float(bar["high"]), float(bar["low"])
            out[s].append(row)
    return {s: rows for s, rows in out.items() if rows}


def series_payload(by_symbol: dict) -> list[dict]:
    return [{"symbol": s, "closes": rows} for s, rows in sorted(by_symbol.items())]


def _tool(oid, tool, label, value, unit, available_at, sources, meta=None):
    return {"output_id": oid, "tool": tool, "label": label, "value": value, "unit": unit, "inputs": [],
            "sources": sources, "available_at": available_at, "null_reason": None, "meta": meta or {}}


def _fed_slug(name: str) -> str:
    """H.15 RIFSPFF_N.B -> RIFSPFF. H.10 RXI$US_N.B.EU -> RXIUS-EU (the country suffix keeps ids unique; '$' dropped)."""
    head, _, tail = name.partition("_N")
    slug = head.replace(".", "").replace("$", "")
    suffix = tail[2:].lstrip(".") if tail.startswith(".B") else ""
    return f"{slug}-{suffix}" if suffix else slug


def fed_rows(parsed: dict, release: str, cutoff: str, n: int = SERIES_PREFERRED_DAYS) -> list[dict]:
    """Allowlisted DDP series -> latest point plus a short path. Points after the cutoff are dropped."""
    if release not in ("H10", "H15"):
        raise ValueError(release)
    prefix = "T:fx:fed_h10:" if release == "H10" else "T:rates:fed_h15:"
    tool = "fx" if release == "H10" else "rates"
    outs = []
    for name, spec in sorted((parsed or {}).items()):
        pts = []
        for day, val in sorted((spec.get("obs") or {}).items()):
            try:
                avail = session_available_at(day)
            except ValueError:
                continue
            if not _le(avail, cutoff):
                continue
            try:
                pts.append({"session": day, "value": float(val), "available_at": avail})
            except (TypeError, ValueError):
                continue
        if not pts:
            continue
        tail = pts[-n:]
        slug = _fed_slug(name)
        last = tail[-1]
        outs.append(_tool(f"{prefix}{slug}:{last['session']}", tool, f"Fed {release} {slug}", last["value"],
                          spec.get("unit") or "value", last["available_at"], ["fed_ddp"],
                          {"series": name, "release": release, "desc": spec.get("desc") or ""}))
        outs.append(_tool(f"{prefix}series:{slug}", tool, f"Fed {release} {slug} series",
                          [{"session": p["session"], "value": p["value"]} for p in tail], "series",
                          last["available_at"], ["fed_ddp"],
                          {"series": name, "release": release, "sessions": len(tail)}))
    return outs


def _latest_zip(cache: Path, rel: str) -> Path | None:
    if not cache.exists():
        return None
    files = sorted(p for p in cache.glob(f"{rel}_*.zip") if p.is_file())
    return files[-1] if files else None


FED_ZIP_MAX_AGE_S = 6 * 3600   # same-day refetch: H.15 for the prior session posts ~16:15 New York time


def _zip_day(path: Path) -> str:
    return path.stem.split("_", 1)[-1]


def load_fed(cutoff: str, *, fetch: bool = False, cache: Path | None = None) -> tuple[list, list]:
    """Read H.15 then H.10. A missing package is a gap. Network only when fetch=True and the cache has no zip."""
    from ..adapters import fed_ddp as F
    root = cache or F.CACHE
    outs, gaps = [], []
    for rel in ("H15", "H10"):
        path = _latest_zip(root, rel)
        # 28 Oct night: a zip from an earlier day no longer blocks the fetch (the 28 Oct packets kept the 26 Oct H.15
        # session although DDP had 27 Oct). The old zip stays the fallback when the fetch fails.
        if fetch and (path is None or _zip_day(path) < datetime.now().date().isoformat()
                      or time.time() - path.stat().st_mtime > FED_ZIP_MAX_AGE_S):
            try:
                same_day = path is not None and _zip_day(path) == datetime.now().date().isoformat()
                path = F.fetch(rel, refresh=True) if same_day else F.fetch(rel)
            except Exception:
                pass
        tag = rel.lower()
        if path is None:
            gaps.append(f"fed_{tag}: no package")
            continue
        try:
            parsed = F.parse(path, rel)
        except Exception:
            gaps.append(f"fed_{tag}: unreadable")
            continue
        rows = fed_rows(parsed, rel, cutoff)
        if not rows:
            gaps.append(f"fed_{tag}: no observation at or before the cutoff")
        outs.extend(rows)
    return outs, gaps


NYFED_PREFIX = "T:rates:nyfed:"
NYFED_RATE_TYPES = ("SOFR", "EFFR", "OBFR", "TGCR", "BGCR")


def nyfed_rows(parsed: dict, cutoff: str, n: int = SERIES_PREFERRED_DAYS) -> list[dict]:
    """NY Fed reference rates (D-118) -> per type: latest level (meta: percentiles, volume, target range, revised) and
    a short series. SOFRAI -> latest 30/90/180-day averages and index. Points not available by the cutoff are dropped."""
    from ..adapters import nyfed_markets as N
    outs = []
    for t in NYFED_RATE_TYPES + ("SOFRAI",):
        pts = [r for r in (parsed or {}).get(t) or [] if _le(r.get("available_at"), cutoff)]
        if not pts:
            continue
        tail = pts[-n:]
        last = tail[-1]
        slug = t.lower()
        base_meta = {"type": t, "effective_date": last["date"], "revised": last.get("revised", False),
                     "notice": N.NOTICE, "is_probability": False}
        if t == "SOFRAI":
            for k in ("avg30", "avg90", "avg180"):
                if k in last:
                    outs.append(_tool(f"{NYFED_PREFIX}sofr_{k}:{last['date']}", "rates",
                                      f"NY Fed SOFR {k[3:]}-day compounded average", last[k], "percent",
                                      last["available_at"], ["nyfed_markets"],
                                      {**base_meta, "note": "backward-looking realised average, not an expectation"}))
            if "index" in last:
                outs.append(_tool(f"{NYFED_PREFIX}sofr_index:{last['date']}", "rates", "NY Fed SOFR Index", last["index"],
                                  "index", last["available_at"], ["nyfed_markets"], base_meta))
            continue
        if "rate" not in last:
            continue
        meta = {**base_meta, **{k: last[k] for k in ("p1", "p25", "p75", "p99", "volume_bn", "target_from", "target_to")
                                if k in last}}
        outs.append(_tool(f"{NYFED_PREFIX}{slug}:{last['date']}", "rates", f"NY Fed {t} (published rate)", last["rate"],
                          "percent", last["available_at"], ["nyfed_markets"], meta))
        series = [{"session": r["date"], "value": r["rate"]} for r in tail if "rate" in r]
        outs.append(_tool(f"{NYFED_PREFIX}series:{slug}", "rates", f"NY Fed {t} series", series, "series",
                          last["available_at"], ["nyfed_markets"], {**base_meta, "sessions": len(series)}))
        if t == "EFFR":
            outs.append(_tool(f"{NYFED_PREFIX}series:target_range", "rates", "FOMC target range (from NY Fed EFFR rows)",
                              [{"session": r["date"], "from": r["target_from"], "to": r["target_to"]} for r in tail
                               if "target_from" in r and "target_to" in r], "series", last["available_at"],
                              ["nyfed_markets"], {**base_meta, "note": "realised range in force on each date"}))
    return outs


def load_nyfed(cutoff: str, *, fetch: bool = False, cache: Path | None = None) -> tuple[list, list]:
    """NY Fed reference rates (D-118). Reads the latest cached day; network only when fetch=True and today's file is
    missing. A missing or unreadable file is a gap."""
    from ..adapters import nyfed_markets as N
    path = None
    if fetch:
        try:
            path = N.fetch(cache=cache)
        except Exception:
            path = None
    if path is None:
        path = N.latest_cached(cache)
    if path is None:
        return [], ["nyfed: no reference-rate file (fetch runs only on the box env)"]
    try:
        parsed = N.parse(path.read_bytes())
    except Exception:
        return [], ["nyfed: reference-rate file unreadable"]
    rows = nyfed_rows(parsed, cutoff)
    gaps = [] if rows else ["nyfed: no reference rate available at or before the cutoff"]
    return rows, gaps


def positions_from_api(rows) -> list[dict]:
    """Keep quantity and average entry (own-account records). Drop marks and last prices."""
    out = []
    for p in rows or []:
        sym = str(p.get("symbol") or "").replace("/", "")
        if not sym or p.get("qty") in (None, ""):
            continue
        avg = p.get("avg_entry_price")
        out.append({"symbol": sym, "qty": float(p["qty"]),
                    "avg_cost": float(avg) if avg not in (None, "") else None})
    return out


def holdings_from_ledger(path: Path) -> dict | None:
    if not path.exists():
        return None
    st = BrokerLedger(path).state()
    if not st.get("open"):
        return None
    positions = []
    for sym, p in sorted(st["positions"].items()):
        qty = float(p["qty"])
        positions.append({"symbol": sym, "qty": qty, "avg_cost": (p["cost"] / qty) if qty else None})
    return {"portfolio_id": PORTFOLIO_ID, "source": "broker_ledger", "cash": float(st["cash"]), "positions": positions}


def ledger_path(base: Path) -> Path | None:
    local = Path(base) / "studies" / "paper" / "broker_ALPACA-PAPER-001.jsonl"
    if local.exists():
        return local
    # D-170: DEFAULT is a module constant of agent.broker.ledger, not a class attribute (the old
    # `BrokerLedger.DEFAULT` raised AttributeError in rehearsal bases that have no local broker ledger).
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1" and BROKER_LEDGER_DEFAULT.exists():
        return BROKER_LEDGER_DEFAULT
    return None


POLYMARKET_SLACK_S = 900     # a snapshot retrieved up to 15 min after the cutoff is used and flagged


def policy_odds_market(cutoff: str, *, fetch_live: bool = False, fetch=None, cache: Path | None = None):
    """-> (block, outputs, gaps). Polymarket meeting buckets as T:odds:polymarket:<bank>:<YYYY-MM>:<bucket> (p) plus
    :expected_change_bp and :sum_of_mids. Retrieval time is the observation time."""
    from ..adapters import polymarket as PM
    gaps = []
    snap = None
    if fetch_live:
        try:
            snap = (fetch or PM.fetch)(cache=cache) if cache is not None else (fetch or PM.fetch)()
        except Exception:
            gaps.append("polymarket: public API fetch failed; cached snapshot used if any")
    cut = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
    if snap is not None:
        lag = (datetime.fromisoformat(snap["retrieved_at"]) - cut).total_seconds()
        if lag > POLYMARKET_SLACK_S:
            snap = None
    if snap is None:
        snap = PM.latest_cached(cache, at_or_before=cutoff)
    if snap is None:
        return {"status": "unavailable", "label": PM.LABEL}, [], gaps + ["polymarket: no snapshot at the cutoff"]
    lag = (datetime.fromisoformat(snap["retrieved_at"]) - cut).total_seconds()
    avail = snap["retrieved_at"] if lag <= 0 else cutoff
    outs, keys = [], []
    for m in snap["meetings"]:
        base = f"{PM.PREFIX}{m['bank']}:{m['meeting']}"
        common = {"is_probability": True, "kind": "prediction_market_implied", "label_note": PM.LABEL,
                  "event_id": m["event_id"], "event_slug": m["event_slug"], "event_title": m["event_title"],
                  "retrieved_at": snap["retrieved_at"], "retrieved_after_cutoff_s": max(0, round(lag)),
                  "sum_of_mids": m["sum_of_mids"], "n_usable": m["n_usable"]}
        for b in m["buckets"]:
            oid = f"{base}:{b['bucket']}"
            outs.append({"output_id": oid, "tool": "odds", "label": f"{m['event_title']} {b['label']} (Polymarket)",
                         "value": b["p"], "unit": "probability", "inputs": [], "sources": ["polymarket"],
                         "available_at": avail, "null_reason": None if b["p"] is not None else "book too wide or empty",
                         "meta": {**common, **{k: b[k] for k in ("change_bp", "market_id", "condition_id", "bid", "ask",
                                                                "mid", "spread", "last", "liquidity_usd", "volume_usd",
                                                                "updated_at", "thin")}}})
            keys.append(oid)
        for name, val, unit in (("expected_change_bp", m["expected_change_bp"], "bp"),
                                ("sum_of_mids", m["sum_of_mids"], "ratio")):
            oid = f"{base}:{name}"
            outs.append({"output_id": oid, "tool": "odds", "label": f"{m['event_title']} {name} (Polymarket, derived)",
                         "value": val, "unit": unit, "inputs": [k for k in keys if k.startswith(base + ":")],
                         "sources": ["polymarket"], "available_at": avail, "null_reason": None,
                         "meta": {**common, "is_probability": False,
                                  "note": "50+ bp buckets counted as 50 bp (magnitude lower bound)"}})
            keys.append(oid)
    if lag > 0:
        gaps.append(f"polymarket: snapshot retrieved {round(lag)} s after the cutoff (flagged on every key)")
    block = {"status": "ok", "label": PM.LABEL, "retrieved_at": snap["retrieved_at"], "licence": PM.LICENCE,
             "meetings": snap["meetings"], "keys": keys}
    return block, outs, gaps


def gdelt_evidence(body: bytes, retrieved_at: str, cutoff: str) -> dict | None:
    rows = [r for r in G.parse_artlist(body) if _le(r.get("seendate"), cutoff)]
    if not rows:
        return None
    ev = G.to_evidence(GDELT_QUERY_ID, GDELT_QUERY, rows, "daily", retrieved_at)
    ev["kind"] = "news"
    ev["available_at"] = max(r["seendate"] for r in rows)
    return ev


def gdelt_cache_root(base: Path) -> Path:
    return Path(base).joinpath(*GDELT_CACHE_DIR)


def save_gdelt_cache(base: Path, as_of: str, url: str, body: bytes, retrieved_at: str) -> Path | None:
    """Keep the parsed METADATA rows of a successful ArtList call so a later freeze on the same day (repack, or a
    run that meets HTTP 429) can cite them. Article text is never fetched; only the adapter's KEEP fields are kept."""
    rows = G.parse_artlist(body)
    if not rows:
        return None
    stamp = _aware(retrieved_at).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = gdelt_cache_root(base) / as_of / f"artlist_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"schema": "gdelt_artlist_cache/1", "query_id": GDELT_QUERY_ID, "query": GDELT_QUERY,
                               "url": url, "retrieved_at_utc": _aware(retrieved_at).astimezone(timezone.utc).isoformat(),
                               "label": G.LABEL, "rows": rows}, indent=1, sort_keys=True))
    return out


# D-137: when no same-day cache exists, the freeze may cite the newest cache of the previous N calendar days (weekend,
# holiday or a fully 429 morning). Rows stay point-in-time (seendate <= cutoff) and the gap names the stale age.
GDELT_STALE_DAYS = 3


def latest_gdelt_cache(base: Path, as_of: str, cutoff: str, lookback_days: int = 0) -> dict | None:
    """Newest cache retrieved at or before the cutoff for GDELT_QUERY: same day first, then up to `lookback_days`
    earlier calendar days. The returned dict carries `file`, `cache_day` and `stale_days` (0 = same day)."""
    from datetime import date as _date, timedelta as _td
    day0 = _date.fromisoformat(as_of)
    for back in range(0, max(0, int(lookback_days)) + 1):
        day = (day0 - _td(days=back)).isoformat()
        d = gdelt_cache_root(base) / day
        if not d.exists():
            continue
        for p in sorted(d.glob("artlist_*.json"), reverse=True):
            try:
                j = json.loads(p.read_text())
            except ValueError:
                continue
            if (j.get("schema") == "gdelt_artlist_cache/1" and j.get("query") == GDELT_QUERY
                    and _le(j.get("retrieved_at_utc"), cutoff)):
                j["file"] = p.name
                j["cache_day"] = day
                j["stale_days"] = back
                return j
    return None


def gdelt_evidence_from_cache(cache: dict, cutoff: str) -> dict | None:
    rows = [r for r in cache.get("rows") or [] if _le(r.get("seendate"), cutoff)]
    if not rows:
        return None
    ev = G.to_evidence(GDELT_QUERY_ID, GDELT_QUERY, rows, f"cache:{cache.get('file')}", cache["retrieved_at_utc"])
    ev["kind"] = "news"
    ev["available_at"] = max(r["seendate"] for r in rows)
    ev["content"]["retrieved_at_utc"] = cache["retrieved_at_utc"]
    return ev


def fetch_gdelt(fetcher, url, *, sleep=time.sleep, clock=time.monotonic, attempts: int = GDELT_ATTEMPTS,
                gate_s: float = GDELT_GATE_S, backoff=GDELT_BACKOFF_S):
    """One GDELT call per gate_s. HTTP 429 sleeps through backoff and tries again. Other failures return at once."""
    gate = G.RateGate(gate_s, clock=clock, sleep=sleep)
    last = None
    for i in range(attempts):
        gate.wait()
        last = fetcher(url, attempts=1)
        if getattr(last, "status", None) == "ok" and getattr(last, "body", None):
            return last
        if getattr(last, "http_status", None) != 429 or i == attempts - 1:
            return last
        sleep(backoff[min(i, len(backoff) - 1)])
    return last


def benzinga_rows(items, cutoff: str) -> list[dict]:
    return [r for r in metadata_only(items) if _le(r.get("time"), cutoff)]


def empty_free_evidence(as_of: str, gaps: list | None = None) -> dict:
    return {"schema": "free_evidence/1", "prices": [], "price_series": [], "news": [], "holdings": None,
            "fed_outputs": [], "calendar": calendar_block(as_of, {}), "gaps": list(gaps or [])}


def _gap(gaps: list, label: str):
    gaps.append(label)


def _try_alpaca_creds():
    from ..broker import guard
    return guard.load_credentials()


def _sip_closes(symbols: list[str], session: str, creds) -> dict:
    from ..broker.market_data import AlpacaData
    data = AlpacaData(creds, feed="sip")
    closes = {}
    for i in range(0, len(symbols), 50):
        chunk = symbols[i:i + 50]
        bars = data.stock_bars(chunk, start=session, end=session, timeframe="1Day", limit=1000)
        for sym, rows in (bars or {}).items():
            if rows and rows[-1].get("c") is not None:
                closes[sym] = float(rows[-1]["c"])
    return closes


def _benzinga_items(symbols: list[str], creds):
    from ..broker.market_data import AlpacaData
    if not symbols:
        return []
    return AlpacaData(creds).news(symbols[:50], limit=30)


def _live_positions(creds):
    from ..broker.alpaca_paper import AlpacaPaper
    paper = AlpacaPaper(creds)
    acct = paper.account()
    rows = paper.positions()
    cash = acct.get("cash") if isinstance(acct, dict) else None
    return {"portfolio_id": PORTFOLIO_ID, "source": "alpaca_paper_positions",
            "cash": float(cash) if cash not in (None, "") else None,
            "positions": positions_from_api(rows)}


def _ticker_map(universe, fetcher, ticker_by_cik):
    """-> (map, gap or None). Titles from the SEC file are not returned."""
    if ticker_by_cik is not None:
        return ticker_by_cik, None
    if not universe or not unresolved_universe(universe, {}):
        return {}, None
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") != "1":
        return {}, ("prices: universe symbols unresolved without a ticker map; "
                    "series covers holdings and any ticker already on the universe row")
    try:
        from ..sources import SEC_TICKERS_URL
        got = fetcher(SEC_TICKERS_URL, attempts=1)
        if getattr(got, "status", None) == "ok" and got.body:
            m = parse_ticker_map(got.body)
            try:
                m.update(cover_page_tickers(unresolved_universe(universe, m), fetcher))
            except Exception:
                pass
            return m, None
    except Exception:
        pass
    return {}, "prices: SEC ticker map unavailable; series covers holdings and any ticker already on the universe row"


COVER_MAX_AGE_D = 400      # a cover page older than this (e.g. a company taken private) is not trusted for a live ticker
COVER_MAX_CIKS = 5
_COVER_RX = re.compile(r'name="dei:TradingSymbol"[^>]*>\s*([A-Za-z.\-]{1,6})\s*<', re.I)


def cover_page_symbol(html: str) -> str | None:
    """First dei:TradingSymbol on an inline-XBRL 10-Q/10-K cover page (the common-stock line comes first)."""
    m = _COVER_RX.search(html or "")
    return iex_symbol(m.group(1).replace("-", ".")) if m else None


def cover_page_tickers(ciks, fetcher, *, today: date | None = None) -> dict[int, str]:
    """Fallback for CIKs that SEC company_tickers.json omits (28 Oct 2026: CIK 34088). Reads the issuer's own latest
    10-Q/10-K cover page (dei:TradingSymbol, SEC public filing). Skipped when that filing is older than COVER_MAX_AGE_D
    (delisted or private issuers stay unresolved). Two SEC requests per CIK, at most COVER_MAX_CIKS CIKs."""
    today = today or datetime.now(timezone.utc).date()
    out = {}
    for cik in [c for c in ciks if isinstance(c, int)][:COVER_MAX_CIKS]:
        got = fetcher(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", attempts=1)
        if getattr(got, "status", None) != "ok" or not got.body:
            continue
        rec = (json.loads(got.body).get("filings") or {}).get("recent") or {}
        for i, form in enumerate(rec.get("form") or []):
            if form not in ("10-Q", "10-K"):
                continue
            filed = date.fromisoformat(rec["filingDate"][i])
            if (today - filed).days > COVER_MAX_AGE_D:
                break
            acc = rec["accessionNumber"][i].replace("-", "")
            doc = rec["primaryDocument"][i]
            h = fetcher(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}", attempts=1)
            if getattr(h, "status", None) == "ok" and h.body:
                sym = cover_page_symbol(h.body.decode("utf-8", "replace"))
                if sym:
                    out[cik] = sym
            break
    return out


def collect_live(base: Path, as_of: str, fetcher, cutoff: str, *,
                 iex_days=None, iex_load=None, holdings=None, creds=None, universe=None,
                 ticker_by_cik=None, fed_loader=None, nyfed_loader=None, gdelt_sleep=time.sleep, gdelt_clock=time.monotonic,
                 macro_vehicles=MACRO_VEHICLE_SYMBOLS, extras=True, bls_fetch=None, store_rows=None) -> dict:
    """Best-effort. A missing source becomes a gap, never an exception for the morning run."""
    gaps: list[str] = []
    # D-139: the Polymarket snapshot is taken first, before GDELT retries and the SEC/IEX pulls, so its observation
    # time sits seconds (not minutes) after the cutoff. A failure here falls back to the later in-block fetch.
    pm_early = None
    if extras and os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
        try:
            from ..adapters import polymarket as PM
            pm_early = PM.fetch()
        except Exception:
            pm_early = None
    if holdings is None:
        path = ledger_path(base)
        holdings = holdings_from_ledger(path) if path else None
        if holdings is None:
            _gap(gaps, "holdings: paper ledger not found")
    if creds is None:
        try:
            creds = _try_alpaca_creds()
        except Exception:
            creds = None
            _gap(gaps, "alpaca: credentials not configured")
    if creds is not None:
        try:
            live = _live_positions(creds)
            if holdings and live.get("cash") is None:
                live["cash"] = holdings.get("cash")
            holdings = live
        except Exception:
            _gap(gaps, "alpaca: positions unavailable; ledger kept when present")
    ticker_map, ticker_gap = _ticker_map(universe, fetcher, ticker_by_cik)
    if ticker_gap:
        _gap(gaps, ticker_gap)
    elif unresolved_universe(universe, ticker_map):
        _gap(gaps, "prices: universe CIKs unresolved after the SEC ticker map and the 10-Q/10-K cover-page fallback: "
                   + ",".join(str(c) for c in unresolved_universe(universe, ticker_map))
                   + f" (no current ticker; e.g. no 10-Q/10-K within {COVER_MAX_AGE_D} d = delisted or private); "
                     "series covers the names that resolved")
    symbols = sorted(set(series_symbols(holdings, universe, ticker_map)) | set(macro_vehicles or ()))
    by: dict = {}
    series_window: list[str] = []
    prices: list[dict] = []
    price_series: list[dict] = []
    if not symbols:
        _gap(gaps, "prices: no equity symbols in the paper book or the universe")
    else:
        try:
            from ..prices import iex_hist
            if iex_days is None and os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
                refresh = iex_hist.ensure_recent(as_of, fetch=True)
                for err in (refresh.get("errors") or []) + (refresh.get("pending") or []):
                    _gap(gaps, "prices: IEX HIST " + err)
            days = list(iex_days() if iex_days else iex_hist.cached_days())
            load = iex_load or iex_hist.load_day
            sessions = available_sessions(days, as_of, cutoff)
            session = sessions[-1] if sessions else None
            if not session:
                _gap(gaps, "prices: no IEX session available at the cutoff")
            else:
                bars = load(session) or {}
                picked = {s: bars[s] for s in symbols if isinstance(bars.get(s), dict) and bars[s].get("close")}
                missing = [s for s in symbols if s not in picked]
                if missing:
                    _gap(gaps, "prices: no IEX bar for " + ",".join(missing))
                sip = None
                if creds is not None and picked:
                    try:
                        sip = _sip_closes(list(picked), session, creds)
                    except Exception:
                        sip = None
                        _gap(gaps, "alpaca_sip: unavailable")
                prices = price_records(session, picked, sip, cutoff)
                del sip
                series_window = list(sessions)[-SERIES_PREFERRED_DAYS:]
                try:
                    by = iex_series(symbols, sessions, load)
                except Exception:
                    by = {}
                    _gap(gaps, "prices: IEX series unreadable")
                else:
                    for sym in symbols:
                        rows = by.get(sym) or []
                        if not rows:
                            _gap(gaps, "prices: no IEX series for " + sym)
                        elif len(rows) < SERIES_MIN_DAYS:
                            _gap(gaps, f"prices: IEX series has {len(rows)} sessions for {sym} "
                                 f"(need at least {SERIES_MIN_DAYS}, prefer {SERIES_PREFERRED_DAYS})")
                    price_series = series_payload(by)
        except Exception:
            _gap(gaps, "prices: IEX cache unavailable")
    news = []
    try:
        url = G.artlist_url(GDELT_QUERY, timespan="1d", maxrecords=25)
        got = fetch_gdelt(fetcher, url, sleep=gdelt_sleep, clock=gdelt_clock)
        live_ok = getattr(got, "status", None) == "ok" and bool(getattr(got, "body", None))
        if live_ok:
            try:
                save_gdelt_cache(base, as_of, url, got.body, cutoff)
            except Exception:
                pass
        cached = None if live_ok else latest_gdelt_cache(base, as_of, cutoff, lookback_days=GDELT_STALE_DAYS)
        cached_ev = gdelt_evidence_from_cache(cached, cutoff) if cached else None
        if cached_ev:
            stale = int(cached.get("stale_days") or 0)
            cached_ev["content"]["stale_days"] = stale
            cached_ev["content"]["cache_day"] = cached.get("cache_day")
            news.append(cached_ev)
            why = "HTTP 429 after retries" if getattr(got, "http_status", None) == 429 else "fetch failed"
            which = ("the same-day prefetch" if stale == 0
                     else f"a STALE prefetch from {cached.get('cache_day')} ({stale} day(s) old; weigh as background)")
            _gap(gaps, f"news: GDELT live {why}; cited {which} {cached['file']} "
                       f"(retrieved {cached['retrieved_at_utc']}, before the cutoff)")
        elif live_ok:
            ev = gdelt_evidence(got.body, cutoff, cutoff)
            if ev:
                news.append(ev)
            elif not G.parse_artlist(got.body):
                _gap(gaps, "news: GDELT DOC API answered HTTP 200 with an empty result set (upstream; query and backoff "
                           "unchanged); Benzinga titles carry the news block")
            else:
                _gap(gaps, "news: GDELT returned no articles at or before the cutoff")
        elif getattr(got, "http_status", None) == 429:
            _gap(gaps, "news: GDELT HTTP 429 after retries")
        else:
            _gap(gaps, "news: GDELT fetch failed")
    except Exception:
        _gap(gaps, "news: GDELT fetch failed")
    if creds is not None and symbols:
        try:
            raw = _benzinga_items(symbols, creds)
            rows = benzinga_rows(raw, cutoff)
            del raw
            ev = benzinga_evidence(rows)
            if ev:
                news.append(ev)
            else:
                _gap(gaps, "news: Benzinga returned no items at or before the cutoff")
        except Exception:
            _gap(gaps, "news: Benzinga unavailable")
    fed_outputs: list[dict] = []
    try:
        if fed_loader is not None:
            fed_outputs, fed_gaps = fed_loader(cutoff)
        else:
            fed_outputs, fed_gaps = load_fed(cutoff, fetch=os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1")
        for g in fed_gaps:
            _gap(gaps, g)
    except Exception:
        _gap(gaps, "fed_h10_h15: unavailable")
    nyfed_outputs: list[dict] = []
    try:
        if nyfed_loader is not None:
            nyfed_outputs, ny_gaps = nyfed_loader(cutoff)
        elif fed_loader is not None:                 # injected Fed data (tests): do not read the real NY Fed cache
            nyfed_outputs, ny_gaps = [], []
        else:
            nyfed_outputs, ny_gaps = load_nyfed(cutoff, fetch=os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1")
        for g in ny_gaps:
            _gap(gaps, g)
    except Exception:
        _gap(gaps, "nyfed: unavailable")
    try:
        calendar = calendar_for(base, as_of)
    except Exception:
        calendar = calendar_block(as_of, {})
        _gap(gaps, "calendar: vintage files unreadable")
    else:
        for name in _CALENDAR_GAP_NAMES:
            block = calendar.get(name) or {}
            if block.get("status") != "ok":
                _gap(gaps, f"calendar: {name} vintage not on disk")
    out = {"schema": "free_evidence/1", "prices": prices, "price_series": price_series, "news": news,
           "holdings": holdings, "fed_outputs": fed_outputs, "nyfed_outputs": nyfed_outputs, "calendar": calendar,
           "gaps": gaps}
    if extras:
        out.update(_extras(base, as_of, cutoff, fetcher, calendar, fed_outputs, by, list(macro_vehicles or ()), creds,
                           gaps, bls_fetch, store_rows, nyfed_outputs, series_window, pm_early))
    return out


def _extras(base, as_of, cutoff, fetcher, calendar, fed_outputs, by, vehicles, creds, gaps, bls_fetch, store_rows,
            nyfed_outputs=None, series_window=None, pm_early=None):
    """r3 depth blocks (agent/daily/macro_extras.py). Each failure is a gap."""
    from . import macro_extras as X
    from ..debate.day_packet import read_source, store_dirs
    rows = store_rows if store_rows is not None else {}

    def src(sid):
        if sid in rows:
            return rows[sid]
        try:
            return read_source(store_dirs(base), sid)
        except Exception:
            return None
    res = {"extra_outputs": [], "extra_evidence": []}
    # vehicles + rvol/ATR
    stats = {}
    for sym in vehicles:
        n = len(by.get(sym) or [])
        if 0 < n < SERIES_PREFERRED_DAYS:
            missing = sorted(set(series_window) - {r["session"] for r in by.get(sym) or []}) if series_window else []
            tail = f": {','.join(missing)}" if missing else ""
            _gap(gaps, f"vehicles: {sym} has {n} of {SERIES_PREFERRED_DAYS} IEX sessions (no IEX trade in {sym} on the "
                       f"missing days{tail}; SIP bars are in-memory only under D-102, so not back-filled; rvol/ATR use "
                       f"the {n} IEX sessions)")
        st = X.realised_stats(by.get(sym) or [])
        if st:
            st["available_at"] = (by.get(sym) or [{}])[-1].get("available_at")
            stats[sym] = st
        else:
            _gap(gaps, f"vehicles: fewer than {X.RVOL_WINDOW + 1} IEX sessions for {sym}; no rvol20")
    tradable = {}
    if creds is not None and os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":   # network only on the box run
        try:
            tradable = X.alpaca_tradable(vehicles, creds)
        except Exception:
            _gap(gaps, "vehicles: Alpaca asset lookup unavailable; tradability not verified")
    res["vehicles"] = X.vehicles_block(vehicles, by, cutoff, calendar, tradable)
    res["vehicle_stats"] = stats
    res["extra_outputs"] += X.vehicle_outputs(stats)
    # SEC EX-99.1
    try:
        ev, outs, g = X.ex99_block(calendar, src("sec_edgar"), cutoff)
        res["extra_evidence"] += ev
        res["extra_outputs"] += outs
        for x in g:
            _gap(gaps, x)
        res["sec_ex99"] = {"accessions": [e["content"]["accession"] for e in ev], "evidence_keys": [e["evidence_id"] for e in ev]}
    except Exception:
        ev = []
        _gap(gaps, "sec_ex99: store unreadable")
    # EX-99.1 surprise baselines from the issuer's own filings (SRW / SRW-drift / stated YoY; no street consensus)
    try:
        from . import earnings_baseline as EB
        if ev and os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1" and fetcher is not None:
            for x in EB.ensure_companyfacts(base, [e["content"].get("cik") for e in ev if e["content"].get("cik")], fetcher):
                _gap(gaps, x)
        blk, outs, g = EB.baseline_block(ev, src("sec_edgar"), cutoff,
                                         facts_loader=lambda cik: EB.companyfacts_from_snapshots(base, cik))
        res["ex99_baseline"] = blk
        res["extra_outputs"] += outs
        for x in g:
            _gap(gaps, x)
    except Exception:
        _gap(gaps, "ex99_baseline: block failed")
    # Fed / ECB policy
    try:
        live = os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1"
        fb, fev = X.fed_policy_block(calendar, src("fed_press_rss"), fed_outputs, cutoff, fetcher=fetcher if live else None)
        res["fed_policy"] = fb
        res["extra_evidence"] += fev
        for x in fb["gaps"]:
            _gap(gaps, x)
    except Exception:
        _gap(gaps, "fed_policy: block failed")
    # Front-end policy-path proxy from H.15 (licence-cleared substitute for odds; never probabilities)
    try:
        pb, pouts, pg = X.policy_path_proxy(fed_outputs, cutoff)
        res["fed_policy_path"] = pb
        res["extra_outputs"] += pouts
        if res.get("fed_policy") is not None:
            res["fed_policy"]["policy_path_keys"] = pb.get("keys") or []
        for x in pg:
            _gap(gaps, x)
    except Exception:
        _gap(gaps, "fed_path: block failed")
    # NY Fed reference-rate anchors (D-118): SOFR/EFFR levels, percentiles, target range; bills vs SOFR and range mid
    try:
        nb, nouts, ng = X.nyfed_policy_anchor(nyfed_outputs or [], fed_outputs, cutoff)
        res["nyfed_rates"] = nb
        res["extra_outputs"] += nouts
        if res.get("fed_policy") is not None:
            res["fed_policy"]["nyfed_keys"] = nb.get("keys") or []
            if nb.get("target_range"):
                res["fed_policy"]["target_range"] = nb["target_range"]
        if res.get("fed_policy_path") is not None and nb.get("status") == "ok":
            res["fed_policy_path"]["nyfed_anchor_keys"] = [k for k in nb.get("keys") or [] if k.startswith("T:fed:implied:")]
        for x in ng:
            _gap(gaps, x)
    except Exception:
        _gap(gaps, "nyfed: anchor block failed")
    try:
        res["ecb_policy"] = X.ecb_policy_block(calendar, src("ecb_press_rss"), cutoff)
        if not res["ecb_policy"]["latest_policy_press"]:
            _gap(gaps, "ecb: no monetary-policy decision item in the press RSS window (refresh after the scheduled decision)")
    except Exception:
        _gap(gaps, "ecb_policy: block failed")
    # BLS prints
    if bls_fetch is not None or os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
        try:
            blk, outs, g = X.load_bls(as_of, cutoff, **({"fetch": bls_fetch} if bls_fetch else {}))
            res["bls_prints"] = blk
            res["extra_outputs"] += outs
            for x in g:
                _gap(gaps, x)
        except Exception:
            _gap(gaps, "bls: prints unavailable")
    else:
        _gap(gaps, "bls: prints not fetched outside the box env")
    live = os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1"
    # D-120: Polymarket prediction-market odds (Fed/ECB meetings); labelled, never presented as CME FedWatch
    try:
        ob, oouts, og = policy_odds_market(cutoff, fetch_live=live,
                                           fetch=(lambda: pm_early) if pm_early is not None else None)
        res["policy_odds_market"] = ob
        res["extra_outputs"] += oouts
        for x in og:
            _gap(gaps, x)
        if ob and ob.get("status") == "ok":
            fed_m = [m for m in ob["meetings"] if m["bank"] == "fed"]
            ecb_m = [m for m in ob["meetings"] if m["bank"] == "ecb"]
            if res.get("fed_policy") is not None and fed_m:
                res["fed_policy"]["policy_odds"] = {"source": "polymarket", "label": ob["label"], "meetings": fed_m,
                                                    "keys": [k for k in ob["keys"] if ":fed:" in k]}
                res["fed_policy"]["policy_odds_status"] = ("prediction_market_proxy (Polymarket, D-120); CME FedWatch / "
                                                           "futures-implied odds still unavailable (licence)")
                swap = "fed: CME/futures-implied odds unavailable (licence); Polymarket prediction-market odds present (D-120)"
                gaps[:] = [swap if g == X.FED_ODDS_GAP else g for g in gaps]
                res["fed_policy"]["gaps"] = [swap if g == X.FED_ODDS_GAP else g for g in res["fed_policy"].get("gaps") or []]
            if res.get("ecb_policy") is not None and ecb_m:
                res["ecb_policy"]["policy_odds"] = {"source": "polymarket", "label": ob["label"], "meetings": ecb_m,
                                                    "keys": [k for k in ob["keys"] if ":ecb:" in k]}
                res["ecb_policy"]["policy_odds_status"] = "prediction_market_proxy (Polymarket, D-120)"
    except Exception:
        _gap(gaps, "polymarket: block failed")
    # D-121: CFTC COT TFF positioning (descriptive; COT signals rejected in D-051/D-058)
    try:
        from ..adapters import cftc_tff as CT
        couts, cb, cg = CT.load(cutoff, fetch_live=live)
        res["cot_tff"] = cb
        res["extra_outputs"] += couts
        for x in cg:
            _gap(gaps, x)
    except Exception:
        _gap(gaps, "cftc_tff: block failed")
    # D-122: X narrative attention from an agent-written drop file (the x connector is MCP-only)
    try:
        from ..adapters import x_narrative as XN
        drop, path = XN.latest_drop(as_of, cutoff, lookback_days=XN.STALE_DAYS)
        if drop is None:
            _gap(gaps, "x_narrative: no drop file for the day or the previous "
                       f"{XN.STALE_DAYS} days at or before the cutoff (the Pre-DAC routine writes it with "
                       "scripts/x_narrative_drop.py after the x connector reads)")
        else:
            xouts, xb = XN.outputs(drop, cutoff)
            xb["file"] = path.name
            if xb.get("stale_days"):
                _gap(gaps, f"x_narrative: STALE drop from {xb.get('drop_day')} ({xb['stale_days']} day(s) old); "
                           "counts are point-in-time, weigh as background attention")
            res["x_narrative"] = xb
            res["extra_outputs"] += xouts
    except Exception:
        _gap(gaps, "x_narrative: block failed")
    # D-153: official nowcasts (Atlanta Fed GDPNow, Cleveland Fed inflation) and SEC Form 4 purchase breadth (cache)
    try:
        from ..adapters import nowcasts_d153 as NC
        nb, nouts, ng = NC.build(cutoff)
        res["nowcasts"] = nb
        res["extra_outputs"] += nouts
        for x in ng:
            _gap(gaps, x)
    except Exception:
        _gap(gaps, "nowcasts: block failed")
    try:
        res["learning_meta"] = X.learning_meta(base, as_of)
    except Exception:
        res["learning_meta"] = {"label": "learning_meta (NOT evidence)", "cards": [], "note": "registry unreadable"}
    return res
