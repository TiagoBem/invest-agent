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
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ..adapters import gdelt as G
from ..broker.ledger import PORTFOLIO_ID, BrokerLedger
from ..broker.news import evidence_item as benzinga_evidence, metadata_only
from ..debate.day_packet import calendar_block, calendar_for

NY = ZoneInfo("America/New_York")
REL_DIFF_MAX = 0.005
SERIES_MIN_DAYS = 20
SERIES_PREFERRED_DAYS = 60
GDELT_QUERY_ID = "macro"
GDELT_QUERY = "(Federal Reserve OR ECB OR FOMC)"
GDELT_GATE_S = 5.0
GDELT_BACKOFF_S = (5.0, 10.0, 20.0)
GDELT_ATTEMPTS = 3
_CALENDAR_GAP_NAMES = ("bls", "earnings_8k", "fed_press", "ecb_press")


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
        sym = iex_symbol(str(tic))
        if not sym:
            continue
        try:
            out[int(cik)] = sym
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
            out[s].append({"session": sess, "close": float(close), "trades": bar.get("trades"), "available_at": avail})
    return {s: rows for s, rows in out.items() if rows}


def series_payload(by_symbol: dict) -> list[dict]:
    return [{"symbol": s, "closes": rows} for s, rows in sorted(by_symbol.items())]


def _tool(oid, tool, label, value, unit, available_at, sources, meta=None):
    return {"output_id": oid, "tool": tool, "label": label, "value": value, "unit": unit, "inputs": [],
            "sources": sources, "available_at": available_at, "null_reason": None, "meta": meta or {}}


def _fed_slug(name: str) -> str:
    return name.split("_N")[0].replace(".", "")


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


def load_fed(cutoff: str, *, fetch: bool = False, cache: Path | None = None) -> tuple[list, list]:
    """Read H.15 then H.10. A missing package is a gap. Network only when fetch=True and the cache has no zip."""
    from ..adapters import fed_ddp as F
    root = cache or F.CACHE
    outs, gaps = [], []
    for rel in ("H15", "H10"):
        path = _latest_zip(root, rel)
        if path is None and fetch:
            try:
                path = F.fetch(rel)
            except Exception:
                path = None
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
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1" and BrokerLedger.DEFAULT.exists():
        return BrokerLedger.DEFAULT
    return None


def gdelt_evidence(body: bytes, retrieved_at: str, cutoff: str) -> dict | None:
    rows = [r for r in G.parse_artlist(body) if _le(r.get("seendate"), cutoff)]
    if not rows:
        return None
    ev = G.to_evidence(GDELT_QUERY_ID, GDELT_QUERY, rows, "daily", retrieved_at)
    ev["kind"] = "news"
    ev["available_at"] = max(r["seendate"] for r in rows)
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
            return parse_ticker_map(got.body), None
    except Exception:
        pass
    return {}, "prices: SEC ticker map unavailable; series covers holdings and any ticker already on the universe row"


def collect_live(base: Path, as_of: str, fetcher, cutoff: str, *,
                 iex_days=None, iex_load=None, holdings=None, creds=None, universe=None,
                 ticker_by_cik=None, fed_loader=None, gdelt_sleep=time.sleep, gdelt_clock=time.monotonic) -> dict:
    """Best-effort. A missing source becomes a gap, never an exception for the morning run."""
    gaps: list[str] = []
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
        _gap(gaps, "prices: universe symbols unresolved after the ticker map; series covers the names that resolved")
    symbols = series_symbols(holdings, universe, ticker_map)
    prices: list[dict] = []
    price_series: list[dict] = []
    if not symbols:
        _gap(gaps, "prices: no equity symbols in the paper book or the universe")
    else:
        try:
            from ..prices import iex_hist
            if iex_days is None and os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
                refresh = iex_hist.ensure_recent(as_of, fetch=True)
                for err in refresh.get("errors") or []:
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
        if getattr(got, "status", None) == "ok" and getattr(got, "body", None):
            ev = gdelt_evidence(got.body, cutoff, cutoff)
            if ev:
                news.append(ev)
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
    odds_outputs: list[dict] = []
    positioning_outputs: list[dict] = []
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
        try:
            from ..adapters import polymarket as PM
            odds_outputs, odds_gaps = PM.collect(cutoff)
            for g in odds_gaps:
                _gap(gaps, g)
        except Exception:
            _gap(gaps, "polymarket: unavailable")
        try:
            from ..adapters import cftc_tff as TFF
            positioning_outputs, pos_gaps = TFF.collect(cutoff)
            for g in pos_gaps:
                _gap(gaps, g)
        except Exception:
            _gap(gaps, "cftc_tff: unavailable")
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
    return {"schema": "free_evidence/1", "prices": prices, "price_series": price_series, "news": news,
            "holdings": holdings, "fed_outputs": fed_outputs, "odds_outputs": odds_outputs,
            "positioning_outputs": positioning_outputs, "calendar": calendar, "gaps": gaps}
