"""Deterministic, pre-registered daily forecasts from validated official sources ONLY.

Purpose: exercise the learning loop end to end on outcomes that can be measured reliably (official Treasury and
ECB publications). These are NOT market views and there is NO evidence of skill. Rules (versioned):

  DF-RATES/1  P(10-year Treasury par yield on the evaluation date > latest observed value).
              Heuristic: Laplace-smoothed frequency of positive changes over the same horizon (trading-row count)
              in the pinned year-to-date snapshot; overlapping windows, so the effective sample is far smaller than
              the count. Baseline: random walk, p = 0.5. Scored by Brier. Ties (equal value) resolve as "not above".
  DF-FX/1     80% central interval for the ECB EUR/USD reference rate on the evaluation date, from realised
              volatility of daily log changes in the pinned 90-day ECB snapshot (lognormal, zero drift).
              Baseline: the min-max range of the same 90-day window. Scored by interval score (alpha 0.2).

Evaluation date = as_of + HORIZON_DAYS; outcome = last official observation dated on or before that date, taken
only once a later-or-equal observation has been published (so the value is final)."""
import math
from datetime import date, timedelta
from statistics import stdev

from ..core import contracts as C

HORIZON_DAYS = 30
Z80 = 1.2815515655446004
H_ROWS = 21          # approx. business days in HORIZON_DAYS


def _series(obs, sid, cutoff):
    from datetime import datetime
    c = datetime.fromisoformat(cutoff)
    s = [o for o in obs if o.series_id == sid and o.value is not None and datetime.fromisoformat(o.publication_time) <= c]
    return sorted(s, key=lambda o: o.observation_time)


def rates_proposal(rates_obs, as_of, cutoff):
    s = _series(rates_obs, "UST:PAR:10Yr", cutoff)
    if len(s) < H_ROWS + 10:
        return None, "fewer than enough ten-year observations in the pinned snapshot"
    last = s[-1]
    ch = [s[i + H_ROWS].value - s[i].value for i in range(len(s) - H_ROWS)]
    k, n = sum(1 for x in ch if x > 0), len(ch)
    p = (k + 1) / (n + 2)
    ev = (date.fromisoformat(as_of) + timedelta(days=HORIZON_DAYS)).isoformat()
    thr = last.value
    return {
        "key": "rates_10y_above", "rule": "DF-RATES/1",  # gitleaks:allow (proposal identifier, not a secret)
        "question": f"Will the US Treasury ten-year par yield on the last published date on or before {ev} be above its {last.observation_time[:10]} value?",
        "outcome_definition": "1 if UST:PAR:10Yr (last observation dated <= evaluation_date, from the official Treasury CSV) > threshold, else 0",
        "horizon": f"{HORIZON_DAYS} calendar days", "evaluation_date": ev,
        "baseline": "random walk: p = 0.5", "benchmark": "random-walk baseline (no market benchmark applies)",
        "scoring_method": "brier", "outcome_source_id": "us_treasury", "probability": p,
        "baseline_forecast": {"probability": 0.5},
        "outcome_spec": {"type": "binary_above", "series": "UST:PAR:10Yr", "threshold": thr, "source_id": "us_treasury"},
        "reference": {"series": "UST:PAR:10Yr", "date": last.observation_time[:10], "value_percent": thr,
                      "snapshot_id": last.snapshot_id},
        "method_detail": {"positive_changes": k, "windows": n, "horizon_rows": H_ROWS, "smoothing": "Laplace (k+1)/(n+2)",
                          "caveat": "overlapping windows; heuristic with no evidence of skill; exercises the learning loop"},
    }, None


