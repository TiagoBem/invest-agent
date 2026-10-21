"""Retrospective calibration of the daily routine's deterministic forecast rules DF-FX/1 and DF-RATES/1 (plan DFCAL-2026-10-21).
Calls the REAL rule functions in agent.daily.forecasts (read-only import, no daily-path change) once per weekday as_of,
with the daily cutoff convention (as_of 08:30 Lisbon) and the same input windows the routine sees:
  DF-FX/1     ECB EUR/USD observations published <= cutoff within the 90 calendar days before as_of (the hist-90d feed)
  DF-RATES/1  10-year par yields of the as_of calendar year published <= cutoff (the year-to-date CSV)
Outcome = last official observation dated <= evaluation_date (as_of + 30 days). Development window: evaluation_date <=
2024-09-30, so no observation after 2024-09-30 is read for scoring; later data are the untouched holdout."""
import math
import random
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import fmean
from zoneinfo import ZoneInfo

from agent.daily import forecasts as DF

LIS = ZoneInfo("Europe/Lisbon")
DEV_EVAL_TO = "2024-09-30"
ALPHA = 0.2


def weekdays(d0, d1):
    d = date.fromisoformat(d0)
    while d.isoformat() <= d1:
        if d.weekday() < 5:
            yield d.isoformat()
        d += timedelta(1)


def cutoff(as_of):
    return datetime.combine(date.fromisoformat(as_of), datetime.min.time().replace(hour=8, minute=30), LIS).isoformat()


def outcome(series, ev):
    """series: sorted [(date, value)]; last value dated <= ev."""
    lo, hi = 0, len(series)
    while lo < hi:
        m = (lo + hi) // 2
        if series[m][0] <= ev:
            lo = m + 1
        else:
            hi = m
    return series[lo - 1] if lo else None


def interval_score(lo, hi, y, a=ALPHA):
    return (hi - lo) + (2 / a) * max(0.0, lo - y) + (2 / a) * max(0.0, y - hi)


def fx_cases(obs, d0, d1, eval_to=DEV_EVAL_TO):
    s = sorted((o for o in obs if o.series_id == "FX:EURUSD" and o.value is not None), key=lambda o: o.observation_time)
    ser = [(o.observation_time[:10], o.value) for o in s]
    out = []
    for as_of in weekdays(d0, d1):
        ev = (date.fromisoformat(as_of) + timedelta(DF.HORIZON_DAYS)).isoformat()
        if ev > eval_to:
            break
        c = cutoff(as_of)
        start = (date.fromisoformat(as_of) - timedelta(90)).isoformat()
        win = [o for o in s if start <= o.observation_time[:10] < as_of and datetime.fromisoformat(o.publication_time) <= datetime.fromisoformat(c)]
        p, why = DF.fx_proposal(win, as_of, c)
        if not p:
            continue
        y = outcome(ser, ev)
        spot = p["reference"]["value"]
        lo, hi = p["price_interval"]
        blo, bhi = p["baseline_forecast"]["price_interval"]
        out.append({"as_of": as_of, "ev": ev, "y_date": y[0], "y": y[1], "spot": spot, "lo": lo, "hi": hi, "blo": blo, "bhi": bhi,
                    "sd": p["method_detail"]["daily_log_change_stdev"], "max_input_date": win[-1].observation_time[:10],
                    "is_m": interval_score(lo, hi, y[1]) / spot, "is_b": interval_score(blo, bhi, y[1]) / spot,
                    "cov_m": lo <= y[1] <= hi, "cov_b": blo <= y[1] <= bhi})
    return out


