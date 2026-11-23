"""Plan ML4T-2026-11-22 engine (D-173): 12 factor signals, point in time, on the free IEX/SEC monthly panel, plus the
evaluation pieces the plan pre-registers (long-vs-EW leg, permutation placebo, walk-forward grid selection, and the
out-of-sample Brier score of a walk-forward logistic forecast). Frozen design: `agent.hypotheses.catalogue_ml4t`.

Point in time: a signal at month-end t uses only bars at month-ends <= t, returns ending <= t and SEC facts whose
filing date + 1 day <= t. The Panel never loads prices after its `last_month` (asserted in `px_monthly.Panel`).
Definitions are re-implemented from the published formulas cited in the catalogue; no third-party code is copied."""
from __future__ import annotations

import gzip, json, math, random
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean, pstdev

from .factor_timing import nw_t
from .px_monthly import _turnover

GP_FACTS = "/workspace/data-cache/sec/derived/annual_gp_v1.jsonl.gz"
COGS = ("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold")


def _d(s):
    return date.fromisoformat(s[:10])


def _bar(P, key, d):
    s = P.keysym.get(d, {}).get(key)
    return P.prices[d].get(s) if s else None


def _dv(b):
    if not b:
        return None
    v = (b.get("volume") or 0) * (b.get("vwap") or b.get("close") or 0)
    return v if v > 0 else None


# ---------------- price-volume signals ----------------
def vol12(P):
    out = {}
    for i, d in enumerate(P.days):
        if i < 11:
            continue
        m = {}
        for k in P.elig[d]:
            rs = [P.rets.get(k, {}).get(P.days[j]) for j in range(i - 11, i + 1)]
            got = [x for x in rs if x is not None]
            if len(got) >= 10:
                m[k] = pstdev(got)
        out[d] = m
    return out


def amihud3(P):
    out = {}
    for i, d in enumerate(P.days):
        m = {}
        for k in P.elig[d]:
            xs = []
            for j in range(max(1, i - 2), i + 1):
                r = P.rets.get(k, {}).get(P.days[j])
                dv = _dv(_bar(P, k, P.days[j]))
                if r is not None and dv:
                    xs.append(abs(r) / dv)
            if len(xs) >= 2:
                m[k] = fmean(xs)
        out[d] = m
    return out


def vshock6(P):
    out = {}
    for i, d in enumerate(P.days):
        if i < 6:
            continue
        m = {}
        for k in P.elig[d]:
            now = _dv(_bar(P, k, d))
            prev = [_dv(_bar(P, k, P.days[j])) for j in range(i - 6, i)]
            prev = [x for x in prev if x]
            if now and len(prev) >= 4:
                m[k] = math.log(now / fmean(prev))
        out[d] = m
    return out


def high52(P):
    """Split-adjusted price index from returns over the last 12 month-ends (missing month = 0 return, >= 10 present)."""
    out = {}
    for i, d in enumerate(P.days):
        if i < 11:
            continue
        m = {}
        for k in P.elig[d]:
            rs = [P.rets.get(k, {}).get(P.days[j]) for j in range(i - 10, i + 1)]
            if sum(x is not None for x in rs) < 10:
                continue
            lv, peak = 0.0, 0.0
            for x in rs:
                lv += math.log1p(x) if x is not None else 0.0
                peak = max(peak, lv)
            m[k] = math.exp(lv - peak)
        out[d] = m
    return out


def _bar_signal(P, fn):
    out = {}
    for d in P.days:
        m = {}
        for k in P.elig[d]:
            b = _bar(P, k, d)
            if b:
                v = fn(b)
                if v is not None and math.isfinite(v):
                    m[k] = v
        out[d] = m
    return out


def alpha101(P):
    return _bar_signal(P, lambda b: (b["close"] - b["open"]) / ((b["high"] - b["low"]) + 0.001))


def alpha33(P):
    return _bar_signal(P, lambda b: -1.0 * (1.0 - b["open"] / b["close"]) if b["close"] else None)


def alpha41(P):
    return _bar_signal(P, lambda b: ((b["high"] * b["low"]) ** 0.5 - b["vwap"]) / b["close"]
                       if b["close"] and b.get("vwap") and b["high"] > 0 and b["low"] > 0 else None)


