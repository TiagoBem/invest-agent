"""JKP factor timing / factor selection (plan FT-2026-10-21). Stdlib only.

Each month t (decision at the start of t+1, using factor returns through t; JKP returns are known at month end) every
model scores the available factors of one location and holds the top fraction q equally weighted. Factors are JKP
long-short portfolios signed so the published premium is positive (CC BY-NC 4.0, Jensen-Kelly-Pedersen 2023).

Features per factor f at month t (own past returns only): r1, r12 (mean of last 12), r60_13 (mean of t-59..t-12),
vol12 (sd last 12), sr60 (mean/sd last 60); cross-sectionally z-scored each month; plus location state: market mean
return and sd over the last 12 months (raw). Target: next-month factor return minus its cross-sectional mean.
Models: MOM (score = r12), RIDGE (pooled, lambda 10 on z-features + r12 x state interactions, expanding window),
GBM (squared-loss gradient boosting, depth-2 trees on 16 quantile bins, 50 trees, lr 0.05, min leaf 200, last 360
months). ML models refit every January on rows whose target month is before the refit month.
Costs: 30 bp per unit of one-way turnover (0.5 * sum|dw|) when the selected set changes (both legs of the long-short
factor portfolios), stress 2x; running costs are identical for strategy and the equal-weight (EW) benchmark and cancel
in the active return, so they are not modelled. Holdout: months >= 2024-01 are dropped before anything is computed."""
import csv
import io
import math
import random
import zipfile
from bisect import bisect_right
from collections import defaultdict
from statistics import fmean, pstdev

CACHE = "/workspace/data-cache/jkp/2026-10-20"
HOLDOUT_FROM = "2024-01"
SWITCH_BP = 30.0
FEATS = ("r1", "r12", "r60_13", "vol12", "sr60")


def load(location, kind):
    """kind 'countries' or 'regions' -> ({factor: {YYYY-MM: ret}}, {YYYY-MM: mkt})."""
    fac, mkt = defaultdict(dict), {}
    for fname, dst in ((f"all_{kind}__all_factors", "f"), (f"all_{kind}__mkt", "m")):
        with zipfile.ZipFile(f"{CACHE}/{fname}__monthly__vw_cap.zip") as z:
            with z.open(z.namelist()[0]) as fh:
                for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")):
                    if r["location"] != location or r["ret"] in ("", "NA", "na"):
                        continue
                    m = r["date"][:7]
                    if m >= HOLDOUT_FROM:
                        continue
                    if dst == "f":
                        fac[r["name"]][m] = float(r["ret"])
                    else:
                        mkt[m] = float(r["ret"])
    return dict(fac), mkt


def months_between(a, b):
    out, y, mo = [], int(a[:4]), int(a[5:])
    while f"{y:04d}-{mo:02d}" <= b:
        out.append(f"{y:04d}-{mo:02d}")
        mo += 1
        if mo == 13:
            y, mo = y + 1, 1
    return out


def _z(vals):
    m, s = fmean(vals), pstdev(vals)
    return [(v - m) / s if s > 0 else 0.0 for v in vals]


def panel(fac, mkt, first, last):
    """-> list of month dicts {m, factors, X (z-features + state), r_next (dict), r_now}. Factor eligible at t if it has
    the last 60 months of returns and a return in t+1 (needed only for scoring, never for features)."""
    months = months_between(first, last)
    out = []
    for i, m in enumerate(months[:-1]):
        nxt = months[i + 1]
        hist = months_between(_shift(m, -59), m)
        mk = [mkt.get(x) for x in months_between(_shift(m, -11), m)]
        if any(v is None for v in mk):
            continue
        state = (fmean(mk), pstdev(mk))
        names, raw = [], []
        for f, s in fac.items():
            h = [s.get(x) for x in hist]
            if any(v is None for v in h) or s.get(nxt) is None:
                continue
            r12 = h[-12:]
            sd60 = pstdev(h)
            raw.append((h[-1], fmean(r12), fmean(h[:48]), pstdev(r12), fmean(h) / sd60 if sd60 > 0 else 0.0))
            names.append(f)
        if len(names) < 20:
            continue
        cols = [_z([r[k] for r in raw]) for k in range(len(FEATS))]
        X = [[cols[k][j] for k in range(len(FEATS))] + [state[0], state[1]] for j in range(len(names))]
        out.append({"m": m, "next": nxt, "names": names, "X": X, "raw_r12": [r[1] for r in raw],
                    "r_next": [fac[f][nxt] for f in names]})
    return out


def _shift(m, k):
    y, mo = int(m[:4]), int(m[5:]) - 1 + k
    return f"{y + mo // 12:04d}-{mo % 12 + 1:02d}"


# ---------- models ----------
def ridge_design(x):
    r12, mu, sd = x[1], x[5], x[6]
    return [1.0] + x[:5] + [r12 * mu * 100, r12 * sd * 100]


def ridge_fit(rows, lam=10.0):
    X = [ridge_design(x) for x, _ in rows]
    y = [t for _, t in rows]
    p = len(X[0])
    A = [[sum(r[i] * r[j] for r in X) + (lam if i == j and i > 0 else 0.0) for j in range(p)] for i in range(p)]
    b = [sum(r[i] * t for r, t in zip(X, y)) for i in range(p)]
    return _solve(A, b)


def _solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        for r in range(n):
            if r != c and M[c][c]:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * bb for a, bb in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def ridge_predict(b, x):
    return sum(c * v for c, v in zip(b, ridge_design(x)))


