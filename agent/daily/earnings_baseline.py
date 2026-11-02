"""EX-99.1 surprise baselines from the issuer's OWN filings (WC2 / D-046 path; post DAC r3 dual abstain, 28 Oct 2026).

r3 QNT/MAC abstained on PEAD because EX-99.1 numeric facts were levels without a street consensus. Third-party
consensus (Yahoo, Zacks, earnings calendars) stays blocked (docs/WEB_COLLECTION.md, D-046). This module builds the
classic no-consensus expectation instead:

  srw        seasonal random walk: E[Q_t] = Q_{t-4} (same fiscal quarter one year earlier).
  srw_drift  Foster (1977) / Bernard-Thomas (1989) SRW with drift: E[Q_t] = Q_{t-4} + mean(Q_s - Q_{s-4}) over up to 8
             prior seasonal differences; SUE = (A_t - E[Q_t]) / stdev(those differences). Needs >= 4 differences.
  yoy_stated the YoY % the issuer itself states in the cited EX-99.1 sentence ("increased 10.6% to $690.9 million").
             Not an estimate: a quote of the press release.

History sources, in order (all SEC EDGAR, public; contract `sec_edgar`, allowed_ai_use=True):
  1. companyfacts XBRL snapshots already in data/snapshots (fetched by the daily inputs for the universe, or by
     `ensure_companyfacts` on a box-env run for the 8-K calendar CIKs). Point in time: only facts with
     `filed` strictly before the 8-K acceptance date (UTC) are used, so the current quarter's 10-Q never leaks in.
  2. Earlier EX-99.1 vintages in the vintage store (v2 numeric facts) for the same ticker and fiscal quarter of
     the prior fiscal year.
A missing history is recorded as a gap. No number is invented; every estimate output carries is_estimate=True.

Cite keys (next to T:sec:8k:ex99:<ACC>:<metric>):
  T:sec:8k:ex99:<ACC>:<metric>:est:srw          estimate (USD or USD/share)        is_estimate
  T:sec:8k:ex99:<ACC>:<metric>:surprise:srw     (A - E) / |E|                        is_estimate (vs a model, not street)
  T:sec:8k:ex99:<ACC>:<metric>:est:srw_drift    estimate                             is_estimate
  T:sec:8k:ex99:<ACC>:<metric>:sue:srw_drift    standardised unexpected earnings     is_estimate
  T:sec:8k:ex99:<ACC>:<metric>:yoy_stated       issuer-stated YoY %                  quote
  T:sec:8k:next_window:<CIK>                    cadence-based next 8-K 2.02 window   is_estimate (WC2)
"""
from __future__ import annotations

import json
import re
import statistics
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REVENUE_CONCEPTS = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                    "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense")
EPS_CONCEPTS = ("EarningsPerShareDiluted",)
QUARTER_DAYS = (80, 100)          # discrete fiscal quarter duration
RELEASE_MIN_LAG_D = 15            # quarters ending < 15 d before the release are not history (the released quarter)
RATIO_SANITY = (0.4, 2.5)         # A / Q_{t-4} outside this -> concept or scope mismatch suspected; no surprise emitted
STATED_YOY_TOL = 0.03             # XBRL Q_{t-4} vs the prior value implied by the issuer-stated YoY
MIN_DIFFS_SUE = 4
MAX_DIFFS = 8
SCOPE_NOTE = ("Model expectation from the issuer's own prior SEC filings (no street consensus; Yahoo/Zacks/third-party "
              "calendars not used, D-046). PEAD-style surprise vs SRW is a known weaker proxy than analyst surprise.")
YOY_RX = re.compile(r"\b(increase[sd]?|up|grew|growth|rose|higher|decrease[sd]?|down|decline[sd]?|fell|lower)\b"
                    r"(?:\s+(?:of|by))?\s+(\d{1,3}(?:\.\d+)?)\s?%", re.I)
