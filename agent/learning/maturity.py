"""Forecast maturity by a predefined rule, explicit outcome states and evaluation records.

Rule mat/1: a forecast matures at evaluation_date + settle_days (time for the outcome source to publish).
After maturity: observed outcome from a validated, storable source -> scored evaluation.
Missing or ambiguous outcome -> pending until evaluation_date + grace_days, then an evaluation record with
outcome null, outcome_status missing|ambiguous and a reason. Nothing is dropped; forecasts are never edited."""
from dataclasses import dataclass, asdict
from datetime import date, timedelta

from ..core import contracts as C
from ..registry import Registry
from .log import LearningLog
from .scoring import score_forecast

OUTCOME_STATUSES = ("observed", "missing", "ambiguous")


@dataclass(frozen=True)
class MaturityRule:
    rule_id: str = "mat/1"
    settle_days: int = 1
    grace_days: int = 7


def latest_forecasts(reg: Registry) -> list[dict]:
    es = reg.entries()
    fams = {}
    for e in es:
        if e["record_type"] == "forecast" and e.get("forecast_schema") == "forecast/2":
            if e["family_id"] not in fams or e["version"] > fams[e["family_id"]]["version"]:
                fams[e["family_id"]] = e
    return list(fams.values())


def evaluated_ids(reg: Registry) -> set:
    return {e["forecast_record_id"] for e in reg.entries() if e["record_type"] == "evaluation"}


def state(fc: dict, today: str, rule: MaturityRule, evaluated: bool = False) -> str:
    if evaluated:
        return "evaluated"
    ev = date.fromisoformat(fc["evaluation_date"])
    t = date.fromisoformat(today)
    if t < ev + timedelta(days=rule.settle_days):
        return "open"
    return "matured_past_grace" if t >= ev + timedelta(days=rule.grace_days) else "matured"


def evaluate_due(reg: Registry, today: str, outcome_fn, rule: MaturityRule = MaturityRule(), log: LearningLog | None = None) -> list[dict]:
    """outcome_fn(forecast) -> {"status": observed|missing|ambiguous, "value", "source_id", "reason"}.
    Returns a list of actions taken or skipped (for the run manifest)."""
    done, actions = evaluated_ids(reg), []
    for fc in sorted(latest_forecasts(reg), key=lambda f: f["record_id"]):
        st = state(fc, today, rule, fc["record_id"] in done)
        if st in ("open", "evaluated"):
            actions.append({"forecast": fc["record_id"], "state": st, "action": "none"})
            continue
        o = outcome_fn(fc) or {"status": "missing", "reason": "outcome provider returned nothing"}
        status = o.get("status")
        if status not in OUTCOME_STATUSES:
            raise ValueError(f"bad outcome status {status}")
        reason = o.get("reason")
        if status == "observed":
            src = o.get("source_id")
            if not C.outcome_source_ok(src):
                status, reason = "ambiguous", f"outcome source {src!r} is not a validated, storable outcome source"
            elif o.get("value") is None:
                status, reason = "missing", "observed status without a value"
        if status != "observed" and not reason:
            raise ValueError("missing/ambiguous outcome needs a reason")
        if status != "observed" and st == "matured":
            actions.append({"forecast": fc["record_id"], "state": st, "action": "pending", "outcome_status": status, "reason": reason})
            continue
        if status == "observed":
            sc = score_forecast(fc, o["value"])
            body = {"evaluated_on": today, "outcome": o["value"], "outcome_status": "observed", "outcome_sources": [o["source_id"]],
                    "scoring_method": fc["scoring_method"], "maturity_rule": asdict(rule), **sc}
            if sc["score"] is None:
                body["missing_outcome_reason"] = None
        else:
            body = {"evaluated_on": today, "outcome": None, "outcome_status": status, "missing_outcome_reason": reason,
                    "outcome_sources": [o["source_id"]] if o.get("source_id") else [], "score": None,
                    "score_null_reason": f"outcome {status}", "scoring_method": fc["scoring_method"], "maturity_rule": asdict(rule)}
        ev = reg.register_evaluation(fc["record_id"], body)
        actions.append({"forecast": fc["record_id"], "state": st, "action": "evaluated", "outcome_status": body["outcome_status"],
                        "evaluation": ev["record_id"]})
        if log is not None:
            log.append("diagnosis", diagnose_one(fc, body, ev["record_id"]))
    return actions


def diagnose_one(fc: dict, ev: dict, evaluation_record_id: str, confident: float = 0.7) -> dict:
    """Descriptive error category for one evaluated forecast. It names WHAT went wrong, not WHY."""
    d = {"forecast_record_id": fc["record_id"], "evaluation_record_id": evaluation_record_id, "scoring_method": fc["scoring_method"],
         "versions": {k: fc.get(k) for k in ("model_version", "prompt_version", "strategy_version", "code_version", "methodology_version")},
         "information_cutoff": fc.get("information_cutoff"), "note": "descriptive category; causes need human or experiment-based analysis"}
    if ev["outcome_status"] != "observed" or ev.get("score") is None:
        d["category"] = f"unscorable_{ev['outcome_status']}" if ev["outcome_status"] != "observed" else "unscorable_tie"
        return d
    m, y = fc["scoring_method"], ev["outcome"]
    if m in ("brier", "log_loss"):
        p = fc["probability"]
        wrong = (p >= 0.5) != bool(y)
        d["category"] = ("confident_wrong" if wrong and max(p, 1 - p) >= confident else "wrong" if wrong
                         else "confident_right" if max(p, 1 - p) >= confident else "right_hedged")
    elif m == "directional_accuracy":
        d["category"] = "direction_wrong" if ev["score"] > 0 else "direction_right"
    elif m == "interval_coverage":
        lo, hi = fc["price_interval"]
        d["category"] = "covered" if lo <= y <= hi else ("below_interval" if y < lo else "above_interval")
        d["interval_width"] = hi - lo
    else:
        d["category"] = "scored"
    if ev.get("skill_vs_baseline") is not None:
        d["vs_baseline"] = "better" if ev["skill_vs_baseline"] > 0 else "worse" if ev["skill_vs_baseline"] < 0 else "equal"
    return d
