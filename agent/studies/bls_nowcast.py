"""Study N1: one-step-ahead forecasts of US CPI-U NSA m/m inflation and payroll changes vs naive baselines.
Origin = month k+2 (when month k is assumed available); target = month k+1 (a nowcast of the not-yet-released month).
CPI-U NSA is never revised (PIT-clean). Payrolls are latest vintage only -> accuracy vs FINAL values, revision bias flagged.
Evaluation: targets 2000-01..2023-12; 2024+ is the vault (not evaluated)."""
import math
from statistics import fmean

from ..hypotheses.macro_bls import load


def _ols(X, y):
    k = len(X[0])
    A = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]
    b = [sum(r[i] * t for r, t in zip(X, y)) for i in range(k)]
    for i in range(k):
        A[i][i] += 1e-9
    for i in range(k):                                    # Gauss-Jordan
        piv = max(range(i, k), key=lambda r: abs(A[r][i]))
        A[i], A[piv], b[i], b[piv] = A[piv], A[i], b[piv], b[i]
        for r in range(k):
            if r != i and A[i][i]:
                f = A[r][i] / A[i][i]
                A[r] = [x - f * z for x, z in zip(A[r], A[i])]
                b[r] -= f * b[i]
    return [b[i] / A[i][i] if A[i][i] else 0.0 for i in range(k)]


def series(name, kind):
    s = load()[name]
    ms = sorted(s)
    if None in s.values():                                # e.g. 2025-10 (not published): stop before the first gap
        ms = ms[:ms.index(min(m for m in ms if s[m] is None))]
    if kind == "logdiff":
        return ms[1:], [100 * math.log(s[b] / s[a]) for a, b in zip(ms, ms[1:])]
    return ms[1:], [s[b] - s[a] for a, b in zip(ms, ms[1:])]


def forecasts(ms, x, model, j):
    """Forecast x[j+1] using x[..j] only (j = last available month)."""
    if model == "RW":
        return x[j]
    if model == "SN":                                     # seasonal naive: same month last year
        return x[j + 1 - 12]
    if model == "MEAN12":
        return fmean(x[j - 11:j + 1])
    if model == "AR1":
        X = [[1.0, x[t - 1]] for t in range(1, j + 1)][-240:]
        y = [x[t] for t in range(1, j + 1)][-240:]
        b = _ols(X, y)
        return b[0] + b[1] * x[j]
    if model == "ARS":                                    # AR(1) + month-of-year dummies (seasonality of NSA CPI)
        def row(t):
            m = int(ms[t][5:7])
            return [1.0, x[t - 1]] + [1.0 if m == mm else 0.0 for mm in range(2, 13)]
        rng = range(1, j + 1)
        X = [row(t) for t in rng][-240:]
        y = [x[t] for t in rng][-240:]
        b = _ols(X, y)
        return sum(c * v for c, v in zip(b, row(j + 1)))
    raise KeyError(model)


def evaluate(name, kind, models, first="2000-01", last="2023-12"):
    ms, x = series(name, kind)
    out = {m: [] for m in ["RW"] + list(models)}
    for j in range(36, len(x) - 1):
        tgt = ms[j + 1]
        if not (first <= tgt <= last):
            continue
        for m in out:
            out[m].append((tgt, x[j + 1], forecasts(ms, x, m, j)))
    return out


def dm_test(e_m, e_rw, lag=3):
    """Diebold-Mariano on absolute-error differences, Newey-West variance; one-sided p (model better)."""
    d = [abs(a) - abs(b) for a, b in zip(e_m, e_rw)]
    n, mu = len(d), fmean(d)
    g = lambda k: sum((d[t] - mu) * (d[t - k] - mu) for t in range(k, n)) / n      # noqa: E731
    v = g(0) + 2 * sum((1 - k / (lag + 1)) * g(k) for k in range(1, lag + 1))
    t = mu / math.sqrt(v / n) if v > 0 else 0.0
    return t, 0.5 * math.erfc(-t / math.sqrt(2))          # Phi(t): small when model better (t<0)


def summarise(ev):
    rw = ev["RW"]
    e_rw = [y - f for _, y, f in rw]
    res = {}
    for m, xs in ev.items():
        e = [y - f for _, y, f in xs]
        mae = fmean(abs(v) for v in e)
        r = {"n": len(xs), "mae": mae, "rel_mae_vs_rw": mae / fmean(abs(v) for v in e_rw),
             "rmse": math.sqrt(fmean(v * v for v in e)),
             "direction_acc_vs_last": None}
        if m != "RW":
            r["dm_t"], r["p_one_sided"] = dm_test(e, e_rw)
            yrs = sorted({t[:4] for t, *_ in xs})
            r["years_better"] = sum(1 for yy in yrs if fmean(abs(a) for (t, *_), a in zip(xs, e) if t[:4] == yy)
                                    < fmean(abs(a) for (t, *_), a in zip(rw, e_rw) if t[:4] == yy))
            r["years"] = len(yrs)
        res[m] = r
    return res