YOY_RX_REV = re.compile(r"(\d{1,3}(?:\.\d+)?)\s?%\s+(increase|decrease|decline|growth|higher|lower)", re.I)
NEG_WORDS = ("decrease", "down", "decline", "fell", "lower")


def _d(s: str) -> date:
    return date.fromisoformat(str(s)[:10])


def _out(oid, label, value, unit, available_at, inputs, meta):
    return {"output_id": oid, "tool": "filing", "label": label, "value": value, "unit": unit, "inputs": inputs,
            "sources": ["sec_edgar"], "available_at": available_at, "null_reason": None, "meta": meta}


# ---------------------------------------------------------------- companyfacts -> discrete quarters ---------------------

def discrete_quarters(units: list[dict], filed_before: date) -> list[dict]:
    """XBRL fact rows of one concept/unit -> discrete quarters [{start,end,value,filed,form,derived}] known before
    `filed_before` (strict). Latest filing wins per period end (as known at the time). Q4 = FY - (Q1+Q2+Q3) when the
    10-K carries only the annual figure (labelled derived='q4_by_subtraction')."""
    by_end_q, by_end_fy = {}, {}
    for r in units or []:
        try:
            st, en, fl = _d(r["start"]), _d(r["end"]), _d(r["filed"])
            v = float(r["val"])
        except (KeyError, TypeError, ValueError):
            continue
        if fl >= filed_before:
            continue
        n = (en - st).days
        rec = {"start": st.isoformat(), "end": en.isoformat(), "value": v, "filed": fl.isoformat(),
               "form": r.get("form"), "derived": None}
        if QUARTER_DAYS[0] <= n <= QUARTER_DAYS[1]:
            cur = by_end_q.get(en)
            if cur is None or cur["filed"] <= rec["filed"]:
                by_end_q[en] = rec
        elif 350 <= n <= 380:
            cur = by_end_fy.get(en)
            if cur is None or cur["filed"] <= rec["filed"]:
                by_end_fy[en] = rec
    for en, fy in by_end_fy.items():
        if any(abs((en - e).days) <= 7 for e in by_end_q):
            continue
        st = _d(fy["start"])
        qs = sorted((q for e, q in by_end_q.items() if st < e < en - timedelta(days=60)), key=lambda q: q["end"])
        if len(qs) == 3 and _d(qs[0]["start"]) - st <= timedelta(days=7):
            v = fy["value"] - sum(q["value"] for q in qs)
            by_end_q[en] = {"start": (_d(qs[-1]["end"]) + timedelta(days=1)).isoformat(), "end": en.isoformat(),
                            "value": round(v, 6), "filed": fy["filed"], "form": fy["form"], "derived": "q4_by_subtraction"}
    return [by_end_q[e] for e in sorted(by_end_q)]


def _concept_series(facts: dict, concepts, unit: str, filed_before: date) -> tuple[str | None, list[dict]]:
    """Pick the concept whose latest known discrete quarter is the most recent (ties: list order)."""
    best, best_q = None, []
    g = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    for c in concepts:
        rows = ((g.get(c) or {}).get("units") or {}).get(unit)
        if not rows:
            continue
        qs = discrete_quarters(rows, filed_before)
        if qs and (not best_q or qs[-1]["end"] > best_q[-1]["end"]):
            best, best_q = c, qs
    return best, best_q