def fx_proposal(fx_obs, as_of, cutoff):
    s = _series(fx_obs, "FX:EURUSD", cutoff)
    if len(s) < 30:
        return None, "fewer than enough EUR/USD observations in the pinned snapshot"
    r = [math.log(s[i + 1].value / s[i].value) for i in range(len(s) - 1)]
    sd = stdev(r)
    last = s[-1]
    w = Z80 * sd * math.sqrt(H_ROWS)
    lo, hi = last.value * math.exp(-w), last.value * math.exp(w)
    ev = (date.fromisoformat(as_of) + timedelta(days=HORIZON_DAYS)).isoformat()
    vals = [o.value for o in s]
    return {
        "key": "fx_eurusd_interval80", "rule": "DF-FX/1",  # gitleaks:allow (proposal identifier, not a secret)
        "question": f"What central interval (eighty percent nominal coverage) contains the ECB EUR/USD reference rate on the last published date on or before {ev}?",
        "outcome_definition": "FX:EURUSD ECB reference rate (USD per EUR), last observation dated <= evaluation_date",
        "horizon": f"{HORIZON_DAYS} calendar days", "evaluation_date": ev,
        "baseline": "min-max range of the pinned 90-day ECB window", "benchmark": "naive historical-range band",
        "scoring_method": "interval_coverage", "outcome_source_id": "ecb_eurofxref", "price_interval": [lo, hi],
        "interval_alpha": 0.2, "baseline_forecast": {"price_interval": [min(vals), max(vals)], "interval_alpha": 0.2},
        "outcome_spec": {"type": "level", "series": "FX:EURUSD", "source_id": "ecb_eurofxref"},
        "reference": {"series": "FX:EURUSD", "date": last.observation_time[:10], "value": last.value, "snapshot_id": last.snapshot_id},
        "method_detail": {"daily_log_change_stdev": sd, "observations": len(s), "horizon_rows": H_ROWS, "z": Z80,
                          "caveat": "zero-drift lognormal from short realised volatility; no evidence of skill"},
    }, None


def proposals(aux, as_of, cutoff):
    out, skipped = [], []
    for fn, obs in ((rates_proposal, aux["rates_obs"]), (fx_proposal, aux["fx_obs"])):
        p, why = fn(obs, as_of, cutoff)
        (out.append(p) if p else skipped.append(why))
    return out, skipped


def registry_body(p, inputs, cutoff, git, used_snapshots):
    asset = {"series": p["reference"]["series"], "source_id": p["outcome_source_id"]}
    body = {
        "forecast_schema": "forecast/2", "asset": asset, "asset_class": "rates" if p["key"].startswith("rates") else "fx",
        "instrument_id": p["reference"]["series"], "information_cutoff": cutoff,
        "reference_price": {k: v for k, v in p["reference"].items()},
        "horizon": p["horizon"], "evaluation_date": p["evaluation_date"], "question": p["question"],
        "outcome_definition": p["outcome_definition"], "baseline": p["baseline"], "benchmark": p["benchmark"],
        "scoring_method": p["scoring_method"], "baseline_forecast": p["baseline_forecast"], "outcome_spec": p["outcome_spec"],
        "expected_outcome": None, "expected_outcome_null_reason": "not a point forecast",
        "probability": p.get("probability"), "price_interval": p.get("price_interval"),
        "assumptions": [p["method_detail"]], "sources": [p["outcome_source_id"]],
        "methodology_version": p["rule"], "code_git_commit": git.get("code_git_commit"),
        "code_version": git.get("code_git_commit") or code_tree_sha256(),
        "code_dirty": git.get("code_dirty"), "data_snapshot_hashes": used_snapshots, "supersedes": None,
        "model_version": None, "model_version_null_reason": "deterministic rule; no model or LLM involved",
        "prompt_version": None, "prompt_version_null_reason": "deterministic rule; no prompt",
        "strategy_version": None, "strategy_version_null_reason": "not a trading strategy",
        "skill_claim": "none: exercises the learning loop on reliably measurable official outcomes",
    }
    if p.get("interval_alpha") is not None:
        body["interval_alpha"] = p["interval_alpha"]
    if body["probability"] is None:
        body["probability_null_reason"] = "interval forecast"
    if body["price_interval"] is None:
        body["price_interval_null_reason"] = "probability forecast"
    assert C.outcome_source_ok(p["outcome_source_id"])
    return body


def code_tree_sha256() -> str:
    """Fallback code version when not running inside a git checkout (e.g. a sanitised export)."""
    import hashlib
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    h = hashlib.sha256()
    for f in sorted(root.rglob("*.py")):
        h.update(f.relative_to(root).as_posix().encode() + b"\0" + f.read_bytes())
    return "agent-tree-sha256:" + h.hexdigest()


def family_id(p, as_of):
    return {"rates_10y_above": "FC:UST10Y:above_latest", "fx_eurusd_interval80": "FC:EURUSD:interval80"}[p["key"]] + f":{as_of}"
