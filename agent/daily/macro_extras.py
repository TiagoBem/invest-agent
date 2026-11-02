"""DAC r3 packet depth (28 Oct 2026, after the r2 QNT + MAC dual abstain).

Each block answers a blocker the bots reported in r2, with free or licence-cleared inputs only:
  vehicles / vehicle_stats  MAC had no duration or FX vehicle: TLT, IEF, FXE, UUP closes come from IEX HIST (D-095);
                            here they get paper-tradability, the NY session phase, minutes to the next macro event and
                            20-session realised vol / ATR derived from those IEX closes (no outside number).
  sec_ex99                  MAC had 8-K 2.02 metadata only: numeric facts and fact sentences parsed from the EX-99.1
                            press release by the opt-in SEC 8-K adapter (SEC text is public information; no Benzinga titles).
  fed_policy / ecb_policy   QNT/MAC had no directional FOMC signal: latest FOMC / ECB policy press items (titles+links),
                            the H.15 effective funds rate key as a level, the post-decision statement hook and an explicit
                            gap for policy odds (no licence-cleared odds source; CME FedWatch is not scraped).
  bls_prints                Second channel vs UST for QNT: latest BLS prints, change vs prior month and revisions against
                            the previous stored vintage (BLS is public domain; cite "Source: BLS").
  learning_meta             Registered DF-RATES / DF-FX cards for the day. Learning-loop metadata only, NEVER evidence.
"""
from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
RVOL_WINDOW = 20
FED_ODDS_GAP = "fed: policy odds unavailable (licence)"
FOMC_STATEMENT_URL = "https://www.federalreserve.gov/newsevents/pressreleases/monetary{ymd}a.htm"
FOMC_TITLE_RX = re.compile(r"FOMC statement|Federal Open Market Committee|Minutes of the Federal Open Market", re.I)
ECB_POLICY_RX = re.compile(r"monetary policy decision|monetary policy statement|press conference", re.I)
MAJOR_BLS_RX = re.compile(r"^(Consumer Price Index|Employment Situation|Employment Cost Index|Producer Price Index|"
                          r"Job Openings and Labor Turnover Survey|Real Earnings)$", re.I)
# D-139: BEA releases that move rates/FX the way the BLS majors do (GDP incl. advance/second/third, PCE / personal
# income and outlays, international trade).
MAJOR_BEA_RX = re.compile(r"^(GDP|Gross Domestic Product|Personal Income and Outlays|U\.S\. International Trade)", re.I)
BLS_V2 = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
BLS_V1 = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
BLS_PRINT_SERIES = {
    "CUSR0000SA0": {"label": "CPI-U all items, SA", "unit": "index", "kind": "index"},
    "CUSR0000SA0L1E": {"label": "CPI-U less food and energy (core), SA", "unit": "index", "kind": "index"},
    "CES0000000001": {"label": "Total nonfarm payrolls, SA (thousands)", "unit": "thousands", "kind": "level"},
    "LNS14000000": {"label": "Unemployment rate 16+, SA", "unit": "percent", "kind": "rate"},
    "CES0500000003": {"label": "Average hourly earnings, total private, SA", "unit": "USD/hour", "kind": "index"},
}
BLS_VINTAGE_DIR = Path(os.environ.get("INVEST_AGENT_BLS_VINTAGE_DIR") or Path.home() / ".cache" / "invest-agent" / "bls_prints")
BLS_STUDIES_KEY = "bls:v1:2017-2026"   # pinned studies vintage (public domain), seed baseline when no daily vintage exists


def _aware(s: str) -> datetime:
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _out(oid, tool, label, value, unit, available_at, sources, inputs=None, meta=None):
    return {"output_id": oid, "tool": tool, "label": label, "value": value, "unit": unit, "inputs": inputs or [],
            "sources": sources, "available_at": available_at, "null_reason": None, "meta": meta or {}}


# ---------------------------------------------------------------- vehicles ----------------------------------------------

def realised_stats(rows: list[dict], window: int = RVOL_WINDOW) -> dict | None:
    """rows: IEX series rows (session, close, optional high/low). -> rvol20 (stdev of daily log returns, daily and
    annualised x sqrt(252)) and ATR20 (Wilder true range, simple mean) when highs/lows exist. None if too short."""
    closes = [float(r["close"]) for r in rows if r.get("close")]
    if len(closes) < window + 1:
        return None
    tail = closes[-(window + 1):]
    rets = [math.log(b / a) for a, b in zip(tail, tail[1:])]
    mu = sum(rets) / len(rets)
    sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
    out = {"window": window, "last_session": rows[-1]["session"], "last_close": closes[-1],
           "rvol_daily": round(sd, 6), "rvol_annualised": round(sd * math.sqrt(252), 6),
           "first_session": rows[-(window + 1)]["session"]}
    hl = rows[-(window + 1):]
    if all(r.get("high") is not None and r.get("low") is not None for r in hl[1:]):
        trs = []
        for prev, cur in zip(hl, hl[1:]):
            pc = float(prev["close"])
            trs.append(max(float(cur["high"]) - float(cur["low"]), abs(float(cur["high"]) - pc), abs(float(cur["low"]) - pc)))
        atr = sum(trs) / len(trs)
        out.update({"atr": round(atr, 6), "atr_pct_of_close": round(atr / closes[-1], 6)})
    return out


def session_phase(cutoff: str) -> dict:
    """NY equity session phase at the cutoff (weekday clock; exchange holidays are not modelled here)."""
    t = _aware(cutoff).astimezone(NY)
    hm = t.hour * 60 + t.minute
    if t.weekday() >= 5:
        phase = "closed_weekend"
    elif hm < 4 * 60:
        phase = "closed_overnight"
    elif hm < 9 * 60 + 30:
        phase = "pre_market"
    elif hm < 16 * 60:
        phase = "regular"
    elif hm < 20 * 60:
        phase = "post_market"
    else:
        phase = "closed_overnight"
    day = t.date()
    open_ = datetime(day.year, day.month, day.day, 9, 30, tzinfo=NY)
    close = datetime(day.year, day.month, day.day, 16, 0, tzinfo=NY)
    now = _aware(cutoff)
    return {"phase": phase, "ny_time": t.isoformat(), "holiday_check": "not modelled (weekday clock only)",
            "regular_open_utc": open_.astimezone(timezone.utc).isoformat(),
            "regular_close_utc": close.astimezone(timezone.utc).isoformat(),
            "minutes_to_regular_open": round((open_ - now).total_seconds() / 60) if now < open_ else 0,
            "minutes_to_regular_close": max(0, round((close - now).total_seconds() / 60))}


