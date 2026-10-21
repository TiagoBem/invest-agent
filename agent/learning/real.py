"""Wiring of the learning loop to the REAL persistent registry (priority 1, t10u).

Pre-registered experiments (declared once, before any of their test cases exist):
  EXP-DF-RATES-1-vs-RW  candidate DF-RATES/1 vs incumbent = its own pre-registered baseline (p = 0.5), Brier loss
  EXP-DF-FX-1-vs-RANGE  candidate DF-FX/1 vs incumbent = the 90-day min-max band, interval score (alpha 0.2)
Daily forecasts overlap (30-day horizon, one per day), so consecutive cases are strongly dependent. Case selection is
therefore NON-OVERLAPPING: walking forward from test_start, a case is used only if its information cutoff is at least
`spacing_days` after the previous used case. min_n counts these independent-ish cases (12 ≈ one year).
Nothing here is evidence of skill until an experiment result passes; synthetic tests only check the plumbing."""
from datetime import datetime, timedelta

from .experiments import Experiments
from .log import LearningError, LearningLog
from ..registry import Registry

PREREG = [
    {"experiment_id": "EXP-DF-RATES-1-vs-RW",
     "hypothesis": "DF-RATES/1 probabilities have lower Brier loss than the pre-registered p = 0.5 baseline on the "
                   "ten-year Treasury above-latest question (non-overlapping 30-day cases)",
     "incumbent": "baseline:p=0.5", "candidate": "DF-RATES/1", "scoring_method": "brier",
     "train_end": "2026-10-20T23:59:59+01:00", "test_start": "2026-10-21T00:00:00+01:00",
     "criteria": {"min_n": 12, "min_mean_improvement": 0.0, "ci_level": 0.95, "n_boot": 2000, "seed": 12345,
                  "must_beat_baseline": False, "case_selection": "non_overlapping", "spacing_days": 30,
                  "methodology_version": "DF-RATES/1"}},
    {"experiment_id": "EXP-DF-FX-1-vs-RANGE",
     "hypothesis": "DF-FX/1 eighty-percent intervals have lower interval score than the 90-day min-max band on the "
                   "ECB EUR/USD reference rate (non-overlapping 30-day cases)",
     "incumbent": "baseline:90d-range-band", "candidate": "DF-FX/1", "scoring_method": "interval_coverage",
     "train_end": "2026-10-20T23:59:59+01:00", "test_start": "2026-10-21T00:00:00+01:00",
     "criteria": {"min_n": 12, "min_mean_improvement": 0.0, "ci_level": 0.95, "n_boot": 2000, "seed": 12345,
                  "must_beat_baseline": False, "case_selection": "non_overlapping", "spacing_days": 30,
                  "methodology_version": "DF-FX/1"}},
]


def declare_preregistered(log: LearningLog) -> list:
    ex, out = Experiments(log), []
    have = {e["experiment_id"] for e in log.entries("experiment")}
    for p in PREREG:
        if p["experiment_id"] in have:
            out.append({"experiment_id": p["experiment_id"], "action": "already declared"})
            continue
        ex.declare(p["experiment_id"], p["hypothesis"], p["incumbent"], p["candidate"], p["scoring_method"],
                   p["train_end"], p["test_start"], p["criteria"])
        out.append({"experiment_id": p["experiment_id"], "action": "declared"})
    return out


def _dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def cases(reg: Registry, methodology: str, test_start: str, spacing_days: int = 30) -> dict:
    fcs = {e["record_id"]: e for e in reg.entries() if e["record_type"] == "forecast"
           and e.get("methodology_version") == methodology}
    evs = [e for e in reg.entries() if e["record_type"] == "evaluation" and e.get("forecast_record_id") in fcs]
    counts = {"forecasts": len(fcs), "evaluations": len(evs), "observed_scored": 0, "missing_or_ambiguous": 0,
              "before_test_start": 0, "skipped_overlap": 0}
    pool = []
    for ev in evs:
        fc = fcs[ev["forecast_record_id"]]
        if ev.get("outcome_status") != "observed" or ev.get("score") is None or ev.get("baseline_score") is None:
            counts["missing_or_ambiguous"] += 1
            continue
        counts["observed_scored"] += 1
        if _dt(fc["information_cutoff"]) < _dt(test_start):
            counts["before_test_start"] += 1
            continue
        pool.append((fc, ev))
    pool.sort(key=lambda x: x[0]["information_cutoff"])
    used, last = [], None
    for fc, ev in pool:
        t = _dt(fc["information_cutoff"])
        if last is not None and t < last + timedelta(days=spacing_days):
            counts["skipped_overlap"] += 1
            continue
        last = t
        used.append({"case_id": fc["record_id"], "information_cutoff": fc["information_cutoff"],
                     "forecast_created_at": fc["created_at_utc"].replace("Z", "+00:00"),
                     "incumbent_loss": ev["baseline_score"], "candidate_loss": ev["score"], "baseline_loss": ev["baseline_score"]})
    open_n = sum(1 for r in fcs if r not in {e["forecast_record_id"] for e in evs})
    counts.update(open_unevaluated=open_n, eligible_cases=len(used))
    return {"cases": used, "counts": counts}


def status(reg: Registry, log: LearningLog) -> dict:
    out = []
    results = {r["experiment_id"]: r for r in log.entries("experiment_result")}
    for e in log.entries("experiment"):
        c = e["criteria"]
        if c.get("case_selection") != "non_overlapping":
            continue
        cs = cases(reg, c["methodology_version"], e["test_start"], c["spacing_days"])
        out.append({"experiment_id": e["experiment_id"], "declared_at": e["declared_at"], "min_n": c["min_n"],
                    **cs["counts"], "ready_to_evaluate": cs["counts"]["eligible_cases"] >= c["min_n"],
                    "result": {k: results[e["experiment_id"]].get(k) for k in ("passed", "n", "reasons", "mean_improvement", "ci")}
                    if e["experiment_id"] in results else None})
    ex = Experiments(log)
    return {"experiments": out, "active_config": ex.active(), "promotions": log.entries("promotion"),
            "note": "investment-performance evidence exists only in a passed experiment result; none yet"}


def evaluate_ready(reg: Registry, log: LearningLog) -> list:
    """Evaluate (one look) only experiments whose eligible non-overlapping cases reached min_n."""
    ex, out = Experiments(log), []
    done = {r["experiment_id"] for r in log.entries("experiment_result")}
    for s in status(reg, log)["experiments"]:
        if s["experiment_id"] in done or not s["ready_to_evaluate"]:
            out.append({"experiment_id": s["experiment_id"], "action": "none",
                        "why": "already evaluated" if s["experiment_id"] in done else f"{s['eligible_cases']}/{s['min_n']} cases"})
            continue
        e = next(x for x in log.entries("experiment") if x["experiment_id"] == s["experiment_id"])
        cs = cases(reg, e["criteria"]["methodology_version"], e["test_start"], e["criteria"]["spacing_days"])["cases"]
        r = ex.evaluate(s["experiment_id"], cs)
        out.append({"experiment_id": s["experiment_id"], "action": "evaluated", "passed": r["passed"], "reasons": r.get("reasons")})
    return out