def alpha12(P):
    out = {}
    for i, d in enumerate(P.days):
        if i < 1:
            continue
        m = {}
        for k in P.elig[d]:
            r = P.rets.get(k, {}).get(d)
            v1, v0 = _dv(_bar(P, k, d)), _dv(_bar(P, k, P.days[i - 1]))
            if r is not None and v1 and v0:
                m[k] = (1 if v1 > v0 else -1 if v1 < v0 else 0) * (-1.0 * r)
        out[d] = m
    return out


# ---------------- SEC fundamentals (filing-date PIT) ----------------
class _F:
    def __init__(self, facts):
        self.f = facts

    def asof(self, c, end, D):
        best = None
        for st, e, v, filed, *_ in self.f.get(c, ()):
            if e == end and filed <= D and (best is None or filed >= best[0]):
                best = (filed, v)
        return None if best is None else best[1]

    def first(self, c, end):
        best = None
        for st, e, v, filed, *_ in self.f.get(c, ()):
            if e == end and (best is None or filed < best[0]):
                best = (filed, v)
        return best

    def ends(self, c):
        return sorted({x[1] for x in self.f.get(c, ())})


def _prev_end(ends, e):
    c = [x for x in ends if 350 <= (_d(e) - _d(x)).days <= 380]
    return c[-1] if c else None


def fundamental_rows(annual_path=None, gp_path=GP_FACTS):
    """-> {cik: [(available_date, {ni, cfo, assets, assets_prev, gp})]} one row per original 10-K (first NetIncomeLoss
    report 15-400 days after fiscal year end F), values as known at F, available F + 1 day. No outcome condition."""
    from .sec_bulk import OUT, REVENUE
    gp = {}
    with gzip.open(gp_path, "rt") as f:
        for line in f:
            r = json.loads(line)
            gp[str(int(r["cik"]))] = r["facts"]
    out = defaultdict(list)
    with gzip.open(annual_path or OUT, "rt") as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("cik") is None:
                continue
            cik = str(int(rec["cik"]))
            fm, g = _F(rec["facts"]), _F(gp.get(cik, {}))
            a_ends = fm.ends("Assets")
            for e in fm.ends("NetIncomeLoss"):
                fr = fm.first("NetIncomeLoss", e)
                if not fr or not 15 <= (_d(fr[0]) - _d(e)).days <= 400:
                    continue
                F = fr[0]
                row = {"end": e, "filed": F, "ni": fm.asof("NetIncomeLoss", e, F),
                       "cfo": fm.asof("NetCashProvidedByUsedInOperatingActivities", e, F), "assets": fm.asof("Assets", e, F)}
                pe = _prev_end(a_ends, e)
                row["assets_prev"] = fm.asof("Assets", pe, F) if pe else None
                gpv = g.asof("GrossProfit", e, F)
                if gpv is None:
                    rev = next((v for v in (fm.asof(t, e, F) for t in REVENUE) if v is not None), None)
                    cogs = next((v for v in (g.asof(t, e, F) for t in COGS) if v is not None), None)
                    gpv = rev - cogs if rev is not None and cogs is not None else None
                row["gp"] = gpv
                out[cik].append(((_d(F) + timedelta(1)).isoformat(), row))
    for v in out.values():
        v.sort(key=lambda x: x[0])
    return out


def _latest(rows, d, max_age_days=460):
    i = bisect_right([x[0] for x in rows], d)
    if i and (_d(d) - _d(rows[i - 1][0])).days <= max_age_days:
        return rows[i - 1][1]
    return None


def fundamental_signals(P, rows):
    """-> {name: {d: {cik: value}}} for accruals, ey, asset_growth, gross_prof (latest 10-K available at t)."""
    out = {n: {} for n in ("accruals", "ey", "asset_growth", "gross_prof")}
    for d in P.days:
        acc, ey, ag, gpa = {}, {}, {}, {}
        for k, s in P.elig[d].items():
            v = rows.get(k)
            r = _latest(v, d) if v else None
            if not r:
                continue
            a, a0, ni = r["assets"], r["assets_prev"], r["ni"]
            if a and a > 0:
                avg = (a + a0) / 2 if a0 and a0 > 0 else a
                if ni is not None and r["cfo"] is not None:
                    acc[k] = (ni - r["cfo"]) / avg
                if a0 and a0 > 0:
                    ag[k] = a / a0 - 1
                if r["gp"] is not None:
                    gpa[k] = r["gp"] / a
            sh = P.shares.asof(k, d)
            px = P.prices[d][s]["close"]
            if ni is not None and sh and sh > 0 and px > 0:
                ey[k] = ni / (sh * px)
        out["accruals"][d], out["ey"][d], out["asset_growth"][d], out["gross_prof"][d] = acc, ey, ag, gpa
    return out