def seasonal_estimates(hist: list[dict], accepted: date) -> dict | None:
    """hist: discrete quarters known before the release, ascending. The released quarter t is assumed to be the one
    ending ~91 d after hist[-1] (verified: t-1 must end 60-200 d before the release). -> SRW / SRW-drift inputs."""
    if len(hist) < 4:
        return None
    last_end = _d(hist[-1]["end"])
    lag = (accepted - last_end).days
    if not 60 <= lag <= 200:
        return {"error": f"latest known quarter ends {hist[-1]['end']} ({lag} d before release); quarter t ambiguous"}
    t_end = last_end + timedelta(days=91)
    # t-4: the quarter ending ~1 year before t
    t4 = min(hist, key=lambda q: abs((_d(q["end"]) - (t_end - timedelta(days=365))).days))
    if abs((_d(t4["end"]) - (t_end - timedelta(days=365))).days) > 20:
        return {"error": "no quarter one year before the released quarter in the filed history"}
    by_end = {q["end"]: q for q in hist}
    ends = sorted(by_end)
    diffs = []
    for e in ends:
        prev = min(ends, key=lambda x: abs((_d(x) - (_d(e) - timedelta(days=365))).days))
        if prev != e and abs((_d(prev) - (_d(e) - timedelta(days=365))).days) <= 20:
            diffs.append({"end": e, "diff": by_end[e]["value"] - by_end[prev]["value"]})
    diffs = diffs[-MAX_DIFFS:]
    return {"t_end_assumed": t_end.isoformat(), "t_minus_4": t4, "t_minus_1": hist[-1], "seasonal_diffs": diffs}


# ---------------------------------------------------------------- issuer-stated YoY ------------------------------------

def stated_yoy(sentence: str, match: str | None = None) -> float | None:
    """Issuer-stated YoY % in the fact sentence, signed. None when the sentence has no single unambiguous % change."""
    s = sentence or ""
    hits = [(m.start(), m.group(1).lower(), float(m.group(2))) for m in YOY_RX.finditer(s)]
    hits += [(m.start(), m.group(2).lower(), float(m.group(1))) for m in YOY_RX_REV.finditer(s)]
    if not hits:
        return None
    anchor = s.find(match) if match and match in s else 0
    pos, word, pct = min(hits, key=lambda h: abs(h[0] - anchor))
    if re.search(r"basis[- ]points|bps|margin|constant currency", s[max(0, pos - 40):pos + 60], re.I):
        return None
    return -pct if any(word.startswith(w) for w in NEG_WORDS) else pct


# ---------------------------------------------------------------- per fact baseline ------------------------------------