def rates_cases(obs, d0, d1, eval_to=DEV_EVAL_TO):
    s = sorted((o for o in obs if o.series_id == "UST:PAR:10Yr" and o.value is not None), key=lambda o: o.observation_time)
    ser = [(o.observation_time[:10], o.value) for o in s]
    by_year = defaultdict(list)
    for o in s:
        by_year[o.observation_time[:4]].append(o)
    out = []
    for as_of in weekdays(d0, d1):
        ev = (date.fromisoformat(as_of) + timedelta(DF.HORIZON_DAYS)).isoformat()
        if ev > eval_to:
            break
        c = cutoff(as_of)
        cdt = datetime.fromisoformat(c)
        win = [o for o in by_year[as_of[:4]] if o.observation_time[:10] < as_of and datetime.fromisoformat(o.publication_time) <= cdt]
        p, why = DF.rates_proposal(win, as_of, c)
        if not p:
            continue
        y = outcome(ser, ev)
        thr = p["outcome_spec"]["threshold"]
        hit = 1.0 if y[1] > thr else 0.0
        q = p["probability"]
        out.append({"as_of": as_of, "ev": ev, "y_date": y[0], "p": q, "hit": hit, "thr": thr, "max_input_date": win[-1].observation_time[:10],
                    "brier_m": (q - hit) ** 2, "brier_b": (0.5 - hit) ** 2})
    return out


def mbb(diffs, block=63, n=2000, seed=20261021):
    """Moving-block bootstrap 95% CI of the mean."""
    rng = random.Random(seed)
    N = len(diffs)
    k = math.ceil(N / block)
    vals = []
    for _ in range(n):
        xs = []
        for _ in range(k):
            i = rng.randrange(0, N - block + 1)
            xs.extend(diffs[i:i + block])
        vals.append(fmean(xs[:N]))
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n) - 1]


def by_year(cases, f):
    g = defaultdict(list)
    for c in cases:
        g[c["as_of"][:4]].append(f(c))
    return {y: fmean(v) for y, v in sorted(g.items())}


def summarise_fx(C):
    d = [c["is_m"] - c["is_b"] for c in C]
    cov = [1.0 if c["cov_m"] else 0.0 for c in C]
    yd = by_year(C, lambda c: c["is_m"] - c["is_b"])
    return {"n": len(C), "range": [C[0]["as_of"], C[-1]["as_of"]], "coverage_model": fmean(cov), "coverage_model_ci95": list(mbb(cov)),
            "coverage_baseline": fmean(1.0 if c["cov_b"] else 0.0 for c in C), "is_model": fmean(c["is_m"] for c in C),
            "is_baseline": fmean(c["is_b"] for c in C), "is_diff": fmean(d), "is_diff_ci95": list(mbb(d)),
            "years": len(yd), "years_better": sum(v < 0 for v in yd.values()), "by_year_diff": yd,
            "by_year_coverage": by_year(C, lambda c: 1.0 if c["cov_m"] else 0.0),
            "width_model": fmean((c["hi"] - c["lo"]) / c["spot"] for c in C), "width_baseline": fmean((c["bhi"] - c["blo"]) / c["spot"] for c in C)}


def summarise_rates(C):
    d = [c["brier_m"] - c["brier_b"] for c in C]
    yd = by_year(C, lambda c: c["brier_m"] - c["brier_b"])
    return {"n": len(C), "range": [C[0]["as_of"], C[-1]["as_of"]], "brier_model": fmean(c["brier_m"] for c in C), "brier_coin": 0.25,
            "diff": fmean(d), "diff_ci95": list(mbb(d)), "years": len(yd), "years_better": sum(v < 0 for v in yd.values()), "by_year_diff": yd,
            "mean_p": fmean(c["p"] for c in C), "hit_rate": fmean(c["hit"] for c in C),
            "reliability": {f"{lo:.1f}-{lo + .2:.1f}": (lambda xs: {"n": len(xs), "mean_p": fmean(x["p"] for x in xs) if xs else None,
                                                                      "hit": fmean(x["hit"] for x in xs) if xs else None})([c for c in C if lo <= c["p"] < lo + .2 or (lo >= .8 and c["p"] == 1)])
                            for lo in (0.0, 0.2, 0.4, 0.6, 0.8)}}


def pass_fx(s):
    return 0.75 <= s["coverage_model"] <= 0.85 and s["is_diff"] < 0 and s["is_diff_ci95"][1] < 0 and s["years_better"] >= math.ceil(0.75 * s["years"])


def pass_rates(s):
    return s["diff"] < 0 and s["diff_ci95"][1] < 0 and s["years_better"] >= math.ceil(0.75 * s["years"])