# ---------------- evaluation pieces ----------------
def _sets(P, sig, d, q, sign, min_names):
    s = {k: v for k, v in sig.get(d, {}).items() if k in P.elig[d] and v is not None and math.isfinite(v)}
    if len(s) < min_names:
        return None
    ks = sorted(s, key=lambda k: s[k])
    n = max(1, len(ks) // q)
    lo, hi = ks[:n], ks[-n:]
    return (hi, lo) if sign > 0 else (lo, hi)


def long_vs_ew(P, sig, q, sign, bps=25, min_names=50):
    """Long leg (top by sign) net of its own turnover cost minus the EW eligible universe; plus SPY B&H per month."""
    out, wp = [], {}
    for i, d in enumerate(P.days[:-1]):
        st = _sets(P, sig, d, q, sign, min_names)
        if not st:
            continue
        lng = [x for x in (P.next_ret(k, i) for k in st[0]) if x is not None]
        ew = [x for x in (P.next_ret(k, i) for k in P.elig[d]) if x is not None]
        if not lng or not ew:
            continue
        w = {k: 1 / len(st[0]) for k in st[0]}
        to = _turnover(wp, w); wp = w
        ln = fmean(lng) - bps / 1e4 * to
        out.append({"form": d, "next": P.days[i + 1], "long_net": ln, "ew": fmean(ew), "active": ln - fmean(ew),
                    "spy": P.rets.get("SYM:SPY", {}).get(P.days[i + 1])})
    return out


def _ann(xs):
    if len(xs) < 12:
        return {"n": len(xs)}
    sd = pstdev(xs)
    eq = 1.0
    mdd, peak = 0.0, 1.0
    for x in xs:
        eq *= 1 + x; peak = max(peak, eq); mdd = min(mdd, eq / peak - 1)
    return {"n": len(xs), "ann_mean": 12 * fmean(xs), "sharpe_ann": fmean(xs) / sd * math.sqrt(12) if sd else None, "mdd": mdd}


def leg_summary(series):
    spy = [x["spy"] for x in series if x["spy"] is not None]
    return {"long_net": _ann([x["long_net"] for x in series]), "ew_universe": _ann([x["ew"] for x in series]),
            "spy_buy_hold": _ann(spy), "active_vs_ew": {**_ann([x["active"] for x in series]),
                                                        "nw_t": nw_t([x["active"] for x in series], lags=1) if len(series) > 12 else None},
            "long_minus_spy_ann": (12 * fmean([x["long_net"] - x["spy"] for x in series if x["spy"] is not None])
                                   if spy else None)}


def placebo(P, sig, q, actual_series, n=500, seed=20261122, min_names=50):
    """Random sort of the same names each month (signal shuffled cross-sectionally). Each draw is charged the actual
    trial's own monthly cost (so the comparison is not flattered by the placebo's higher turnover).
    -> one-sided p = (1 + #(placebo mean >= actual mean)) / (1 + n)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    act = {x["next"]: x for x in actual_series}
    months, cost = [], []
    for i, d in enumerate(P.days[:-1]):
        a = act.get(P.days[i + 1])
        if a is None:
            continue
        keys = [k for k, v in sig.get(d, {}).items() if k in P.elig[d] and v is not None and math.isfinite(v)]
        if len(keys) < min_names:
            continue
        r = np.array([P.next_ret(k, i) if P.next_ret(k, i) is not None else np.nan for k in keys])
        months.append((r, max(1, len(keys) // q)))
        cost.append(a["gross"] - a["active"])
    if not months:
        return {"p": None}
    am = fmean(x["active"] for x in actual_series)
    draws = np.empty(n)
    for b in range(n):
        tot = 0.0
        for (r, k), c in zip(months, cost):
            pm = rng.permutation(len(r))
            t, s = r[pm[:k]], r[pm[-k:]]
            tot += (np.nanmean(t) if np.isfinite(t).any() else 0.0) - (np.nanmean(s) if np.isfinite(s).any() else 0.0) - c
        draws[b] = tot / len(months)
    return {"p": float((1 + (draws >= am).sum()) / (1 + n)), "actual_mean_m": am, "placebo_mean_m": float(draws.mean()),
            "placebo_p95_m": float(np.percentile(draws, 95)), "n": n}


def walk_forward_select(series_by_q, min_hist=24):
    """Each month choose the grid point with the higher expanding trailing net Sharpe (months strictly before)."""
    months = sorted(set().union(*[{x["next"] for x in s} for s in series_by_q.values()]))
    by = {q: {x["next"]: x["active"] for x in s} for q, s in series_by_q.items()}
    out = []
    for j, m in enumerate(months):
        if j < min_hist:
            continue
        best, bs = None, -1e9
        for q, mp in by.items():
            h = [mp[x] for x in months[:j] if x in mp]
            if len(h) >= min_hist and pstdev(h) > 0:
                s = fmean(h) / pstdev(h)
                if s > bs:
                    best, bs = q, s
        if best is not None and m in by[best]:
            out.append({"next": m, "q": best, "active": by[best][m]})
    a = [x["active"] for x in out]
    return {"n": len(a), "mean_m": fmean(a) if a else None, "nw_t": nw_t(a, lags=1) if len(a) > 12 else None,
            "q_choices": {str(q): sum(1 for x in out if x["q"] == q) for q in series_by_q}}


def _logit_fit(z, y, iters=25):
    import numpy as np
    X = np.column_stack([np.ones_like(z), z])
    w = np.zeros(2)
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (y - p)
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, g)
        w += step
        if np.abs(step).max() < 1e-8:
            break
    return w


def brier_oos(P, sig, sign, min_months=24, n_boot=1000, seed=7, min_names=50):
    """Question per stock-month: next-month return > cross-sectional median of the names scored that month.
    Forecast: logistic(a + b * z), z = signed cross-sectional rank in [-0.5, 0.5], fitted on all COMPLETED months
    (outcome of formation t-1 is known at t). Reference: expanding climatology (training base rate)."""
    import numpy as np
    from ..hypotheses.multiple_testing import stationary_bootstrap_indices
    data = []
    for i, d in enumerate(P.days[:-1]):
        s = {k: v for k, v in sig.get(d, {}).items() if k in P.elig[d] and v is not None and math.isfinite(v)}
        kr = [(k, s[k], P.next_ret(k, i)) for k in s]
        kr = [x for x in kr if x[2] is not None]
        if len(kr) < min_names:
            continue
        v = np.array([x[1] for x in kr]); r = np.array([x[2] for x in kr])
        z = (v.argsort().argsort() + 0.5) / len(v) - 0.5
        data.append((d, sign * z, (r > np.median(r)).astype(float)))
    rows = []
    for j in range(min_months, len(data)):
        Z = np.concatenate([x[1] for x in data[:j]]); Y = np.concatenate([x[2] for x in data[:j]])
        w = _logit_fit(Z, Y)
        z, y = data[j][1], data[j][2]
        p = 1 / (1 + np.exp(-(w[0] + w[1] * z)))
        c = Y.mean()
        rows.append({"form": data[j][0], "n": len(y), "brier": float(((p - y) ** 2).mean()),
                     "brier_clim": float(((c - y) ** 2).mean()), "brier_coin": float(((0.5 - y) ** 2).mean()), "slope": float(w[1])})
    if not rows:
        return {"n_months": 0}
    N = sum(x["n"] for x in rows)
    b = sum(x["brier"] * x["n"] for x in rows) / N
    bc = sum(x["brier_clim"] * x["n"] for x in rows) / N
    b5 = sum(x["brier_coin"] * x["n"] for x in rows) / N
    diff = [x["brier_clim"] - x["brier"] for x in rows]
    rng = random.Random(seed)
    T = len(diff)
    m0 = fmean(diff)
    bm = [fmean(diff[i] for i in stationary_bootstrap_indices(T, 6, rng)) - m0 for _ in range(n_boot)]
    p = (1 + sum(x >= m0 for x in bm)) / (1 + n_boot)
    return {"n_months": T, "n_obs": N, "brier": b, "brier_clim": bc, "brier_coin": b5, "bss_vs_clim": 1 - b / bc if bc else None,
            "bss_vs_coin": 1 - b / b5 if b5 else None, "boot_p_one_sided": p, "last_slope": rows[-1]["slope"],
            "first_form": rows[0]["form"], "last_form": rows[-1]["form"]}
