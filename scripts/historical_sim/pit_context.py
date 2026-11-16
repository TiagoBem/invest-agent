"""Packet v2 context for the lived hist-sim (D-141): additive, point-in-time, compact.

Every number comes from a corpus channel gated by publication time (<= as_of). A channel with no visible
observation is ABSENT; one whose last observation is too old is STALE; one the project has no licence-clean
history for is OUT. Nothing is filled from memory or from a later vintage. Each block carries an evidence id
(``ctx:<block>:<obs>``) and each event an id (``evt:<kind>:<obs>``) that a host answer may cite.

The block is context for the host debate. The deterministic rule brain (rule_dac_v1) does not read it, so the
rule baseline stays comparable across the v1/v2 boundary.
"""
from __future__ import annotations

import json
import os
import statistics
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from agent.core.pit import LeakageError

from .corpus import Corpus, _cut

PACKET_VERSION = 2
COVERAGE_VERSION = "hist-sim-coverage-2026-11-02.1"

# Live capabilities with no licence-clean, point-in-time history for the lived window. Named, not hidden.
OUT_OF_SCOPE = {
    "polymarket": "no market before 2020 and no free PIT archive of quotes; live-only (D-120)",
    "x_narrative": "no licence-clean historical X counts; live drop file only (D-122)",
    "time_machine_5m": "no licence-clean 5-minute pool before IEX HIST; no Yahoo/Stooq (D-102, D-130)",
    "bea_bls_release_calendar": "historical release calendars not on disk; CPI uses the conservative month+2 publication rule",
    "sec_8k_tags": "EDGAR full-index not loaded for the lived window",
    "cfee_settlement": "broker fee settlement is a live paper-ledger mechanic, not a market channel",
    "fomc_statement_text": "FOMC statement text/outcome not in the corpus; the realised target is visible only from the "
                           "NY Fed series (next business day), never filled from memory (D-154)",
}
FOMC_CALENDAR = Path(os.environ.get("HIST_SIM_FOMC_CALENDAR", str(Path(__file__).resolve().parents[2]
                                                                     / "data-cache/historical_sim/agg/fomc_calendar.json")))
FRESH_DAYS = {"curve": 7, "fx_cross": 7, "policy_effr": 7, "cftc_tff": 14, "gdelt": 3}
COT_SLUGS = ("ust_10y", "ust_2y", "ust_bond", "fed_funds", "euro_fx", "es")


def _age(day, obs: str) -> int:
    return (day - datetime.strptime(obs[:10], "%Y-%m-%d").date()).days


def _last(corpus: Corpus, name: str, as_of: datetime):
    return corpus.visible_ext(name, as_of)


def _bp(x):
    return None if x is None else round(100.0 * x, 1)


def _curve(corpus, as_of, ust10):
    t = {n: _last(corpus, n, as_of) for n in ("ust3m", "ust2y", "ust30y")}
    if not ust10 or not any(t.values()):
        return None, "ABSENT"
    obs = ust10[-1].obs
    lvl = {"ust10y": ust10[-1].value}
    partial = False
    for n, pts in t.items():
        lvl[n] = pts[-1].value if pts and pts[-1].obs == obs else None
        # The 30-year bond was not issued 2002-02-18..2006-02-08, so a missing 30y alone is not PARTIAL.
        partial = partial or (lvl[n] is None and n != "ust30y")
    s210 = None if lvl["ust2y"] is None else lvl["ust10y"] - lvl["ust2y"]
    s310 = None if lvl["ust3m"] is None else lvl["ust10y"] - lvl["ust3m"]
    chg63 = None
    two = t["ust2y"]
    if s210 is not None and len(ust10) > 64 and len(two) > 64:
        o_old = ust10[-64].obs
        old2 = [p for p in two[-80:] if p.obs == o_old]
        if old2:
            chg63 = s210 - (ust10[-64].value - old2[0].value)
    blk = {"id": f"ctx:curve:{obs}", "obs": obs, **{k: (None if v is None else round(v, 3)) for k, v in lvl.items()},
           "s2s10s_bp": _bp(s210), "s3m10y_bp": _bp(s310), "s2s10s_chg63_bp": _bp(chg63),
           "inverted_2s10s": None if s210 is None else s210 < 0,
           "source": "US Treasury daily par yield curve"}
    status = "STALE" if _age(as_of.date(), obs) > FRESH_DAYS["curve"] else ("PARTIAL" if partial else "IN")
    return blk, status


def _fx(corpus, as_of):
    out, obs, status = {}, None, "ABSENT"
    for n in ("usdjpy", "gbpusd", "usdchf"):
        pts = _last(corpus, n, as_of)
        if not pts:
            continue
        obs = max(obs or "", pts[-1].obs)
        chg = None if len(pts) < 21 else round(100.0 * (pts[-1].value / pts[-21].value - 1.0), 3)
        out[n] = {"last": round(pts[-1].value, 4), "chg20_pct": chg}
    if not out:
        return None, status
    status = "STALE" if _age(as_of.date(), obs) > FRESH_DAYS["fx_cross"] else "IN"
    return {"id": f"ctx:fx:{obs}", "obs": obs, **out, "source": "ECB euro reference rates, crosses via EUR (derived)"}, status


