"""DAC day packet `debate/<YYYY-MM-DD>/00_pacote.json` (D-111, deepened after the 28 Oct r1 abstain).

The calendar block is filled from vintage JSONL already on disk (8-K item 2.02, BLS iCal, Fed and ECB press RSS,
Eurostat iCal when a file exists) plus the near-term FOMC and ECB meetings recorded in the 28 Oct plan.
This module reads those files with the stdlib. It does not run a collection and it does not import the web-collection
package, so the morning pipeline stays independent of that stack. `calendar_refresh_commands` is the opt-in
refresh path (BLS iCal, SEC 8-K item 2.02, Fed and ECB press RSS). It is not a third-party earnings calendar.

Alpaca price series are not written here. A validated price row carries the IEX close and the cross-check flag only.
`T:price:series:iex:<SYM>` is the IEX close path. Treasury and ECB cite keys are `T:rates:ust:*` and `T:fx:ecb:eurusd`.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

# Same default as the vintage store, duplicated so this file does not import that package.
_DEFAULT_STORE = Path.home() / ".local" / "share" / "invest-agent" / "collections"

# Near-term meetings already written into the 28 Oct plan. Lisbon is UTC+0 on these dates (WEST ended 25 Oct 2026);
# 14:00 America/New_York (EDT, UTC-4) is 18:00 UTC. Not a third-party earnings calendar.
STATIC_MEETINGS = (
    {"source_id": "fomc_public_schedule", "summary": "FOMC policy decision",
     "start": "2026-10-28T18:00:00+00:00",
     "attribution": "Board of Governors public schedule, as recorded in the 28 Oct daily plan (18:00 Europe/Lisbon)."},
    {"source_id": "ecb_public_schedule", "summary": "ECB monetary policy decision",
     "start": "2026-10-29T13:15:00+00:00",
     "attribution": "ECB public schedule, as recorded in the 28 Oct daily plan (13:15 Europe/Lisbon)."},
)

_SOURCES = (
    ("sec_edgar", "earnings_8k"),
    ("bls_release_calendar", "bls"),
    ("fed_press_rss", "fed_press"),
    ("ecb_press_rss", "ecb_press"),
    ("eurostat_release_calendar", "eurostat"),
    ("bea_release_calendar", "bea"),
)

# Opt-in collectors that fill the store this module reads. Not called by the morning pipeline.
CALENDAR_REFRESH_ADAPTERS = (
    "bls_release_calendar",
    "fed_press_rss",
    "ecb_press_rss",
    "eurostat_release_calendar",
    "bea_release_calendar",
)


def calendar_refresh_commands(ciks: list[int] | None = None, store: str | None = None) -> list[list[str]]:
    """Argv lists for `python -m agent.collectors run`. SEC 8-K item 2.02 is included only when CIKs are given.

    BEA is `bea_release_calendar` (D-139). This is not a third-party earnings calendar.
    """
    base = ["python", "-m", "agent.collectors", "run"]
    store_args = ["--store", store] if store else []
    cmds = []
    if ciks:
        cmds.append(base + ["sec_8k_earnings", "--cik", *[str(int(c)) for c in ciks]] + store_args)
    for name in CALENDAR_REFRESH_ADAPTERS:
        cmds.append(base + [name] + store_args)
    return cmds


def store_dirs(base: Path) -> list[Path]:
    paths = [Path(base) / "collections"]
    env = os.environ.get("INVEST_AGENT_COLLECT_DIR")
    if env:
        paths.append(Path(env))
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
        paths.append(_DEFAULT_STORE)
    out, seen = [], set()
    for p in paths:
        key = str(p)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _latest(rows: list[dict]) -> list[dict]:
    latest = {}
    for r in rows:
        latest[r.get("record_key")] = r
    return list(latest.values())


def read_source(dirs: list[Path], source_id: str) -> list[dict] | None:
    """None when no vintage file exists (unavailable). [] when the file exists and has no rows."""
    found = False
    rows = []
    for d in dirs:
        p = d / source_id / "records.jsonl"
        if not p.exists():
            continue
        found = True
        for line in p.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return _latest(rows) if found else None


def _in_window(day: str | None, lo: str, hi: str) -> bool:
    return bool(day) and lo <= day[:10] <= hi


def _ics_events(rows, lo, hi):
    out = []
    for r in rows or []:
        p = r.get("payload") or {}
        start = p.get("start") or ""
        if not _in_window(start, lo, hi):
            continue
        out.append({"summary": p.get("summary"), "start": start, "uid": p.get("uid")})
    return out


def _rss_events(rows, lo, hi):
    out = []
    for r in rows or []:
        p = r.get("payload") or {}
        pub = p.get("published") or ""
        if not _in_window(pub, lo, hi):
            continue
        out.append({"title": p.get("title"), "link": p.get("link"), "published": pub, "guid": p.get("guid")})
    return out


def _earnings_events(rows, lo, hi):
    out = []
    for r in rows or []:
        p = r.get("payload") or {}
        if p.get("form") not in (None, "8-K", "8-K/A"):
            continue
        items = p.get("items") or ""
        if items and "2.02" not in items:
            continue
        acc = p.get("accepted_utc") or ""
        if not _in_window(acc, lo, hi):
            continue
        out.append({"company": p.get("company"), "tickers": p.get("tickers") or [], "accepted_utc": acc,
                    "accession": p.get("accession"), "items": items})
    return out


def _section(rows, events):
    if rows is None:
        return {"status": "unavailable", "events": []}
    return {"status": "ok", "events": events}


def calendar_block(as_of: str, records: dict | None = None, *, past_days: int = 7, future_days: int = 21) -> dict:
    """records: source_id -> list of vintage rows, or None when that source was not on disk.
    A missing key means unavailable. An empty list means the file was read and nothing matched.
    """
    records = records or {}
    day = date.fromisoformat(as_of)
    lo = (day - timedelta(days=past_days)).isoformat()
    hi = (day + timedelta(days=future_days)).isoformat()
    builders = {
        "sec_edgar": _earnings_events,
        "bls_release_calendar": _ics_events,
        "eurostat_release_calendar": _ics_events,
        "bea_release_calendar": _ics_events,
        "fed_press_rss": _rss_events,
        "ecb_press_rss": _rss_events,
    }
    block = {}
    for source_id, name in _SOURCES:
        rows = records.get(source_id) if source_id in records else None
        events = builders[source_id](rows, lo, hi) if rows else []
        block[name] = _section(rows, events)
    meetings = [dict(m) for m in STATIC_MEETINGS if _in_window(m["start"], lo, hi)]
    # D-153: scheduled FOMC decisions from the Board's published calendar (cache, static fallback). Those in the
    # window are listed; when none is, the next one is added with beyond_window=true so the packet always names it.
    seen = {m["start"][:10] for m in meetings if m["source_id"] == "fomc_public_schedule"}
    fomc = [d for d in _fomc_decisions() if d >= as_of]
    inwin = [d for d in fomc if _in_window(d, lo, hi)]
    for d in (inwin or fomc[:1]):
        if d not in seen:
            meetings.append({"source_id": "fomc_public_schedule", "summary": "FOMC policy decision (scheduled)",
                             "start": _fomc_start_utc(d), "beyond_window": d not in inwin,
                             "attribution": "Board of Governors published FOMC calendar (fomccalendars.htm)"})
    block["meetings"] = meetings
    block["window"] = {"from": lo, "to": hi}
    # Legacy key kept for packets and prompts that read `bea_ics` (D-139: the adapter now exists).
    if "bea_release_calendar" in records:
        block["bea_ics"] = {"status": "see calendar.bea", "events": block["bea"].get("events") or []}
    else:
        block["bea_ics"] = {"status": "unavailable", "events": [],
                            "reason": "bea_release_calendar not collected yet (python -m agent.collectors run bea_release_calendar)"}
    return block


# Published FOMC decision days (Board fomccalendars.htm, read 2 Nov 2026 for D-148); used when the cache is absent.
_FOMC_FALLBACK = ("2026-10-28", "2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09")


def _fomc_decisions() -> list[str]:
    env = os.environ.get("INVEST_AGENT_HIST_CACHE")
    root = Path(env) if env else Path(__file__).resolve().parents[2] / "data-cache" / "historical_sim"
    try:
        cal = json.loads((root / "agg" / "fomc_calendar.json").read_text(encoding="utf-8"))
        days = sorted(r["decision"] for r in cal["scheduled"])
        return sorted(set(days) | set(_FOMC_FALLBACK))
    except (OSError, ValueError, KeyError):
        return list(_FOMC_FALLBACK)


def _fomc_start_utc(day: str) -> str:
    from zoneinfo import ZoneInfo
    t = datetime.fromisoformat(day + "T14:00:00").replace(tzinfo=ZoneInfo("America/New_York"))
    return t.astimezone(ZoneInfo("UTC")).isoformat()


def calendar_for(base: Path, as_of: str) -> dict:
    dirs = store_dirs(base)
    records = {}
    for source_id, _name in _SOURCES:
        rows = read_source(dirs, source_id)
        if rows is not None:
            records[source_id] = rows
    return calendar_block(as_of, records)


def _compact(o: dict) -> dict:
    return {"output_id": o.get("output_id"), "value": o.get("value"), "unit": o.get("unit"),
            "available_at": o.get("available_at"), "sources": o.get("sources"), "label": o.get("label"),
            "meta": o.get("meta") or {}}


def _select(bundle: dict, pred) -> list[dict]:
    return [_compact(o) for o in bundle.get("tool_outputs") or [] if pred(o.get("output_id") or "")]


def _price_rows(bundle: dict) -> list[dict]:
    out = []
    for o in bundle.get("tool_outputs") or []:
        oid = o.get("output_id") or ""
        if not oid.startswith("T:price:validated:iex:") or oid.endswith(":rel_diff"):
            continue
        parts = oid.split(":")
        out.append({"output_id": oid, "symbol": parts[4] if len(parts) > 5 else None,
                    "session": parts[5] if len(parts) > 5 else None, "close": o.get("value"),
                    "price_validation": (o.get("meta") or {}).get("price_validation")})
    return out


def _evidence_ids(bundle: dict, prefix: str) -> list[str]:
    return [e["evidence_id"] for e in bundle.get("evidence") or [] if str(e.get("evidence_id", "")).startswith(prefix)]



def _policy_odds_disagreement(odds, model_questions):
    """Polymarket vs printed model p_use; hypothesis only (D-151)."""
    from agent.evaluation.odds_pool import polymarket_model_disagreement
    return polymarket_model_disagreement(odds, model_questions)


def build_day_packet(inputs: dict, bundle: dict, bundle_sha256: str | None = None) -> dict:
    fe = inputs.get("free_evidence") or {}
    cal = fe.get("calendar") or calendar_block(inputs["as_of"], {})
    prices = _price_rows(bundle)
    series = _select(bundle, lambda i: i.startswith("T:price:series:iex:"))
    rates = _select(bundle, lambda i: i.startswith("T:rates:ust:"))
    fx = _select(bundle, lambda i: i.startswith("T:fx:ecb:"))
    fed = _select(bundle, lambda i: i.startswith("T:rates:fed_h15:") or i.startswith("T:fx:fed_h10:"))
    vstats = _select(bundle, lambda i: i.startswith("T:price:rvol20:iex:") or i.startswith("T:price:atr20:iex:"))
    ex99 = _select(bundle, lambda i: i.startswith("T:sec:8k:ex99:"))
    bls = _select(bundle, lambda i: i.startswith("T:macro:bls:"))
    fpath = _select(bundle, lambda i: i.startswith("T:fed:implied:"))
    nyfed = _select(bundle, lambda i: i.startswith("T:rates:nyfed:"))
    nextw = _select(bundle, lambda i: i.startswith("T:sec:8k:next_window:"))
    odds = _select(bundle, lambda i: i.startswith("T:odds:polymarket:"))
    cot = _select(bundle, lambda i: i.startswith("T:positioning:cftc_tff:"))
    xn = _select(bundle, lambda i: i.startswith("T:narrative:x:"))
    ncast = _select(bundle, lambda i: i.startswith(("T:nowcast:", "T:insider:")))
    positioning = cot                                   # PR #6 key alias (D-133)
    return {"schema": "dac_packet/1", "as_of": inputs["as_of"], "information_cutoff": inputs.get("information_cutoff"),
            "bundle_sha256": bundle_sha256,
            "evidence_keys": {"prices": [r["output_id"] for r in prices],
                              "price_series": [r["output_id"] for r in series],
                              "news": _evidence_ids(bundle, "E:news:"),
                              "holdings": _evidence_ids(bundle, "E:portfolio:holdings"),
                              "rates": [r["output_id"] for r in rates],
                              "fx": [r["output_id"] for r in fx],
                              "fed": [r["output_id"] for r in fed],
                              "vehicle_stats": [r["output_id"] for r in vstats],
                              "sec_ex99": [r["output_id"] for r in ex99] + _evidence_ids(bundle, "E:sec:8k:ex99:"),
                              "bls": [r["output_id"] for r in bls],
                              "fed_policy_path": [r["output_id"] for r in fpath],
                              "nyfed": [r["output_id"] for r in nyfed],
                              "earnings_next_window": [r["output_id"] for r in nextw],
                              "policy_odds_market": [r["output_id"] for r in odds],
                              "cot_tff": [r["output_id"] for r in cot],
                              "x_narrative": [r["output_id"] for r in xn],
                              "nowcasts": [r["output_id"] for r in ncast],
                              "policy_odds": [r["output_id"] for r in odds],
                              "positioning": [r["output_id"] for r in positioning],
                              "model_questions": [v["evidence_id"] for v in
                                                  ((fe.get("model_questions") or {}).get("questions") or {}).values()],
                              "model_channels": [v["evidence_id"] for candidates in
                                      (((fe.get("model_questions") or {}).get("channels") or {}).get("questions") or {}).values()
                                      for v in candidates.values() if v.get("promoted")]},
            "prices": prices,
            "price_series": series,
            "rates": rates,
            "fx": fx,
            "fed": fed,
            "policy_odds": odds,
            "positioning": positioning,
            "news": [e for e in bundle.get("evidence") or [] if str(e.get("evidence_id", "")).startswith("E:news:")],
            "holdings": next((e for e in bundle.get("evidence") or [] if e.get("evidence_id") == "E:portfolio:holdings"), None),
            "calendar": cal,
            "vehicles": fe.get("vehicles"),
            "vehicle_stats": vstats,
            "sec_ex99": [e for e in bundle.get("evidence") or [] if str(e.get("evidence_id", "")).startswith("E:sec:8k:ex99:")],
            "sec_ex99_outputs": ex99,
            "fed_policy": fe.get("fed_policy"),
            "fed_policy_path": {**(fe.get("fed_policy_path") or {}), "outputs": fpath} if fe.get("fed_policy_path") else None,
            "nyfed_rates": {**(fe.get("nyfed_rates") or {}), "outputs": nyfed} if fe.get("nyfed_rates") else None,
            "ex99_baseline": {**(fe.get("ex99_baseline") or {}), "next_window_outputs": nextw}
            if fe.get("ex99_baseline") else None,
            "ecb_policy": fe.get("ecb_policy"),
            "bls_prints": {**(fe.get("bls_prints") or {}), "outputs": bls} if fe.get("bls_prints") else None,
            "policy_odds_market": {**(fe.get("policy_odds_market") or {}), "outputs": odds}
            if fe.get("policy_odds_market") else None,
            "cot_tff": {**(fe.get("cot_tff") or {}), "outputs": cot} if fe.get("cot_tff") else None,
            "x_narrative": {**(fe.get("x_narrative") or {}), "outputs": xn} if fe.get("x_narrative") else None,
            # D-153: GDPNow / Cleveland Fed nowcasts and SEC Form 4 purchase breadth (descriptive evidence)
            "nowcasts": {**(fe.get("nowcasts") or {}), "outputs": ncast} if fe.get("nowcasts") else None,
            "learning_meta": fe.get("learning_meta"),
            # D-148: live model-only questions (mq:<question>:<made>); registered in debate/model_questions/ledger.jsonl
            "model_questions": fe.get("model_questions"),
            "policy_odds_disagreement": _policy_odds_disagreement(odds, fe.get("model_questions")),
            "gaps": list(fe.get("gaps") or []),
            "note": "IEX HIST closes and multi-day series may be stored (D-095). Alpaca SIP is an in-memory cross-check "
                    "of the latest session only; Alpaca series are not stored. Benzinga titles are not stored. "
                    "Cite T:rates:ust and T:fx:ecb:eurusd for the morning Treasury and ECB snapshots. "
                    "Fed H.10/H.15 keys are present only when the DDP adapter returned them. "
                    "Polymarket keys are normalised public-market prices, not CME FedWatch. "
                    "CFTC TFF keys are descriptive positioning. "
                    "Fed and ECB press RSS titles sit in the calendar block when that store has been refreshed; "
                    "statement bodies are not stored before release (fed_policy.statement_hook fetches the FOMC statement after "
                    "the scheduled time). Macro vehicles TLT/IEF/FXE/UUP carry IEX series plus T:price:rvol20/atr20 keys. "
                    "EX-99.1 numeric facts cite T:sec:8k:ex99:<ACC>:<metric>; BLS prints cite T:macro:bls:<SERIES>:<YYYY-MM>. "
                    "Front-end policy-path PROXY (not odds): T:fed:implied:h15:* (H.15 bills/CMT minus EFFR, simple forwards). "
                    "NY Fed reference rates (D-118; realised, not odds; Terms of Use at newyorkfed.org): T:rates:nyfed:* "
                    "(SOFR/EFFR levels with percentiles, target range, dispersion, changes) and "
                    "T:fed:implied:nyfed_h15:* (H.15 bills minus SOFR, forwards minus the range midpoint; proxy). "
                    "EX-99.1 model surprises vs the issuer's own prior filings: T:sec:8k:ex99:<ACC>:<metric>:est|surprise:srw, "
                    ":est|sue:srw_drift (is_estimate), :yoy_stated (quote); T:sec:8k:next_window:<CIK> (cadence estimate). "
                    "BLS no-consensus z: T:macro:bls:surp:*. "
                    "Policy odds PROXY (D-120): T:odds:polymarket:<fed|ecb>:<YYYY-MM>:<bucket> = Polymarket prediction-market "
                    "mid, normalised over the meeting's buckets (is_probability, NOT CME FedWatch, thin books flagged). "
                    "policy_odds_disagreement (D-151) compares those side probabilities with printed model p_use as a "
                    "hypothesis (geo-odds pool shown); it does not overwrite DAC p. "
                    "Positioning (D-121): T:positioning:cftc_tff:* = CFTC COT TFF, descriptive only (COT signals rejected "
                    "D-051/D-058). Narrative (D-122): T:narrative:x:* = X post-count attention, never odds. "
                    "Model-only questions (D-148): mq:<question>:<made> = PIT learner probability for Fed hike/cut within 20 obs, "
                    "5-day realized-vol-above-median and 5-day direction; cite p_use (climatology where the learner is not "
                    "`better`), each scored by its own BSS. "
                    "Nowcasts (D-153): T:nowcast:gdpnow:<YYYYqN> (Atlanta Fed GDPNow, % SAAR), "
                    "T:nowcast:cle:<cpi_mm|core_cpi_mm>:<YYYY-MM> (Cleveland Fed, % m/m SA), T:insider:sec_form4:* (SEC "
                    "Form 4 open-market purchase breadth, quarterly data sets, flagged stale); model nowcasts, not "
                    "probabilities. D-153 scored questions (mq:effr_move_5d, mq:cpi_mm_accel_cle, mq:cpicore_mm_accel_cle, "
                    "mq:cpi_mm_above_nowcast, mq:<ust2y|us2s10s|usdjpy>_vol_5d) follow the same p_use gate. "
                    "D-181 scored questions (mq:eurusd_vol_20d, mq:ust2y_vol_20d: next 20-day realized variance above "
                    "its trailing median) follow the same p_use gate. "
                    "Kalshi and Cboe VIX: not used (terms). "
                    "learning_meta is NOT evidence. CME/futures-implied odds: none (licence). Still not free: pre-2016 history, dividends, non-US single stocks. "
                    "Blocked vendors are not used."}


def write_day_packet(base: Path, inputs: dict, bundle: dict, bundle_sha256: str | None = None) -> Path:
    body = build_day_packet(inputs, bundle, bundle_sha256)
    dest = Path(base) / "debate" / inputs["as_of"]
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / "00_pacote.json"
    path.write_text(json.dumps(body, indent=2, sort_keys=True))
    return path