def fact_baseline(acc: str, fact: dict, sentence: str | None, accepted_utc: str, facts_json: dict | None,
                  prior_ex99: dict | None, ticker: str | None, fiscal_period: str | None,
                  companyfacts_snapshot: str | None = None) -> tuple[list, list]:
    """-> (outputs, gaps) for one EX-99.1 numeric fact (revenue or diluted_eps)."""
    metric = fact.get("metric")
    a = fact.get("value_usd")
    base_id = f"T:sec:8k:ex99:{acc}:{metric}"
    who = ticker or acc
    outs, gaps = [], []
    unit = "USD" if metric == "revenue" else "USD/share"
    common = {"ticker": ticker, "fiscal_period": fiscal_period, "is_estimate": True, "scope": SCOPE_NOTE}
    y = stated_yoy(sentence or "", fact.get("match")) if sentence else None
    if y is not None:
        outs.append(_out(f"{base_id}:yoy_stated", f"{who} {metric} YoY % stated in EX-99.1", y, "percent", accepted_utc,
                         [base_id], {"ticker": ticker, "is_estimate": False, "quote": (sentence or "")[:240],
                                     "basis": "issuer-stated change vs prior-year period, quoted from the EX-99.1"}))
    if metric == "revenue" and fact.get("scope") == "sub_line":
        return outs, gaps + [f"ex99_baseline: {who} revenue figure is a sub-line; no total-revenue baseline"]
    if metric == "diluted_eps" and fact.get("adjusted"):
        return outs, gaps + [f"ex99_baseline: {who} EPS is adjusted/non-GAAP; XBRL baseline is GAAP only"]
    if a is None:
        return outs, gaps
    acc_d = _d(accepted_utc)
    est = None
    if facts_json:
        concept, qs = _concept_series(facts_json, REVENUE_CONCEPTS if metric == "revenue" else EPS_CONCEPTS,
                                      "USD" if metric == "revenue" else "USD/shares", acc_d)
        hist = [q for q in qs if (acc_d - _d(q["end"])).days >= RELEASE_MIN_LAG_D]
        est = seasonal_estimates(hist, acc_d) if hist else None
        if est and "error" not in est:
            est.update({"basis": "sec_companyfacts", "concept": concept, "snapshot": companyfacts_snapshot})
        elif est and "error" in est:
            gaps.append(f"ex99_baseline: {who} {metric}: {est['error']}")
            est = None
    if est is None and prior_ex99 and prior_ex99.get("value_usd") is not None:
        est = {"basis": "prior_ex99_vintage", "t_minus_4": {"value": prior_ex99["value_usd"],
                                                            "end": None, "accession": prior_ex99.get("accession"),
                                                            "fiscal_period": prior_ex99.get("fiscal_period")},
               "seasonal_diffs": []}
    if est is None:
        return outs, gaps + [f"ex99_baseline: {who} {metric}: no prior-year same-quarter value in filed history "
                             "(companyfacts snapshot or earlier EX-99.1 vintage); not estimated"]
    q4v = est["t_minus_4"]["value"]
    ratio = a / q4v if q4v else None
    meta = {**common, "basis": est["basis"], "concept": est.get("concept"), "companyfacts_snapshot": est.get("snapshot"),
            "t_minus_4": est["t_minus_4"], "t_end_assumed": est.get("t_end_assumed"), "actual": a}
    if y is not None and q4v and metric == "revenue":
        implied_prior = a / (1 + y / 100.0)
        meta["stated_yoy_check"] = {"implied_prior": round(implied_prior, 2),
                                    "rel_diff_vs_t_minus_4": round(abs(implied_prior - q4v) / abs(q4v), 4)}
        if meta["stated_yoy_check"]["rel_diff_vs_t_minus_4"] > STATED_YOY_TOL:
            meta["stated_yoy_check"]["flag"] = "mismatch: concept, scope or restatement differs from the press release"
    if metric == "revenue" and (ratio is None or not RATIO_SANITY[0] <= ratio <= RATIO_SANITY[1]):
        return outs, gaps + [f"ex99_baseline: {who} revenue/Q(t-4) ratio {ratio} outside sanity band; scope mismatch "
                             "suspected; no surprise emitted"]
    if (meta.get("stated_yoy_check") or {}).get("flag"):
        gaps.append(f"ex99_baseline: {who} {metric}: XBRL t-4 differs from the issuer-stated YoY base by "
                    f"{meta['stated_yoy_check']['rel_diff_vs_t_minus_4']:.1%}")
    outs.append(_out(f"{base_id}:est:srw", f"{who} {metric} SRW expectation (same quarter prior year)", q4v, unit,
                     accepted_utc, [base_id], {**meta, "model": "srw"}))
    if q4v:
        outs.append(_out(f"{base_id}:surprise:srw", f"{who} {metric} surprise vs SRW, (A-E)/|E|",
                         round((a - q4v) / abs(q4v), 6), "ratio", accepted_utc, [base_id, f"{base_id}:est:srw"],
                         {**meta, "model": "srw"}))
    diffs = [d["diff"] for d in est.get("seasonal_diffs") or []]
    if len(diffs) >= MIN_DIFFS_SUE:
        drift = statistics.mean(diffs)
        sd = statistics.stdev(diffs)
        e2 = q4v + drift
        outs.append(_out(f"{base_id}:est:srw_drift", f"{who} {metric} SRW-with-drift expectation", round(e2, 6), unit,
                         accepted_utc, [base_id], {**meta, "model": "srw_drift", "n_diffs": len(diffs),
                                                   "drift": round(drift, 6)}))
        if sd > 0:
            outs.append(_out(f"{base_id}:sue:srw_drift", f"{who} {metric} SUE vs SRW with drift",
                             round((a - e2) / sd, 4), "stdev", accepted_utc, [base_id, f"{base_id}:est:srw_drift"],
                             {**meta, "model": "srw_drift", "n_diffs": len(diffs), "sd_diffs": round(sd, 6),
                              "drift": round(drift, 6)}))
    else:
        gaps.append(f"ex99_baseline: {who} {metric}: {len(diffs)} seasonal differences (< {MIN_DIFFS_SUE}); SUE not computed")
    return outs, gaps


