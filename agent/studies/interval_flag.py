"""H-CAL1 (pre-registered 21 Oct 2026): does a prior-10-K/A flag improve F1/F2 80% prediction intervals OOS?

Baseline interval: forecast + pooled 10%/90% quantiles of PAST residuals. Treatment: the same but quantiles taken
separately for flagged (>= 1 10-K/A filed before the forecast origin) and unflagged forecasts (a group with < 200
past residuals falls back to the pooled quantiles). Residual pools:
  F1 (rev, eps): F1-M3 out-of-sample residuals whose outcome was filed before Jan 1 of the test year (strictly PIT).
  F2 (OLS): in-sample training residuals of the yearly refit (as in the F2 study).
Score: interval score for alpha = 0.2 (Gneiting & Raftery 2007): width + (2/alpha) x miss distance; lower is better.
Gate per trial: mean score improves, year-clustered one-sided p (Holm over the 3 trials) < 0.05, and the flagged
group's |coverage - 0.80| shrinks in >= 2/3 of test years. Test years: F1 2013..2023, F2 2012..2023; vault untouched."""
from collections import defaultdict
from statistics import fmean

from .fundamental_forecast import _q, ols, t_cdf

ALPHA = 0.2


def iscore(y, lo, hi):
    return (hi - lo) + (2 / ALPHA) * ((lo - y) if y < lo else 0) + (2 / ALPHA) * ((y - hi) if y > hi else 0)


def flagged(amend, cik, origin):
    return any(d < origin for d in amend.get(cik, ()))


def _q2(res):
    return _q(res, ALPHA / 2), _q(res, 1 - ALPHA / 2)


def score(cases):
    """cases: (Y, y, yhat, flag, pooled(lo,hi), group(lo,hi)) -> summary."""
    by = defaultdict(lambda: {"b": [], "t": [], "cb": [], "ct": [], "cbf": [], "ctf": []})
    for Y, y, yh, f, qp, qg in cases:
        d = by[Y]
        lb, hb, lt, ht = yh + qp[0], yh + qp[1], yh + qg[0], yh + qg[1]
        d["b"].append(iscore(y, lb, hb)); d["t"].append(iscore(y, lt, ht))
        d["cb"].append(lb <= y <= hb); d["ct"].append(lt <= y <= ht)
        if f:
            d["cbf"].append(lb <= y <= hb); d["ctf"].append(lt <= y <= ht)
    yd = [fmean(d["t"]) - fmean(d["b"]) for _, d in sorted(by.items())]
    n = len(yd); mu = fmean(yd); sd = (sum((v - mu) ** 2 for v in yd) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5) if sd else 0.0
    closer = sum(1 for d in by.values() if d["cbf"] and abs(fmean(d["ctf"]) - 0.8) < abs(fmean(d["cbf"]) - 0.8))
    allc = [c for d in by.values() for c in d["cb"]], [c for d in by.values() for c in d["ct"]]
    fc = [c for d in by.values() for c in d["cbf"]], [c for d in by.values() for c in d["ctf"]]
    return {"years": n, "score_base": fmean([v for d in by.values() for v in d["b"]]), "score_treat": fmean([v for d in by.values() for v in d["t"]]),
            "t_year": t, "p_one_sided": t_cdf(t, n - 1) if sd else (0.0 if mu < 0 else 1.0), "years_flag_cov_closer": closer,
            "cov_base": fmean(allc[0]), "cov_treat": fmean(allc[1]), "cov_flag_base": fmean(fc[0]) if fc[0] else None,
            "cov_flag_treat": fmean(fc[1]) if fc[1] else None, "n": len(allc[0]), "n_flag": len(fc[0])}


def f1_cases(m3, amend, years=range(2013, 2024)):
    hist = [(v[3], k, v[1] - v[2], flagged(amend, k[0], k[1])) for k, v in m3.items()]
    cases = []
    for Y in years:
        cut = f"{Y}-01-01"
        past = [(r, f) for of, k, r, f in hist if of < cut]
        if len(past) < 500:
            continue
        qp = _q2([r for r, _ in past])
        qf = {g: (_q2(rs) if len(rs) >= 200 else qp) for g in (True, False) for rs in [[r for r, f in past if f == g]]}
        for (cik, o), (Yt, y, yh, *_r) in m3.items():
            if Yt == Y:
                f = flagged(amend, cik, o)
                cases.append((Y, y, yh, f, qp, qf[f]))
    return cases


def f2_cases(rows, amend, years=range(2012, 2024)):
    cases = []
    for Y in years:
        cut = f"{Y}-01-01"
        tr = [r for r in rows if r["outcome_filed"] < cut and r["g1"] is not None]
        te = [r for r in rows if r["origin"][:4] == str(Y) and r["origin"] < "2024-01-01" and r["g1"] is not None]
        if len(tr) < 2000 or not te:
            continue
        X = [[1.0, r["g"], r["g1"], r["lvl"]] for r in tr]
        b = ols(X, [r["y"] for r in tr])
        res = [(r["y"] - sum(c * v for c, v in zip(b, x)), flagged(amend, r["cik"], r["origin"])) for r, x in zip(tr, X)]
        qp = _q2([e for e, _ in res])
        qf = {g: (_q2(rs) if len(rs) >= 200 else qp) for g in (True, False) for rs in [[e for e, f in res if f == g]]}
        for r in te:
            f = flagged(amend, r["cik"], r["origin"])
            yh = b[0] + b[1] * r["g"] + b[2] * r["g1"] + b[3] * r["lvl"]
            cases.append((Y, r["y"], yh, f, qp, qf[f]))
    return cases
