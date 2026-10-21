"""Performance metrics on periodic net returns (monthly by default; ppy = periods per year)."""
import math
import random
from statistics import fmean, pstdev


def ann_return(r, ppy=12):
    g = 1.0
    for x in r:
        g *= 1 + x
    return g ** (ppy / len(r)) - 1 if r else None


def sharpe(ex, ppy=12):
    s = pstdev(ex) if len(ex) > 1 else 0
    return fmean(ex) / s * math.sqrt(ppy) if s else None


def sortino(ex, ppy=12):
    dn = [min(0.0, x) for x in ex]
    s = math.sqrt(fmean([x * x for x in dn])) if ex else 0
    return fmean(ex) / s * math.sqrt(ppy) if s else None


def max_drawdown(r):
    peak, eq, mdd = 1.0, 1.0, 0.0
    for x in r:
        eq *= 1 + x
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    return mdd


def expected_shortfall(r, q=0.05):
    s = sorted(r)
    k = max(1, int(len(s) * q))
    return fmean(s[:k])


def hit_rate(r):
    nz = [x for x in r if x != 0]
    return sum(x > 0 for x in nz) / len(nz) if nz else None


def block_bootstrap_ci(x, stat=fmean, block=6, n_boot=2000, level=0.9, seed=5):
    n = len(x)
    rng = random.Random(seed)
    vals = []
    for _ in range(n_boot):
        out = []
        while len(out) < n:
            i = rng.randrange(0, max(1, n - block + 1))
            out += x[i:i + block]
        vals.append(stat(out[:n]))
    vals.sort()
    a = (1 - level) / 2
    return vals[int(a * n_boot)], vals[int((1 - a) * n_boot) - 1]


def summary(net, rf, bench=None, turnover=None, ppy=12) -> dict:
    """net: strategy net returns; rf: cash returns (same length); bench: benchmark net returns."""
    ex = [a - b for a, b in zip(net, rf)]
    out = {"n": len(net), "ann_return": ann_return(net, ppy), "ann_vol": pstdev(net) * math.sqrt(ppy) if len(net) > 1 else None,
           "sharpe": sharpe(ex, ppy), "sortino": sortino(ex, ppy), "max_drawdown": max_drawdown(net),
           "es_5pct": expected_shortfall(net), "hit_rate_excess": hit_rate(ex),
           "mean_excess_ann_ci90": [v * ppy for v in block_bootstrap_ci(ex)] if len(ex) > 12 else None}
    if turnover is not None:
        out["turnover_ann"] = fmean(turnover) * ppy if turnover else 0.0
    if bench is not None:
        act = [a - b for a, b in zip(net, bench)]
        out["active_ann"] = fmean(act) * ppy
        out["info_ratio"] = sharpe(act, ppy)
        out["active_ann_ci90"] = [v * ppy for v in block_bootstrap_ci(act)] if len(act) > 12 else None
    return out