def upcoming_events(calendar: dict, cutoff: str, horizon_days: int = 10) -> list[dict]:
    """FOMC / ECB meetings and major BLS releases after the cutoff, nearest first, with minutes to each."""
    now = _aware(cutoff)
    hi = now + timedelta(days=horizon_days)
    ev = []
    for m in (calendar or {}).get("meetings") or []:
        ev.append({"event": m.get("summary"), "source_id": m.get("source_id"), "start": m.get("start")})
    for e in ((calendar or {}).get("bls") or {}).get("events") or []:
        if MAJOR_BLS_RX.match(str(e.get("summary") or "").strip()):
            ev.append({"event": "BLS " + e["summary"], "source_id": "bls_release_calendar", "start": e.get("start")})
    for e in ((calendar or {}).get("bea") or {}).get("events") or []:
        if MAJOR_BEA_RX.match(str(e.get("summary") or "").strip()):
            ev.append({"event": "BEA " + e["summary"], "source_id": "bea_release_calendar", "start": e.get("start")})
    out = []
    for e in ev:
        try:
            st = _aware(e["start"])
        except (TypeError, ValueError):
            continue
        if now < st <= hi:
            out.append({**e, "minutes_to": round((st - now).total_seconds() / 60)})
    return sorted(out, key=lambda e: e["minutes_to"])


def vehicles_block(symbols, series_by_symbol: dict, cutoff: str, calendar: dict, tradable: dict | None = None) -> dict:
    events = upcoming_events(calendar, cutoff)
    phase = session_phase(cutoff)
    rows = []
    for sym in symbols:
        ser = series_by_symbol.get(sym) or []
        st = realised_stats(ser) if ser else None
        tr = (tradable or {}).get(sym)
        rows.append({"symbol": sym,
                     "paper_tradable": tr.get("tradable") if tr else None,
                     "paper_tradable_basis": "alpaca paper /v2/assets" if tr else "not verified (no paper credentials in this run)",
                     "shortable": tr.get("shortable") if tr else None, "fractionable": tr.get("fractionable") if tr else None,
                     "series_key": f"T:price:series:iex:{sym}" if ser else None,
                     "sessions": len(ser),
                     "rvol20_key": f"T:price:rvol20:iex:{sym}" if st else None,
                     "atr20_key": f"T:price:atr20:iex:{sym}" if st and "atr" in st else None,
                     "last_session": ser[-1]["session"] if ser else None})
    nxt = events[0] if events else None
    return {"schema": "vehicles/1", "symbols": rows, "session": phase, "next_events": events,
            "minutes_to_next_event": nxt["minutes_to"] if nxt else None, "next_event": nxt,
            "note": "Macro vehicles are paper-trading candidates only. Session phase is computed from the cutoff on a "
                    "weekday clock. rvol/ATR derive from the IEX closes in this packet."}


def vehicle_outputs(stats_by_symbol: dict) -> list[dict]:
    outs = []
    for sym, st in sorted(stats_by_symbol.items()):
        if not st:
            continue
        avail = st.get("available_at")
        src = [f"T:price:series:iex:{sym}"]
        outs.append(_out(f"T:price:rvol20:iex:{sym}", "market_price", f"{sym} 20-session realised vol (daily log returns)",
                         st["rvol_daily"], "stdev/day", avail, ["iex_hist"], src,
                         {"annualised": st["rvol_annualised"], "window": st["window"], "from": st["first_session"],
                          "to": st["last_session"], "basis": "stdev of 20 daily log returns of IEX closes"}))
        if "atr" in st:
            outs.append(_out(f"T:price:atr20:iex:{sym}", "market_price", f"{sym} 20-session ATR (IEX high/low/close)",
                             st["atr"], "USD/share", avail, ["iex_hist"], src,
                             {"pct_of_close": st["atr_pct_of_close"], "window": st["window"], "to": st["last_session"],
                              "caveat": "IEX venue high/low only; understates the consolidated range on thin names"}))
    return outs


def alpaca_tradable(symbols, creds) -> dict:
    from ..broker.alpaca_paper import AlpacaPaper
    paper = AlpacaPaper(creds)
    out = {}
    for s in symbols:
        try:
            a = paper.asset(s) or {}
            out[s] = {"tradable": bool(a.get("tradable")), "shortable": a.get("shortable"),
                      "fractionable": a.get("fractionable"), "status": a.get("status")}
        except Exception:
            continue
    return out


# ---------------------------------------------------------------- SEC EX-99.1 -------------------------------------------

def ex99_block(calendar: dict, sec_rows: list[dict] | None, cutoff: str) -> tuple[list, list, list]:
    """-> (evidence, tool outputs, gaps) for the 8-K 2.02 accessions already in the calendar block."""
    events = ((calendar or {}).get("earnings_8k") or {}).get("events") or []
    latest = {}
    for r in sec_rows or []:
        p = r.get("payload") or {}
        if p.get("accession"):
            latest[p["accession"]] = r            # rows are in vintage order; last wins
    ev, outs, gaps = [], [], []
    for e in events:
        acc = e.get("accession")
        r = latest.get(acc)
        p = (r or {}).get("payload") or {}
        if not r:
            gaps.append(f"sec_ex99: {acc} not in the vintage store")
            continue
        if not p.get("ex99_url"):
            gaps.append(f"sec_ex99: {acc} has no EX-99 exhibit")
            continue
        if "fact_sentences" not in p:
            gaps.append(f"sec_ex99: {acc} stored by collector v{r.get('adapter_version')} without fact sentences; re-run sec_8k_earnings")
        acc_at = p.get("accepted_utc")
        if acc_at and _aware(acc_at) > _aware(cutoff):
            continue
        eid = f"E:sec:8k:ex99:{acc}"
        content = {"accession": acc, "cik": p.get("cik"), "company": p.get("company"), "tickers": p.get("tickers") or [],
                   "accepted_utc": acc_at, "fiscal_period": p.get("fiscal_period"), "headline": p.get("headline"),
                   "ex99_url": p.get("ex99_url"), "ex99_sha256": p.get("ex99_sha256"),
                   "fact_sentences": p.get("fact_sentences") or [], "numeric_facts": p.get("numeric_facts") or [],
                   "guidance_sentences": (p.get("guidance_sentences") or [])[:6],
                   "collector_version": r.get("adapter_version"), "collected_at_utc": r.get("collected_at_utc"),
                   "note": "Parsed from the SEC EX-99.1 press release (public). numeric_facts are regex reads of the cited "
                           "sentence; scope 'sub_line' means the figure is a segment or sub-line, not total revenue."}
        ev.append({"evidence_id": eid, "kind": "filing", "sources": ["sec_edgar"], "available_at": acc_at, "content": content})
        tic = (p.get("tickers") or [None])[0]
        for f in p.get("numeric_facts") or []:
            outs.append(_out(f"T:sec:8k:ex99:{acc}:{f['metric']}", "filing", f"{tic or p.get('company')} {f['metric']} (EX-99.1)",
                             f["value_usd"], "USD" if f["metric"] == "revenue" else "USD/share", acc_at, ["sec_edgar"], [eid],
                             {"match": f.get("match"), "scope": f.get("scope"), "adjusted": f.get("adjusted"),
                              "fiscal_period": p.get("fiscal_period"), "ticker": tic}))
        outs.append(_out(f"T:sec:8k:ex99:{acc}", "filing", f"{tic or p.get('company')} EX-99.1 fact sentences",
                         len(p.get("fact_sentences") or []), "count", acc_at, ["sec_edgar"], [eid],
                         {"ticker": tic, "guidance_sentences": len(p.get("guidance_sentences") or [])}))
    return ev, outs, gaps