def gbm_fit(rows, n_trees=50, lr=0.05, bins=16, min_leaf=200, seed=7):
    X = [x for x, _ in rows]
    y = [t for _, t in rows]
    n, F = len(X), len(X[0])
    edges = []
    for k in range(F):
        v = sorted(x[k] for x in X)
        edges.append(sorted({v[int(n * q / bins)] for q in range(1, bins)}))
    B = [[bisect_right(edges[k], x[k]) for k in range(F)] for x in X]
    base = fmean(y)
    pred = [base] * n
    trees = []

    def best_split(idx, res):
        tot, cnt = sum(res[i] for i in idx), len(idx)
        best = None
        for k in range(F):
            hs, hc = [0.0] * (bins + 1), [0] * (bins + 1)
            for i in idx:
                hs[B[i][k]] += res[i]; hc[B[i][k]] += 1
            ls = lc = 0
            for bi in range(bins):
                ls += hs[bi]; lc += hc[bi]
                rc = cnt - lc
                if lc < min_leaf or rc < min_leaf:
                    continue
                gain = ls * ls / lc + (tot - ls) ** 2 / rc - tot * tot / cnt
                if best is None or gain > best[0]:
                    best = (gain, k, bi)
        return best

    for _ in range(n_trees):
        res = [y[i] - pred[i] for i in range(n)]
        allidx = list(range(n))
        s0 = best_split(allidx, res)
        if not s0:
            break
        _, k0, b0 = s0
        L = [i for i in allidx if B[i][k0] <= b0]
        R = [i for i in allidx if B[i][k0] > b0]
        node = {"k": k0, "t": edges[k0][b0] if b0 < len(edges[k0]) else math.inf, "ch": []}
        for part in (L, R):
            s = best_split(part, res)
            if s:
                _, k1, b1 = s
                PL = [i for i in part if B[i][k1] <= b1]
                PR = [i for i in part if B[i][k1] > b1]
                leaf = {"k": k1, "t": edges[k1][b1] if b1 < len(edges[k1]) else math.inf,
                        "v": [lr * fmean(res[i] for i in PL), lr * fmean(res[i] for i in PR)]}
            else:
                leaf = {"k": None, "v": [lr * fmean(res[i] for i in part)]}
            node["ch"].append(leaf)
        trees.append(node)
        for i in range(n):
            pred[i] += _tree_val(node, X[i])
    return {"base": base, "trees": trees}


def _tree_val(node, x):
    ch = node["ch"][0] if x[node["k"]] <= node["t"] else node["ch"][1]
    if ch["k"] is None:
        return ch["v"][0]
    return ch["v"][0] if x[ch["k"]] <= ch["t"] else ch["v"][1]


def gbm_predict(m, x):
    return m["base"] + sum(_tree_val(t, x) for t in m["trees"])


# ---------- walk-forward ----------
def training_rows(P, before_month, window=None):
    rows = []
    for d in P:
        if d["next"] >= before_month:
            continue
        if window and d["m"] < _shift(before_month, -window):
            continue
        mu = fmean(d["r_next"])
        rows.extend((x, r - mu) for x, r in zip(d["X"], d["r_next"]))
    return rows


def fit_year(args):
    """(P, year, model) -> fitted model for decisions in that calendar year (refit each January)."""
    P, year, model = args
    cut = f"{year}-01"
    if model == "RIDGE":
        return ridge_fit(training_rows(P, cut))
    return gbm_fit(training_rows(P, cut, window=360))


def scores(P, oos_first, oos_last, models_by_year):
    """-> {model: {month: [score per factor]}} for decision months whose next month is in [oos_first, oos_last]."""
    out = defaultdict(dict)
    for d in P:
        if not (oos_first <= d["next"] <= oos_last):
            continue
        y = int(d["next"][:4])
        out["MOM"][d["m"]] = d["raw_r12"]
        for mdl in ("RIDGE", "GBM"):
            fit = models_by_year.get((mdl, y))
            if fit is not None:
                pr = ridge_predict if mdl == "RIDGE" else gbm_predict
                out[mdl][d["m"]] = [pr(fit, x) for x in d["X"]]
    return out


def backtest(P, sc, q, switch_bp=SWITCH_BP):
    """Top-q equal-weight holding per month. -> list of dicts {next, gross, ew, turnover, net, active}."""
    byM = {d["m"]: d for d in P}
    prev, out = {}, []
    for m in sorted(sc):
        d = byM[m]
        k = max(1, round(q * len(d["names"])))
        top = sorted(range(len(d["names"])), key=lambda j: -sc[m][j])[:k]
        w = {d["names"][j]: 1.0 / k for j in top}
        g = fmean(d["r_next"][j] for j in top)
        ew = fmean(d["r_next"])
        to = 0.5 * sum(abs(w.get(f, 0) - prev.get(f, 0)) for f in set(w) | set(prev))
        net = g - switch_bp / 1e4 * to
        out.append({"next": d["next"], "gross": g, "ew": ew, "turnover": to, "net": net, "active": net - ew})
        prev = w
    return out


def nw_t(x, lags=6):
    n = len(x)
    m = fmean(x)
    e = [v - m for v in x]
    s = sum(v * v for v in e) / n
    for L in range(1, lags + 1):
        s += 2 * (1 - L / (lags + 1)) * sum(e[i] * e[i - L] for i in range(L, n)) / n
    return m / math.sqrt(s / n) if s > 0 else 0.0