def _policy(corpus, as_of):
    eff = _last(corpus, "effr", as_of)
    lo = _last(corpus, "fed_target_lo", as_of)
    hi = _last(corpus, "fed_target_hi", as_of)
    if not eff or not lo:
        return None, "ABSENT", []
    obs = eff[-1].obs
    lo, hi = lo[-700:], hi[-700:]  # ~2.8 years of sessions: enough for the 12-month count and the last change
    mid = [(a.value + b.value) / 2.0 for a, b in zip(lo, hi)] if len(hi) == len(lo) else [a.value for a in lo]
    changes = []
    for i in range(1, len(mid)):
        if abs(mid[i] - mid[i - 1]) > 1e-9:
            changes.append((lo[i].obs, mid[i] - mid[i - 1], lo[i].pub))
    last = changes[-1] if changes else None
    yr_ago = (as_of.date() - timedelta(days=365)).isoformat()
    blk = {"id": f"ctx:policy:{obs}", "obs": obs, "effr": eff[-1].value, "target_lo": lo[-1].value,
           "target_hi": hi[-1].value if hi else lo[-1].value,
           "effr_minus_mid_bp": _bp(eff[-1].value - mid[-1]),
           "last_change": None if last is None else {"obs": last[0], "bp": _bp(last[1]),
                                                     "dir": "up" if last[1] > 0 else "down"},
           "days_since_change": None if last is None else _age(as_of.date(), last[0]),
           "changes_12m": {"up": sum(1 for c in changes if c[0] >= yr_ago and c[1] > 0),
                           "down": sum(1 for c in changes if c[0] >= yr_ago and c[1] < 0)},
           "source": "NY Fed EFFR and FOMC target (latest vintage; realised rate, not policy odds)"}
    status = "STALE" if _age(as_of.date(), obs) > FRESH_DAYS["policy_effr"] else "IN"
    return blk, status, changes


def _z(vals, window=52):
    hist = vals[-window:]
    if len(hist) < 26:
        return None
    sd = statistics.pstdev(hist)
    return None if sd <= 0 else round((hist[-1] - statistics.mean(hist)) / sd, 3)


def _cot(corpus, as_of):
    rows, rd = {}, None
    for slug in COT_SLUGS:
        lev = _last(corpus, f"cot_{slug}_lev_pct_oi", as_of)
        am = _last(corpus, f"cot_{slug}_am_pct_oi", as_of)
        if not lev:
            continue
        rd = max(rd or "", lev[-1].obs)
        rows[slug] = {"lev_pct_oi": lev[-1].value, "lev_z52": _z([p.value for p in lev]),
                      "am_pct_oi": am[-1].value if am else None, "am_z52": _z([p.value for p in am]) if am else None}
    if not rows:
        return None, "ABSENT"
    status = "STALE" if _age(as_of.date(), rd) > FRESH_DAYS["cftc_tff"] else "IN"
    return {"id": f"ctx:cot:{rd}", "report_date": rd, "contracts": rows, "descriptive_only": True,
            "note": "CFTC TFF net % of OI; COT signals were rejected in this repo (D-051, D-058)",
            "source": "CFTC COT Traders in Financial Futures (public domain)"}, status


def _news(corpus, as_of):
    if not corpus.gdelt:
        return None, "ABSENT"
    hi = _cut(corpus._gdelt_pubs, as_of)
    lo = bisect_left(corpus._gdelt_pubs, as_of - timedelta(days=7), 0, hi)
    win = corpus.gdelt[lo:hi]
    if not win:
        return None, "STALE"
    for g in (win[0], win[-1]):
        if g.pub > as_of:
            raise LeakageError(f"GDELT bucket published {g.pub.isoformat()} after {as_of.isoformat()}")
    n = sum(g.n for g in win)
    last_added = max(g.added for g in win)
    blk = {"id": f"ctx:news:{last_added}", "added_last": last_added, "events_7d": n,
           "mentions_7d": sum(g.mentions for g in win),
           "avg_tone": round(sum(g.tone_sum for g in win) / n, 3) if n else None,
           "conflict_share": round(sum(g.conflict for g in win) / n, 4) if n else None,
           "material_share": round(sum(g.material for g in win) / n, 4) if n else None,
           "source": "GDELT 1.0 events, pub = DATEADDED + 1 day (retrospective corpus construction before 2013-04)"}
    status = "STALE" if (as_of.date() - datetime.strptime(last_added, "%Y-%m-%d").date()).days > FRESH_DAYS["gdelt"] else "IN"
    return blk, status


