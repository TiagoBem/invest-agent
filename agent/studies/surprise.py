"""Study SUR (21 Oct 2026): fundamental 'surprise' proxies from SEC data vs the F1 forecasts (no prices).

surprise_t = outcome - M3 out-of-sample forecast (F1 model M3, refit each test year on outcomes filed before Jan 1).
SUR1 (rev, eps): surprises persist — Spearman(surprise_t, surprise_{t+1}) within firm, per test year; gate: mean > 0
     with year-clustered t > 2 (one-sided p < 0.05 after Holm over the 4 SUR trials).
SUR2 (rev, eps): adding last year's surprise to M3 (model M4) lowers OOS MAE vs M3; gate: Holm year-clustered p < 0.05.
Surprise t+1 is only known after F_{t+2}; M4 uses surprise_{t-1}... i.e. the surprise of the forecast made at F_{t-1},
whose outcome was filed at F_t (known at the origin) — asserted."""
from collections import defaultdict
from statistics import fmean

from .fundamental_forecast import FEATS, TEST_YEARS, VAULT_FROM, _x, ols, t_cdf
from ..cot.research import spearman


def oos_m3(rows, target):
    """-> {(cik, origin): (year, y, yhat_m3, outcome_filed)} for test years, M3 fit on outcomes filed before Jan 1."""
    yk = "y_rev" if target == "rev" else "y_eps"
    out = {}
    for Y in [2009, 2010, 2011] + TEST_YEARS:
        cut = f"{Y}-01-01"
        train = [r for r in rows if r["outcome_filed"] < cut and r.get(yk) is not None]
        test = [r for r in rows if r["origin"][:4] == str(Y) and r["origin"] < VAULT_FROM and r.get(yk) is not None]
        XY = [(_x(r, target, FEATS["M3"]), r[yk]) for r in train]
        XY = [(x, y) for x, y in XY if x is not None]
        if len(XY) < 300:
            continue
        b = ols([x for x, _ in XY], [y for _, y in XY])
        for r in test:
            x = _x(r, target, FEATS["M3"])
            if x is not None:
                out[(r["cik"], r["origin"])] = (Y, r[yk], sum(a * c for a, c in zip(b, x)), r["outcome_filed"], r)
    return out


def chains(m3):
    by = defaultdict(list)
    for (cik, o), v in m3.items():
        by[cik].append((o, v))
    for v in by.values():
        v.sort()
    return by


def sur1(m3):
    by = chains(m3)
    per = defaultdict(lambda: ([], []))
    for cik, xs in by.items():
        for (o0, a), (o1, b) in zip(xs, xs[1:]):
            if b[4]["origin"] >= a[3] and 300 <= (int(o1[:4]) - int(o0[:4])) * 365 + 1 <= 800:   # consecutive years
                per[b[0]][0].append(a[1] - a[2]); per[b[0]][1].append(b[1] - b[2])
    ics = {Y: spearman(u, v) for Y, (u, v) in sorted(per.items()) if len(u) > 50 and Y >= 2013}
    vals = [v for v in ics.values() if v is not None]
    n = len(vals); mu = fmean(vals); sd = (sum((v - mu) ** 2 for v in vals) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5)
    return {"by_year": ics, "mean_ic": mu, "t_year": t, "p_one_sided": 1 - t_cdf(t, n - 1), "years": n}


def sur2(rows, m3, target):
    """M4 = M3 + last surprise (surprise of the forecast whose outcome was filed by the origin). Same yearly refit."""
    yk = "y_rev" if target == "rev" else "y_eps"
    last = {}
    by = chains(m3)
    for cik, xs in by.items():
        for (o0, a), (o1, b) in zip(xs, xs[1:]):
            if a[3] <= o1:                      # outcome of the previous forecast filed at/before this origin (PIT)
                last[(cik, o1)] = a[1] - a[2]
    errs = defaultdict(lambda: [0.0, 0.0, 0])
    for Y in TEST_YEARS:
        cut = f"{Y}-01-01"
        tr = [(k, v) for k, v in m3.items() if v[3] < cut and k in last]
        te = [(k, v) for k, v in m3.items() if v[0] == Y and k in last]
        if len(tr) < 300 or not te:
            continue
        b = ols([[1.0, v[2], last[k]] for k, v in tr], [v[1] for k, v in tr])
        for k, v in te:
            f4 = b[0] + b[1] * v[2] + b[2] * last[k]
            errs[Y][0] += abs(v[1] - f4); errs[Y][1] += abs(v[1] - v[2]); errs[Y][2] += 1
    yd = [(a - c) / n for _, (a, c, n) in sorted(errs.items())]
    n = len(yd); mu = fmean(yd); sd = (sum((d - mu) ** 2 for d in yd) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5)
    tot4, tot3 = sum(a for a, _, _ in errs.values()), sum(c for _, c, _ in errs.values())
    return {"rel_mae_m4_vs_m3": tot4 / tot3, "years": n, "years_better": sum(1 for a, c, _ in errs.values() if a < c),
            "t_year": t, "p_one_sided": t_cdf(t, n - 1), "n": sum(z for _, _, z in errs.values())}