# ---------------------------------------------------------------- cadence next window (WC2) ---------------------------

def next_window(release_utcs: list[str], today: date) -> dict | None:
    """Same rule as the WC2 sec_8k earnings_calendar (kept stdlib-only so the daily path does not import the
    collection stack): median gap > 30 d between the issuer's own 8-K 2.02 acceptances, +/- 10 d."""
    ds = sorted({_d(t) for t in release_utcs})
    gaps = [(b - a).days for a, b in zip(ds, ds[1:]) if (b - a).days > 30]
    if not gaps:
        return None
    g = statistics.median(gaps)
    lo, hi = ds[-1] + timedelta(days=g - 10), ds[-1] + timedelta(days=g + 10)
    return {"window_start": lo.isoformat(), "window_end": hi.isoformat(), "last_release": ds[-1].isoformat(),
            "basis": f"median gap {g} d over {len(gaps)} gaps (issuer's own 8-K 2.02 cadence)",
            "status": "overdue" if today > hi else "upcoming" if today < lo else "in_window", "is_estimate": True}


# ---------------------------------------------------------------- companyfacts loading ---------------------------------

def companyfacts_from_snapshots(base: Path, cik: int) -> tuple[dict | None, str | None]:
    """Latest ok companyfacts snapshot already on disk (no network). -> (json, snapshot_id)."""
    from ..snapshots import SnapshotStore
    from ..sources import cik10
    st = SnapshotStore(base)
    e = st.latest_ok(f"sec_companyfacts:CIK{cik10(cik)}")
    if not e:
        return None, None
    return json.loads(st.load_bytes(e)), e["snapshot_id"]


def ensure_companyfacts(base: Path, ciks, fetcher, *, max_new: int = 12, sleep_s: float = 0.2) -> list[str]:
    """Box-env only: fetch companyfacts for calendar CIKs that have NO snapshot yet (SnapshotStore enforces the
    sec_edgar licence before any network call). -> gaps."""
    from ..common import config
    from ..snapshots import SnapshotStore
    from ..sources import cik10, sec_companyfacts_url
    gaps = []
    if config.sec_contact_email() is None:
        return [f"ex99_baseline: companyfacts not fetched ({config.sec_status()})"]
    st = SnapshotStore(base)
    n = 0
    for cik in sorted({int(c) for c in ciks}):
        key = f"sec_companyfacts:CIK{cik10(cik)}"
        if st.latest_ok(key):
            continue
        if n >= max_new:
            gaps.append(f"ex99_baseline: companyfacts fetch cap {max_new} reached; CIK {cik} skipped")
            continue
        e = st.fetch_and_store(key, sec_companyfacts_url(cik), "json", fetcher=fetcher)
        n += 1
        time.sleep(sleep_s)                       # polite: well under the SEC 10 requests/s limit
        if e.get("status") != "ok":
            gaps.append(f"ex99_baseline: companyfacts CIK {cik} fetch {e.get('status')}")
    return gaps


# ---------------------------------------------------------------- block --------------------------------------------------

_FP_RX = re.compile(r"Q([1-4])\s*FY(\d{4})")