@lru_cache(maxsize=4)
def _scheduled_fomc(path: str) -> dict:
    """{decision_day: label} for SCHEDULED meetings only (the Board publishes the schedule before the year starts)."""
    try:
        cal = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    return {str(r["decision"])[:10]: str(r.get("label") or "FOMC meeting") for r in cal.get("scheduled") or []
            if r.get("decision")}


def fomc_release_utc(day: str) -> datetime:
    """Approximate statement release: 14:15 ET before 2013, 14:00 ET from 2013 (always before the 21:00 UTC cutoff)."""
    hm = (14, 15) if day < "2013-01-01" else (14, 0)
    t = datetime.fromisoformat(f"{day}T{hm[0]:02d}:{hm[1]:02d}:00").replace(tzinfo=ZoneInfo("America/New_York"))
    return t.astimezone(timezone.utc)


def fomc_scheduled_event(day: str, as_of: datetime, path: Path | str | None = None) -> dict | None:
    """D-154: PIT event for a scheduled FOMC decision on ``day`` (schedule known in advance). Only the fact that a
    decision is scheduled and its approximate release time; the outcome/statement is not in the corpus."""
    label = _scheduled_fomc(str(path or FOMC_CALENDAR)).get(day)
    if label is None:
        return None
    rel = fomc_release_utc(day)
    return {"id": f"evt:fomc_scheduled_decision:{day}", "kind": "fomc_scheduled_decision", "obs": day,
            "meeting": label, "release_utc_approx": rel.isoformat(),
            "released_before_cutoff": rel <= as_of, "statement_in_corpus": False,
            "note": "Scheduled FOMC decision today (Board published calendar). Statement text and decision are NOT in "
                    "the packet; the target series shows the realised range only from the next business day. "
                    "Do not fill the outcome from memory.",
            "source": "Board of Governors FOMC calendar (fomccalendars.htm / fomchistorical)"}


def _events(corpus, as_of, prev, cpi, mkt, changes):
    """Releases that became visible in (prev, as_of]. Derived from publication times only."""
    if prev is None:
        prev = as_of - timedelta(days=1)
    ev = []

    def new(p):
        return p is not None and prev < p.pub <= as_of

    if cpi and new(cpi[-1]):
        ev.append({"id": f"evt:cpi_print:{cpi[-1].obs[:7]}", "kind": "cpi_print", "obs": cpi[-1].obs[:7],
                   "note": "BLS CPI-U NSA visible under the month+2 rule (not the real release minute)"})
    if mkt and new(mkt[-1]):
        ev.append({"id": f"evt:jkp_month:{mkt[-1].obs[:7]}", "kind": "us_mkt_month", "obs": mkt[-1].obs[:7]})
    for obs, d, pub in changes[-3:]:
        if prev < pub <= as_of:
            ev.append({"id": f"evt:fomc_target_change:{obs}", "kind": "fomc_target_change", "obs": obs,
                       "bp": _bp(d)})
    cot = corpus.visible_ext("cot_ust_10y_lev_pct_oi", as_of)
    if cot and new(cot[-1]):
        ev.append({"id": f"evt:cot_release:{cot[-1].obs}", "kind": "cot_release", "obs": cot[-1].obs})
    fe = fomc_scheduled_event(as_of.date().isoformat(), as_of)  # D-154 (live from the next runner start)
    if fe is not None:
        ev.append(fe)
    return ev


def build_context(corpus: Corpus, as_of: datetime, *, ust10=None, cpi=None, mkt=None, fx_eur=None,
                  prev_as_of: datetime | None = None) -> dict:
    """-> {"context", "events_today", "coverage", "gaps", "evidence_ids"}; every value is visible at as_of."""
    cov = {"ust10y": "IN" if ust10 else "ABSENT", "eurusd": "IN" if fx_eur else "ABSENT",
           "us_mkt": "IN" if mkt else "ABSENT", "cpi": "IN" if cpi else "ABSENT"}
    ctx = {}
    ctx["curve"], cov["curve"] = _curve(corpus, as_of, ust10 or [])
    ctx["fx_cross"], cov["fx_cross"] = _fx(corpus, as_of)
    ctx["policy"], cov["policy_effr"], changes = _policy(corpus, as_of)
    ctx["positioning"], cov["cftc_tff"] = _cot(corpus, as_of)
    ctx["news"], cov["gdelt"] = _news(corpus, as_of)
    cov["iex_bars"] = "OUT" if as_of.date().isoformat() < "2016-12-12" else "ABSENT"
    for k in OUT_OF_SCOPE:
        cov[k] = "OUT"
    events = _events(corpus, as_of, prev_as_of, cpi, mkt, changes)
    gaps = [f"{k}:{v}" for k, v in cov.items() if v in ("ABSENT", "STALE", "PARTIAL")]
    ids = [b["id"] for b in ctx.values() if b] + [e["id"] for e in events]
    return {"context": ctx, "events_today": events, "coverage": cov, "gaps": gaps, "evidence_ids": ids}