# ---------------------------------------------------------------- Fed / ECB policy --------------------------------------

def _rss_items(rows, rx, cutoff, n=3):
    items = []
    for r in rows or []:
        p = r.get("payload") or {}
        if not rx.search(p.get("title") or ""):
            continue
        pub = p.get("published") or ""
        try:
            if _aware(pub) > _aware(cutoff):
                continue
        except ValueError:
            continue
        items.append({"title": p.get("title"), "link": p.get("link"), "published": pub})
    return sorted(items, key=lambda x: x["published"], reverse=True)[:n]


def statement_text_sentences(html: bytes, limit: int = 12) -> list[str]:
    from html.parser import HTMLParser

    class _T(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.parts, self.skip = [], 0

        def handle_starttag(self, tag, a):
            if tag in ("script", "style"):
                self.skip += 1
            elif tag in ("p", "div", "br", "li", "h1", "h2", "h3", "td"):
                self.parts.append("\n")

        def handle_endtag(self, tag):
            if tag in ("script", "style") and self.skip:
                self.skip -= 1

        def handle_data(self, d):
            if not self.skip:
                self.parts.append(d)
    t = _T()
    t.feed(html.decode("utf-8", "replace"))
    text = re.sub(r"[ \t\u00a0]+", " ", "".join(t.parts))
    flat = re.sub(r"\s+", " ", text.replace("\n", " "))
    body = statement_body(flat)
    if body is not None:
        flat = body
    # Split on sentence ends, but not after an initial ("Lisa D. Cook") or a common abbreviation.
    sents = re.split(r"(?<!\b[A-Z]\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<=[.!?])\s+(?=[A-Z])", flat)
    if body is not None:
        return [s.strip()[:400] for s in sents if s.strip()][:limit]
    keep = [s.strip()[:400] for s in sents if re.search(r"target range|federal funds rate|voting|inflation|balance sheet",
                                                         s, re.I)]
    return keep[:limit]


_STMT_START = re.compile(r"(?:approved the following statement[^:]*:|The Federal Open Market Committee[^.]*statement[^:]*:)\s*", re.I)
_STMT_END = re.compile(r"\s*(?:For media inquiries|Implementation Note issued|Last Update:)", re.I)


def statement_body(flat_text: str) -> str | None:
    """Return only the FOMC statement body (vote preamble excluded, page chrome excluded), or None if not anchored."""
    m = _STMT_START.search(flat_text)
    if not m:
        return None
    rest = flat_text[m.end():]
    e = _STMT_END.search(rest)
    body = (rest[:e.start()] if e else rest[:4000]).strip()
    return body or None


def statement_facts(sentences: list[str]) -> dict:
    """Deterministic decision/dissent fields parsed from the statement sentences (no interpretation)."""
    txt = " ".join(sentences)
    out = {"decision": None, "target_range_text": None, "dissent_text": None, "dissent_direction": None}
    m = re.search(r"decided to (maintain|raise|lower)[^.]*?target range for the federal funds rate (?:at|to) ([^,.]+)", txt, re.I)
    if m:
        out["decision"] = {"maintain": "hold", "raise": "hike", "lower": "cut"}[m.group(1).lower()]
        out["target_range_text"] = m.group(2).strip()
    d = re.search(r"Voting against[^.]*(?:\.[^.]*)*?\bpreferred to (raise|lower|maintain)[^.]*\.", txt, re.I)
    if d:
        out["dissent_text"] = d.group(0).strip()[:400]
        out["dissent_direction"] = {"raise": "hawkish", "lower": "dovish", "maintain": "hold"}[d.group(1).lower()]
    return out


def fed_policy_block(calendar: dict, fed_rows: list | None, fed_outputs: list, cutoff: str, *, fetcher=None) -> tuple[dict, list]:
    """-> (block, []) . The statement for a meeting is fetched only once the cutoff is past its scheduled time."""
    gaps = [FED_ODDS_GAP]
    effr = sorted((o for o in fed_outputs or [] if str(o.get("output_id", "")).startswith("T:rates:fed_h15:RIFSPFF:")),
                  key=lambda o: o["output_id"])
    fomc = next((m for m in (calendar or {}).get("meetings") or [] if m.get("source_id") == "fomc_public_schedule"), None)
    hook = None
    evidence = []
    if fomc:
        st = _aware(fomc["start"])
        url = FOMC_STATEMENT_URL.format(ymd=st.strftime("%Y%m%d"))
        hook = {"meeting_start_utc": fomc["start"], "statement_url": url,
                "fetch_after_utc": fomc["start"], "status": "pending_release"}
        if _aware(cutoff) >= st:
            if fetcher is None:
                hook["status"] = "released_not_fetched"
            else:
                try:
                    got = fetcher(url, attempts=1)
                except Exception:
                    got = None
                if getattr(got, "status", None) == "ok" and getattr(got, "body", None):
                    sents = statement_text_sentences(got.body)
                    hook["status"] = "fetched"
                    hook["statement"] = {"cite_id": f"E:fed:fomc_statement:{st.date().isoformat()}", "url": url,
                                         "sentences": sents, "facts": statement_facts(sents),
                                         "sha256": getattr(got, "sha256", None),
                                         "note": "Federal Reserve press release (US government work, public domain). "
                                                 "Packet block only; not a bundle evidence item (no source contract yet)."}
                else:
                    hook["status"] = f"fetch_failed_http_{getattr(got, 'http_status', None)}"
                    gaps.append("fed: FOMC statement not retrievable at the cutoff")
        else:
            gaps.append(f"fed: FOMC statement not yet released (scheduled {fomc['start']})")
    block = {"latest_fomc_press": _rss_items(fed_rows, FOMC_TITLE_RX, cutoff),
             "effr_level_key": effr[-1]["output_id"] if effr else None,
             "effr_level": effr[-1]["value"] if effr else None,
             "policy_odds": None, "policy_odds_status": FED_ODDS_GAP,
             "statement_hook": hook, "gaps": gaps,
             "note": "EFFR is a level from Fed H.15, not an expectation. No licence-cleared policy-odds source exists in this "
                     "repo; CME FedWatch is not scraped. Statement text is never written before release."}
    return block, evidence


def ecb_policy_block(calendar: dict, ecb_rows: list | None, cutoff: str) -> dict:
    ecb = next((m for m in (calendar or {}).get("meetings") or [] if m.get("source_id") == "ecb_public_schedule"), None)
    return {"latest_policy_press": _rss_items(ecb_rows, ECB_POLICY_RX, cutoff),
            "next_meeting": ecb,
            "statement_hook": {"source": "ecb_press_rss refresh (opt-in CLI: run ecb_press_rss)",
                               "fetch_after_utc": ecb["start"] if ecb else None,
                               "note": "ECB press URLs carry a hash, so the decision is picked up from the RSS after release."},
            "policy_odds_status": "ecb: policy odds unavailable (licence)"}


# ---------------------------------------------------------------- Fed policy path proxy (H.15 bills) -------------------

# Licence-cleared substitute for policy "odds" (post r3 dual abstain, 28 Oct 2026). Inputs are Fed Board H.15 series
# already allowlisted in agent/adapters/fed_ddp.py (public domain, cite the Board; D-095): EFFR and the 1m/3m/6m/1y/2y
# Treasury constant-maturity yields. NOT FRED (ADR-0001), NOT CME FedWatch / Atlanta Fed MPT (CME data terms forbid
# collection, derivative works and AI use; MPT is built on CME options). The NY Fed Markets API is registered since
# D-118 (28 Oct 2026) and anchors this proxy in `nyfed_policy_anchor` below; it publishes realised rates, not odds.
# What this is: a market-PRICED front-end path (bills reprice on policy expectations) - a channel distinct from the
# 10y duration channel. What it is not: probabilities. Bills embed term premium, bill supply and the bill-OIS basis;
# CMT yields are bond-equivalent, the forwards below are simple-interest approximations.
POLICY_PATH_TENORS = (("1m", "RIFLGFCM01", 1), ("3m", "RIFLGFCM03", 3), ("6m", "RIFLGFCM06", 6),
                      ("1y", "RIFLGFCY01", 12), ("2y", "RIFLGFCY02", 24))
POLICY_PATH_PREFIX = "T:fed:implied:h15:"
POLICY_PATH_NOTE = ("Front-end policy-path PROXY from Fed Board H.15 (public domain; cite the Board). Bill/CMT yields "
                    "minus EFFR and simple forwards. Includes term premium, bill supply and bill-OIS basis; NOT policy "
                    "probabilities (CME FedWatch / Atlanta Fed MPT not licence-cleared; NY Fed API has realised rates only).")


def _h15_series(fed_outputs) -> dict:
    out = {}
    for o in fed_outputs or []:
        oid = str(o.get("output_id", ""))
        if oid.startswith("T:rates:fed_h15:series:") and isinstance(o.get("value"), list):
            out[oid.rsplit(":", 1)[1]] = {p["session"]: float(p["value"]) for p in o["value"]}
    return out


def _path_at(ser: dict, day: str) -> dict | None:
    eff = ser.get("RIFSPFF", {}).get(day)
    ys = {t: ser.get(sid, {}).get(day) for t, sid, _ in POLICY_PATH_TENORS}
    if eff is None or ys["3m"] is None or ys["6m"] is None or ys["1y"] is None:
        return None
    r = {"effr": eff, "yields": ys,
         "spread_bp": {t: round((y - eff) * 100, 1) for t, y in ys.items() if y is not None},
         "fwd": {"3m6m": round((ys["6m"] * 6 - ys["3m"] * 3) / 3, 4),
                 "6m12m": round((ys["1y"] * 12 - ys["6m"] * 6) / 6, 4)}}
    if ys.get("2y") is not None:
        r["fwd"]["1y2y"] = round((ys["2y"] * 24 - ys["1y"] * 12) / 12, 4)
    r["fwd_minus_effr_bp"] = {k: round((v - eff) * 100, 1) for k, v in r["fwd"].items()}
    return r


def policy_path_proxy(fed_outputs, cutoff: str) -> tuple[dict, list, list]:
    """-> (block, outputs, gaps). Uses the latest H.15 session where EFFR, 3m, 6m and 1y all exist (fed_rows already
    dropped points after the cutoff)."""
    ser = _h15_series(fed_outputs)
    days = sorted(set(ser.get("RIFSPFF", {})) & set(ser.get("RIFLGFCM03", {})) & set(ser.get("RIFLGFCM06", {}))
                  & set(ser.get("RIFLGFCY01", {})))
    if not days:
        return ({"status": "unavailable", "note": POLICY_PATH_NOTE}, [],
                ["fed_path: H.15 EFFR/3m/6m/1y series not in the packet; no policy-path proxy"])
    day = days[-1]
    cur = _path_at(ser, day)
    prev1 = _path_at(ser, days[-2]) if len(days) >= 2 else None
    prev5 = _path_at(ser, days[-6]) if len(days) >= 6 else None
    from .free_evidence import session_available_at
    avail = session_available_at(day)
    src = [f"T:rates:fed_h15:series:{s}" for s in ("RIFSPFF", "RIFLGFCM03", "RIFLGFCM06", "RIFLGFCY01")]
    outs = []

    def add(name, label, val, unit, meta):
        outs.append(_out(f"{POLICY_PATH_PREFIX}{name}:{day}", "rates", label, val, unit, avail, ["fed_ddp"], src,
                         {**meta, "session": day, "proxy": True, "is_probability": False, "note": POLICY_PATH_NOTE}))
    for t, bp in cur["spread_bp"].items():
        add(f"spread:{t}_effr", f"H.15 {t} CMT minus EFFR", bp, "bp", {"tenor": t})
    for k, v in cur["fwd"].items():
        add(f"fwd:{k}", f"H.15 simple forward {k}", v, "percent", {"minus_effr_bp": cur["fwd_minus_effr_bp"][k],
                                                                    "steps_25bp_equiv": round(cur["fwd_minus_effr_bp"][k] / 25, 2)})
    for lag, p in (("1d", prev1), ("5d", prev5)):
        if p:
            for t in ("3m", "1y", "2y"):
                if t in cur["spread_bp"] and t in p["spread_bp"]:
                    add(f"chg{lag}:{t}_effr", f"H.15 {t}-EFFR change over {lag}",
                        round(cur["spread_bp"][t] - p["spread_bp"][t], 1), "bp", {"tenor": t, "from": days[-2 if lag == "1d" else -6]})
    # front end vs duration: 2y vs 10y daily change, if both exist (separates policy repricing from term premium)
    ten = ser.get("RIFLGFCY10", {})
    if prev1 and day in ten and days[-2] in ten and cur["yields"].get("2y") is not None and prev1["yields"].get("2y") is not None:
        d2 = round((cur["yields"]["2y"] - prev1["yields"]["2y"]) * 100, 1)
        d10 = round((ten[day] - ten[days[-2]]) * 100, 1)
        add("chg1d:2s10s", "H.15 2s10s change over 1d (front end vs duration)", round(d10 - d2, 1), "bp",
            {"d2y_bp": d2, "d10y_bp": d10})
    gaps = []
    if (datetime.fromisoformat(cutoff.replace("Z", "+00:00")).date() - datetime.fromisoformat(day).date()).days > 3:
        gaps.append(f"fed_path: latest H.15 session {day} is stale vs the cutoff")
    block = {"status": "ok", "session": day, "effr": cur["effr"], "yields": cur["yields"], "spread_bp": cur["spread_bp"],
             "fwd": cur["fwd"], "fwd_minus_effr_bp": cur["fwd_minus_effr_bp"],
             "keys": [o["output_id"] for o in outs], "note": POLICY_PATH_NOTE,
             "blocked_alternatives": {"cme_fedwatch": "CME data terms: no collection/derivatives/AI use",
                                      "atlanta_fed_mpt": "built on CME SOFR options under CME permission; same restriction",
                                      "fred": "ADR-0001 (no storage, no AI use)",
                                      "nyfed_markets_api": "registered D-118 (realised SOFR/EFFR, percentiles, target range); "
                                                           "anchors in nyfed_rates / T:fed:implied:nyfed_h15:*; no odds"}}
    return block, outs, gaps


# ---------------------------------------------------------------- NY Fed reference-rate anchors (D-118) ---------------

NYFED_NOTE = ("NY Fed reference rates (SOFR, EFFR, OBFR, TGCR, BGCR, SOFR averages) are REALISED overnight rates, subject "
              "to the Terms of Use posted at newyorkfed.org; the New York Fed does not endorse this republication. "
              "Spreads, changes and H.15 combinations are invest-agent derived values. NOT policy probabilities: the API "
              "has no futures or options.")
NYFED_PATH_PREFIX = "T:fed:implied:nyfed_h15:"


def _nyfed_series(nyfed_outputs) -> tuple[dict, dict, list]:
    """-> ({TYPE: {date: rate}}, {TYPE: latest meta}, [target-range points])."""
    ser, meta, rng = {}, {}, []
    for o in nyfed_outputs or []:
        oid = str(o.get("output_id", ""))
        if not oid.startswith("T:rates:nyfed:"):
            continue
        if oid == "T:rates:nyfed:series:target_range":
            rng = list(o.get("value") or [])
        elif oid.startswith("T:rates:nyfed:series:") and isinstance(o.get("value"), list):
            ser[oid.rsplit(":", 1)[1].upper()] = {p["session"]: float(p["value"]) for p in o["value"]}
        elif (o.get("meta") or {}).get("type") and not oid.startswith("T:rates:nyfed:series:"):
            m = o["meta"]
            if m["type"] != "SOFRAI":
                meta[m["type"]] = {**m, "rate": o.get("value"), "output_id": oid, "available_at": o.get("available_at")}
            else:
                meta.setdefault("SOFRAI", {})[oid.split(":")[3].replace("sofr_", "")] = {"value": o.get("value"),
                                                                                       "output_id": oid,
                                                                                       "date": m.get("effective_date")}
    return ser, meta, rng


def _last_range_change(rng: list) -> dict | None:
    pts = [p for p in rng if p.get("from") is not None and p.get("to") is not None]
    for a, b in zip(reversed(pts[:-1]), reversed(pts[1:])):
        if (a["from"], a["to"]) != (b["from"], b["to"]):
            return {"effective_date": b["session"], "from": [a["from"], a["to"]], "to": [b["from"], b["to"]],
                    "change_bp": round((b["from"] - a["from"]) * 100, 1)}
    return None


def nyfed_policy_anchor(nyfed_outputs, fed_outputs, cutoff: str) -> tuple[dict, list, list]:
    """-> (block, outputs, gaps). Realised money-market anchors from the NY Fed API plus H.15 bills measured against
    SOFR and the target-range midpoint. Every output: proxy/derived, is_probability=False."""
    ser, meta, rng = _nyfed_series(nyfed_outputs)
    if "SOFR" not in meta or "EFFR" not in meta:
        return ({"status": "unavailable", "note": NYFED_NOTE}, [],
                ["nyfed: SOFR/EFFR not in the packet; no NY Fed anchors"])
    sofr, effr = meta["SOFR"], meta["EFFR"]
    day = effr["effective_date"]
    avail = max(sofr["available_at"], effr["available_at"])
    outs = []

    def add(oid, label, val, unit, inputs, m, av=avail):
        outs.append(_out(oid, "rates", label, val, unit, av, ["nyfed_markets"] + (["fed_ddp"] if "h15" in oid else []),
                         inputs, {**m, "derived": True, "proxy": True, "is_probability": False, "note": NYFED_NOTE}))
    if sofr["effective_date"] == day:
        add(f"T:rates:nyfed:spread:sofr_effr:{day}", "SOFR minus EFFR (secured vs unsecured overnight)",
            round((sofr["rate"] - effr["rate"]) * 100, 1), "bp", [sofr["output_id"], effr["output_id"]], {"session": day})
    for t in ("SOFR", "EFFR"):
        m = meta[t]
        if all(k in m for k in ("p1", "p99", "p25", "p75")):
            add(f"T:rates:nyfed:dispersion:{t.lower()}:{m['effective_date']}", f"{t} percentile dispersion (p99-p1)",
                round((m["p99"] - m["p1"]) * 100, 1), "bp", [m["output_id"]],
                {"session": m["effective_date"], "p75_p25_bp": round((m["p75"] - m["p25"]) * 100, 1),
                 "rate_minus_p25_bp": round((m["rate"] - m["p25"]) * 100, 1)}, m["available_at"])
        days = sorted(ser.get(t, {}))
        for lag, k in (("1d", 1), ("5d", 5)):
            if len(days) > k:
                d0, d1 = days[-1 - k], days[-1]
                add(f"T:rates:nyfed:chg{lag}:{t.lower()}:{d1}", f"{t} change over {lag}",
                    round((ser[t][d1] - ser[t][d0]) * 100, 1), "bp", [f"T:rates:nyfed:series:{t.lower()}"],
                    {"session": d1, "from": d0}, m["available_at"])
    rng_block = None
    if effr.get("target_from") is not None and effr.get("target_to") is not None:
        lo, hi = effr["target_from"], effr["target_to"]
        mid = round((lo + hi) / 2, 4)
        last = _last_range_change(rng)
        rng_block = {"effective_date": day, "from": lo, "to": hi, "mid": mid, "last_change_in_window": last,
                     "basis": "FOMC target range as carried on the NY Fed EFFR row (realised, not expected)"}
        add(f"T:rates:nyfed:target_range:{day}", "FOMC target range midpoint (NY Fed EFFR row)", mid, "percent",
            [effr["output_id"]], {"session": day, "from": lo, "to": hi, "last_change_in_window": last})
        add(f"T:rates:nyfed:effr_minus_floor:{day}", "EFFR minus target-range floor", round((effr["rate"] - lo) * 100, 1),
            "bp", [effr["output_id"]], {"session": day, "range_width_bp": round((hi - lo) * 100, 1)})
    ai = meta.get("SOFRAI") or {}
    if "avg30" in ai and sofr.get("rate") is not None:
        add(f"T:rates:nyfed:sofr_minus_avg30:{sofr['effective_date']}", "SOFR minus its 30-day compounded average",
            round((sofr["rate"] - ai["avg30"]["value"]) * 100, 1), "bp", [sofr["output_id"], ai["avg30"]["output_id"]],
            {"session": sofr["effective_date"], "avg30_date": ai["avg30"].get("date"),
             "note_extra": "realised drift; backward-looking"})
    # H.15 bills vs SOFR and the range midpoint (same H.15 session; SOFR/range from the latest NY Fed day <= that session)
    h15 = _h15_series(fed_outputs)
    path = {}
    hdays = sorted(set(h15.get("RIFLGFCM03", {})) & set(h15.get("RIFLGFCM06", {})) & set(h15.get("RIFLGFCY01", {})))
    gaps = []
    if hdays:
        hd = hdays[-1]
        sdays = [d for d in sorted(ser.get("SOFR", {})) if d <= hd]
        ys = {t: h15.get(sid, {}).get(hd) for t, sid, _ in POLICY_PATH_TENORS}
        fwd = {"3m6m": (ys["6m"] * 6 - ys["3m"] * 3) / 3, "6m12m": (ys["1y"] * 12 - ys["6m"] * 6) / 6}
        if ys.get("2y") is not None:
            fwd["1y2y"] = (ys["2y"] * 24 - ys["1y"] * 12) / 12
        h_in = [f"T:rates:fed_h15:series:{s}" for s in ("RIFLGFCM03", "RIFLGFCM06", "RIFLGFCY01")]
        from .free_evidence import session_available_at
        h_av = max(session_available_at(hd), avail)
        if sdays:
            sd = sdays[-1]
            sv = ser["SOFR"][sd]
            path["vs_sofr_bp"] = {t: round((y - sv) * 100, 1) for t, y in ys.items() if y is not None}
            for t, bp in path["vs_sofr_bp"].items():
                add(f"{NYFED_PATH_PREFIX}spread:{t}_sofr:{hd}", f"H.15 {t} CMT minus SOFR", bp, "bp",
                    h_in + ["T:rates:nyfed:series:sofr"], {"session": hd, "sofr_date": sd, "tenor": t}, h_av)
        rd = [p for p in rng if p.get("session", "") <= hd and p.get("from") is not None]
        if rd:
            mid = (rd[-1]["from"] + rd[-1]["to"]) / 2
            path["fwd_minus_mid_bp"] = {k: round((v - mid) * 100, 1) for k, v in fwd.items()}
            path["range_mid"] = mid
            for k, bp in path["fwd_minus_mid_bp"].items():
                add(f"{NYFED_PATH_PREFIX}fwd_minus_mid:{k}:{hd}", f"H.15 simple forward {k} minus target-range midpoint",
                    bp, "bp", h_in + ["T:rates:nyfed:series:target_range"],
                    {"session": hd, "range_date": rd[-1]["session"], "range_mid": mid,
                     "steps_25bp_equiv": round(bp / 25, 2),
                     "caveat": "bills carry term premium, supply and bill-OIS/SOFR basis; steps are a scale, not odds"},
                    h_av)
            if "3m" in ys and ys["3m"] is not None:
                add(f"{NYFED_PATH_PREFIX}spread:3m_mid:{hd}", "H.15 3m CMT minus target-range midpoint",
                    round((ys["3m"] - mid) * 100, 1), "bp", h_in + ["T:rates:nyfed:series:target_range"],
                    {"session": hd, "range_date": rd[-1]["session"], "steps_25bp_equiv": round((ys["3m"] - mid) * 4, 2)},
                    h_av)
        path["h15_session"] = hd
    else:
        gaps.append("nyfed: H.15 bills not in the packet; no bills-vs-SOFR anchor")
    if (datetime.fromisoformat(cutoff.replace("Z", "+00:00")).date() - datetime.fromisoformat(day).date()).days > 4:
        gaps.append(f"nyfed: latest EFFR day {day} is stale vs the cutoff")
    block = {"status": "ok", "session": day,
             "sofr": {k: sofr.get(k) for k in ("effective_date", "rate", "p1", "p25", "p75", "p99", "volume_bn", "revised")},
             "effr": {k: effr.get(k) for k in ("effective_date", "rate", "p1", "p25", "p75", "p99", "volume_bn", "revised")},
             "others": {t: {"effective_date": meta[t]["effective_date"], "rate": meta[t]["rate"]}
                        for t in ("OBFR", "TGCR", "BGCR") if t in meta},
             "sofr_averages": {k: v["value"] for k, v in ai.items()},
             "target_range": rng_block, "bills_vs_anchors": path,
             "keys": [o["output_id"] for o in outs], "is_probability": False, "note": NYFED_NOTE,
             "attribution": "Source: Federal Reserve Bank of New York (Terms of Use at newyorkfed.org); contract nyfed_markets, D-118"}
    return block, outs, gaps


# ---------------------------------------------------------------- BLS prints --------------------------------------------

def _bls_post(url: str, body: dict, timeout: float = 30.0):
    from ..common import config
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"User-Agent": config.user_agent(url), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(5_000_000)


def fetch_bls(year: int, *, post=_bls_post) -> tuple[bytes | None, str]:
    """-> (body, api label). v2 when BLS_API_KEY is in the process env, else v1 unregistered."""
    body = {"seriesid": list(BLS_PRINT_SERIES), "startyear": str(year - 1), "endyear": str(year)}
    label = "v1"
    key = os.environ.get("BLS_API_KEY")       # exported by agent.cli.maybe_load_box_env (D-115); never read here
    url = BLS_V1
    if key:
        body["registrationkey"] = key
        url, label = BLS_V2, "v2"
    try:
        return post(url, body), label
    except Exception:
        return None, label


def parse_bls_prints(body: bytes) -> dict:
    j = json.loads(body)
    if j.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(f"BLS status {j.get('status')}")
    out = {}
    for s in (j.get("Results") or {}).get("series") or []:
        sid = s.get("seriesID")
        pts = []
        for d in s.get("data") or []:
            per = d.get("period", "")
            if not per.startswith("M") or per == "M13":
                continue
            try:
                v = float(d["value"])
            except (TypeError, ValueError, KeyError):
                continue
            pts.append({"month": f"{d['year']}-{per[1:]}", "value": v,
                        "preliminary": any((f or {}).get("code") == "P" for f in d.get("footnotes") or [])})
        out[sid] = sorted(pts, key=lambda p: p["month"])
    return out


BLS_SURPRISE_WINDOW = 12


def _print_vs_trailing(pts: list, kind: str, window: int = BLS_SURPRISE_WINDOW) -> dict | None:
    """Latest monthly change (pct for index series, level change otherwise) vs the mean/stdev of the previous
    `window` monthly changes in the same vintage. Needs >= 6 prior changes."""
    ch = []
    for a, b in zip(pts, pts[1:]):
        ch.append((b["value"] / a["value"] - 1) * 100 if kind == "index" else b["value"] - a["value"])
    if len(ch) < 7:
        return None
    hist = ch[-(window + 1):-1]
    mu = sum(hist) / len(hist)
    sd = math.sqrt(sum((x - mu) ** 2 for x in hist) / (len(hist) - 1))
    if sd == 0:
        return None
    return {"z": round((ch[-1] - mu) / sd, 3), "latest_change": round(ch[-1], 4), "trailing_mean": round(mu, 4),
            "trailing_sd": round(sd, 4), "n": len(hist), "change_unit": "pct" if kind == "index" else "level"}


def bls_outputs(parsed: dict, prev_vintage: dict | None, retrieved_at: str) -> tuple[list, list]:
    outs, revisions = [], []
    prev_vintage = prev_vintage or {}
    for sid, pts in sorted(parsed.items()):
        meta = BLS_PRINT_SERIES.get(sid)
        if not meta or not pts:
            continue
        last = pts[-1]
        m = {"series": sid, "month": last["month"], "preliminary": last["preliminary"], "label": meta["label"]}
        if len(pts) >= 2:
            prev = pts[-2]
            if meta["kind"] == "index":
                m["mom_pct"] = round((last["value"] / prev["value"] - 1) * 100, 4)
            else:
                m["mom_change"] = round(last["value"] - prev["value"], 4)
        yo = next((p for p in pts if p["month"] == f"{int(last['month'][:4]) - 1}{last['month'][4:]}"), None)
        if yo and meta["kind"] == "index":
            m["yoy_pct"] = round((last["value"] / yo["value"] - 1) * 100, 4)
        oid = f"T:macro:bls:{sid}:{last['month']}"
        outs.append(_out(oid, "macro", f"BLS {meta['label']} ({last['month']})", last["value"], meta["unit"],
                         retrieved_at, ["bls"], [], m))
        z = _print_vs_trailing(pts, meta["kind"])
        if z:
            outs.append(_out(f"T:macro:bls:surp:{sid}:{last['month']}", "macro",
                             f"BLS {sid} {last['month']} change vs trailing {z['n']}-month mean (z, no-consensus model)",
                             z["z"], "stdev", retrieved_at, ["bls"], [oid], {**z, "is_estimate": True,
                             "basis": "expectation = mean of the prior monthly changes in this vintage; NOT a street "
                                      "consensus (none licence-cleared)"}))
        old = {p["month"]: p["value"] for p in prev_vintage.get(sid) or []}
        for p in pts[-4:]:
            if p["month"] in old and old[p["month"]] != p["value"]:
                revisions.append({"series": sid, "month": p["month"], "old": old[p["month"]], "new": p["value"]})
                outs.append(_out(f"T:macro:bls:rev:{sid}:{p['month']}", "macro", f"BLS {sid} {p['month']} revision",
                                 round(p["value"] - old[p["month"]], 4), meta["unit"], retrieved_at, ["bls"], [oid],
                                 {"old": old[p["month"]], "new": p["value"]}))
    return outs, revisions


def studies_bls_baseline(as_of: str, base: Path | None = None) -> tuple[dict | None, str | None]:
    """Seed revision baseline: the latest pinned studies BLS v1 snapshot retrieved BEFORE as_of (studies/data/snapshots,
    hash-chained manifest). Covers CUSR0000SA0, CES0000000001, LNS14000000 of the daily set. -> ({sid: [points]}, label)."""
    from ..adapters import bls as B
    from ..snapshots import SnapshotStore
    if base is None:
        from ..studies import STUDIES_BASE as base
    st = SnapshotStore(base)
    ents = [e for e in st.entries() if e.get("source_key") == BLS_STUDIES_KEY and e.get("status") == "ok"
            and e.get("snapshot_id") and str(e.get("retrieved_at_utc", ""))[:10] < as_of]
    if not ents:
        return None, None
    e = ents[-1]
    from ..snapshots import SnapshotError
    try:
        raw = st.load_bytes(e)
    except SnapshotError:
        # The manifest is published but raw studies snapshots are not (D-085 export, studies/data/* EXCLUDE):
        # a missing file means "no seed on this box", the same as no manifest entry.
        return None, None
    out = {}
    for o in B.parse(raw, e["snapshot_id"], e["retrieved_at_utc"]):
        sid = o.series_id.split(":", 1)[1]
        if sid in BLS_PRINT_SERIES:
            out.setdefault(sid, []).append({"month": o.observation_time[:7], "value": o.value})
    for v in out.values():
        v.sort(key=lambda p: p["month"])
    return (out or None), f"studies:{e['snapshot_id']}@{e['retrieved_at_utc']}"


def _write_vintage(vintage_dir: Path, as_of: str, parsed: dict, api: str) -> None:
    """Atomic write of today's vintage (tmp + rename) plus a sidecar with retrieval metadata. Re-runs on the same day
    replace the same-day file only; earlier days are never touched."""
    vintage_dir.mkdir(parents=True, exist_ok=True)
    body = json.dumps(parsed, sort_keys=True)
    tmp = vintage_dir / f".{as_of}.json.tmp"
    tmp.write_text(body)
    os.replace(tmp, vintage_dir / f"{as_of}.json")
    import hashlib
    (vintage_dir / f"{as_of}.meta.json").write_text(json.dumps(
        {"as_of": as_of, "api": api, "sha256": hashlib.sha256(body.encode()).hexdigest(),
         "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "series": sorted(parsed)}, sort_keys=True))


def bls_vintage_dir() -> Path:
    """Resolved per call so INVEST_AGENT_BLS_VINTAGE_DIR (tests, alternative persistent disk) takes effect."""
    env = os.environ.get("INVEST_AGENT_BLS_VINTAGE_DIR")
    return Path(env) if env else BLS_VINTAGE_DIR


def load_bls(as_of: str, cutoff: str, *, fetch=fetch_bls, vintage_dir: Path | None = None,
             studies_seed=studies_bls_baseline) -> tuple[dict, list, list]:
    """-> (block, tool outputs, gaps). Revisions compare against the latest earlier daily vintage on disk; when none
    exists, against the pinned studies vintage (seed) for the series it covers. Today's vintage is always persisted
    so the next run has a daily baseline."""
    gaps = []
    body, api = fetch(int(as_of[:4]))
    if not body:
        return {"status": "unavailable", "api": api}, [], [f"bls: API fetch failed ({api})"]
    try:
        parsed = parse_bls_prints(body)
    except Exception as e:
        return {"status": "unavailable", "api": api}, [], [f"bls: unreadable response ({type(e).__name__})"]
    prev = None
    prev_name = None
    baseline_kind = None
    vintage_dir = Path(vintage_dir) if vintage_dir is not None else bls_vintage_dir()
    try:
        if vintage_dir.exists():
            older = sorted(p for p in vintage_dir.glob("????-??-??.json") if p.stem < as_of)
            if older:
                prev_name = older[-1].stem
                prev = json.loads(older[-1].read_text())
                baseline_kind = "daily_vintage"
    except Exception:
        gaps.append("bls: earlier vintage unreadable")
    if prev is None and studies_seed is not None:
        try:
            prev, prev_name = studies_seed(as_of)
            baseline_kind = "studies_seed" if prev else None
        except Exception:
            prev, prev_name = None, None
    persisted = True
    try:
        _write_vintage(vintage_dir, as_of, parsed, api)
    except Exception:
        persisted = False
        gaps.append("bls: vintage cache unwritable; next run has no daily baseline")
    outs, revs = bls_outputs(parsed, prev, cutoff)
    if prev is None:
        gaps.append("bls: no earlier stored vintage; revisions start from this vintage")
    elif baseline_kind == "studies_seed":
        missing = sorted(set(parsed) - set(prev))
        if missing:
            gaps.append(f"bls: studies seed has no prior vintage for {', '.join(missing)}; revisions for those start now")
    block = {"status": "ok", "api": api, "series": sorted(parsed), "keys": [o["output_id"] for o in outs],
             "revisions": revs, "revision_baseline_vintage": prev_name, "revision_baseline_kind": baseline_kind,
             "vintage_persisted": persisted,
             "note": "Source: BLS (public domain). Values are the latest vintage at retrieval; payroll and SA CPI are revised. "
                     "Revisions compare against the latest earlier daily vintage, else the pinned studies vintage."}
    return block, outs, gaps


# ---------------------------------------------------------------- learning meta -----------------------------------------

def learning_meta(base: Path, as_of: str) -> dict:
    """Registered DF-RATES / DF-FX forecast cards for as_of. Not evidence: no skill claim is attached."""
    path = Path(base) / "registry" / "registry.jsonl"
    cards = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            mv = r.get("methodology_version") or ""
            if not (mv.startswith("DF-RATES") or mv.startswith("DF-FX")):
                continue
            if not str(r.get("family_id") or "").endswith(as_of):
                continue
            cards[r.get("family_id")] = ({"record_id": r.get("record_id"), "family_id": r.get("family_id"), "rule": mv,
                          "instrument_id": r.get("instrument_id"), "evaluation_date": r.get("evaluation_date"),
                          "probability": r.get("probability"), "price_interval": r.get("price_interval"),
                          "threshold": (r.get("outcome_spec") or {}).get("threshold"),
                          "information_cutoff": r.get("information_cutoff"), "status": "registered_unscored"})  # last entry wins
    return {"label": "learning_meta (NOT evidence; do not cite as skill or signal)", "cards": list(cards.values()),
            "note": "Deterministic heuristics that exercise the learning loop. No evidence of skill (DF-RATES/1, DF-FX/1)."}