def _prior_ex99(rows, ticker, fiscal_period, metric):
    m = _FP_RX.fullmatch(str(fiscal_period or "").strip())
    if not m or not ticker:
        return None
    want = f"Q{m[1]} FY{int(m[2]) - 1}"
    for r in reversed(rows or []):
        p = r.get("payload") or {}
        if ticker in (p.get("tickers") or []) and p.get("fiscal_period") == want:
            for f in p.get("numeric_facts") or []:
                if f.get("metric") == metric and f.get("scope") != "sub_line" and not f.get("adjusted"):
                    return {**f, "accession": p.get("accession"), "fiscal_period": want}
    return None


def baseline_block(ex99_evidence: list[dict], sec_rows: list[dict] | None, cutoff: str, *,
                   facts_loader=None) -> tuple[dict, list, list]:
    """ex99_evidence: E:sec:8k:ex99:* items from macro_extras.ex99_block. facts_loader(cik) -> (json|None, snapshot_id).
    -> (block, outputs, gaps)."""
    outs, gaps, rows_out = [], [], []
    today = datetime.fromisoformat(cutoff.replace("Z", "+00:00")).astimezone(timezone.utc).date()
    releases = {}
    for r in sec_rows or []:
        p = r.get("payload") or {}
        if p.get("form") == "8-K" and p.get("accepted_utc") and p.get("cik") is not None:
            if _d(p["accepted_utc"]) <= today:
                releases.setdefault(int(p["cik"]), set()).add(p["accepted_utc"])
    for ev in ex99_evidence or []:
        c = ev.get("content") or {}
        acc, cik, tic = c.get("accession"), c.get("cik"), (c.get("tickers") or [None])[0]
        acc_at = c.get("accepted_utc")
        if not acc or not acc_at:
            continue
        facts_json, snap = (None, None)
        if facts_loader and cik is not None:
            try:
                facts_json, snap = facts_loader(int(cik))
            except Exception:
                gaps.append(f"ex99_baseline: {tic or acc} companyfacts snapshot unreadable")
        sents = c.get("fact_sentences") or []
        keys = []
        for f in c.get("numeric_facts") or []:
            i = f.get("sentence_idx")
            sent = sents[i] if isinstance(i, int) and 0 <= i < len(sents) else None
            o, g = fact_baseline(acc, f, sent, acc_at, facts_json, _prior_ex99(sec_rows, tic, c.get("fiscal_period"),
                                                                                    f.get("metric")),
                                 tic, c.get("fiscal_period"), snap)
            outs += o
            gaps += g
            keys += [x["output_id"] for x in o]
        if not c.get("numeric_facts"):
            if not c.get("fiscal_period") and not any(re.search(r"quarter|three months", x, re.I) for x in sents):
                gaps.append(f"ex99_baseline: {tic or acc} EX-99.1 is not a quarterly results release (no reported-quarter "
                            "revenue/EPS sentence; e.g. M&A or guidance-only 8-K 2.02); nothing to baseline")
            else:
                gaps.append(f"ex99_baseline: {tic or acc} has no parsed numeric facts")
        nw = next_window(sorted(releases.get(int(cik), ())), today) if cik is not None else None
        if nw:
            outs.append(_out(f"T:sec:8k:next_window:{int(cik)}", f"{tic or cik} next 8-K 2.02 window (cadence estimate)",
                             nw["window_start"], "date", acc_at, [f"E:sec:8k:ex99:{acc}"],
                             {**nw, "ticker": tic, "window_end": nw["window_end"]}))
            keys.append(f"T:sec:8k:next_window:{int(cik)}")
        rows_out.append({"accession": acc, "ticker": tic, "companyfacts_snapshot": snap, "keys": keys})
    block = {"schema": "ex99_baseline/1", "rows": rows_out, "note": SCOPE_NOTE,
             "models": {"srw": "E = Q(t-4)", "srw_drift": "E = Q(t-4) + mean seasonal diff (<=8); SUE = (A-E)/sd",
                        "yoy_stated": "issuer-stated % change quoted from the EX-99.1"}}
    return block, outs, gaps
