"""F2 one-shot holdout evaluation (t14u, authorised once by Tiago). Model math is IDENTICAL to
agent.studies.fundamental_quarterly.evaluate (OLS on [1, g, g1, lvl]; yearly refit on rows whose outcome was filed
before Jan 1 of the origin year; >= 2000 training rows; 10/90% training-residual quantiles per model). The only
difference is the test selection, passed in explicitly. `dev_equivalence()` reproduces the committed dev results."""
import random
from collections import defaultdict
from statistics import fmean

from .fundamental_forecast import _q, ols

MODELS = ("SRW", "RW", "SRWD", "OLS")
HOLDOUT = {"origin_from": "2024-10-01", "origin_to": "2026-09-30", "outcome_filed_to": "2026-09-30"}


def in_holdout(r):
    return (HOLDOUT["origin_from"] <= r["origin"] <= HOLDOUT["origin_to"] and r["outcome_filed"] <= HOLDOUT["outcome_filed_to"]
            and r["g1"] is not None)


def quarter(d):
    return f"{d[:4]}Q{(int(d[5:7]) - 1) // 3 + 1}"


def forecasts(rows, select, years):
    """-> list of dicts {cik, origin, Y, y, f{model}, lo{model}, hi{model}} for selected rows by origin year."""
    out = []
    for Y in years:
        cut = f"{Y}-01-01"
        train = [r for r in rows if r["outcome_filed"] < cut and r["g1"] is not None]
        test = [r for r in rows if r["origin"][:4] == str(Y) and select(r)]
        if len(train) < 2000 or not test:
            continue
        X = [[1.0, r["g"], r["g1"], r["lvl"]] for r in train]
        b = ols(X, [r["y"] for r in train])
        rs = {"SRW": [r["y"] for r in train], "RW": [r["y"] - r["lvl"] for r in train], "SRWD": [r["y"] - r["g"] for r in train],
              "OLS": [r["y"] - sum(c * v for c, v in zip(b, x)) for r, x in zip(train, X)]}
        q = {k: (_q(v, .1), _q(v, .9)) for k, v in rs.items()}
        for r in test:
            fc = {"SRW": 0.0, "RW": r["lvl"], "SRWD": r["g"], "OLS": b[0] + b[1] * r["g"] + b[2] * r["g1"] + b[3] * r["lvl"]}
            out.append({"cik": r["cik"], "end": r["end"], "origin": r["origin"], "of": r["outcome_filed"], "Y": Y, "y": r["y"], "f": fc,
                        "lo": {m: fc[m] + q[m][0] for m in MODELS}, "hi": {m: fc[m] + q[m][1] for m in MODELS}, "n_train": len(train), "beta": b})
    return out


def ratio(F, a, b, idx=None):
    xs = F if idx is None else [F[i] for i in idx]
    den = sum(abs(f["y"] - f["f"][b]) for f in xs)
    return sum(abs(f["y"] - f["f"][a]) for f in xs) / den if den else None


def firm_bootstrap(F, a, b, n=2000, seed=20261021):
    by = defaultdict(list)
    for i, f in enumerate(F):
        by[f["cik"]].append(i)
    firms = list(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        idx = [i for c in (rng.choice(firms) for _ in firms) for i in by[c]]
        vals.append(ratio(F, a, b, idx))
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n) - 1]


def summary(F, a, b="SRW"):
    byq = defaultdict(list)
    for i, f in enumerate(F):
        byq[quarter(f["origin"])].append(i)
    qs = {q: {"n": len(ix), "ratio": ratio(F, a, b, ix)} for q, ix in sorted(byq.items())}
    eligible = {q: v for q, v in qs.items() if v["n"] >= 500}
    lo, hi = firm_bootstrap(F, a, b)
    byy = defaultdict(list)
    for i, f in enumerate(F):
        byy[f["origin"][:4]].append(i)
    return {"model": a, "baseline": b, "n": len(F), "firms": len({f["cik"] for f in F}), "ratio": ratio(F, a, b), "ci95_firm_bootstrap": [lo, hi],
            "by_quarter": qs, "quarters_eligible": len(eligible), "quarters_better": sum(v["ratio"] < 1 for v in eligible.values()),
            "by_year": {y: ratio(F, a, b, ix) for y, ix in sorted(byy.items())},
            "coverage80": fmean(f["lo"][a] <= f["y"] <= f["hi"][a] for f in F),
            "direction_acc": fmean((f["y"] > 0) == (f["f"][a] > 0) for f in F if f["y"] != 0 and f["f"][a] != 0) if a != "SRW" else None,
            "mae": fmean(abs(f["y"] - f["f"][a]) for f in F)}


def passes(s):
    import math
    need = math.ceil(0.75 * s["quarters_eligible"])
    return s["ratio"] < 1 and s["ci95_firm_bootstrap"][1] < 1 and s["quarters_eligible"] >= 4 and s["quarters_better"] >= need, need


def dev_equivalence(rows):
    """Recompute the dev MASE with this module's code (dev selection) for comparison with reports/study_F2_SUR_2026-10-21.json."""
    F = forecasts(rows, lambda r: r["origin"] < "2024-01-01" and r["g1"] is not None, range(2012, 2024))
    return {m: ratio(F, m, "SRW") for m in MODELS}, len(F)
