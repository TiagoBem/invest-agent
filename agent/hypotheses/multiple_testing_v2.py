"""Multiple testing v2 (batch-1 audit fix). v1 studentized observed AND bootstrap statistics with a Newey-West sd
(Bartlett, ~4 lags) that is smaller than the stationary-bootstrap dispersion of the mean under serial/cross
dependence, and used p = cnt/B -> simulated size 11-18% at nominal 5-10% (reports/mt_calibration_2026-10-20.json).
v2: scale = bootstrap sd of sqrt(T)*mean (Hansen 2005, eq. for omega-hat via bootstrap), identical for observed and
bootstrap statistics, and p = (1 + cnt) / (1 + B)."""
import math
import random
from statistics import fmean, pstdev

from .multiple_testing import stationary_bootstrap_indices


def _boot(d, n_boot, mean_block, seed):
    T = len(d[0])
    rng = random.Random(seed)
    return [[sum(dk[i] for i in idx) / T for dk in d] for idx in
            (stationary_bootstrap_indices(T, mean_block, rng) for _ in range(n_boot))]


def _setup(d, n_boot, mean_block, seed):
    K, T = len(d), len(d[0])
    m = [fmean(x) for x in d]
    bm = _boot(d, n_boot, mean_block, seed)
    w = [max(pstdev([math.sqrt(T) * b[k] for b in bm]), 1e-12) for k in range(K)]
    return K, T, m, bm, w


def _p(cnt, B):
    return (1 + cnt) / (1 + B)


def white_reality_check(d, n_boot=2000, mean_block=6, seed=11):
    K, T, m, bm, _ = _setup(d, n_boot, mean_block, seed)
    stat = max(math.sqrt(T) * x for x in m)
    cnt = sum(max(math.sqrt(T) * (b[k] - m[k]) for k in range(K)) >= stat for b in bm)
    return {"stat": stat, "p_value": _p(cnt, n_boot), "n_strategies": K, "T": T, "n_boot": n_boot, "version": 2}


def hansen_spa(d, n_boot=2000, mean_block=6, seed=13):
    K, T, m, bm, w = _setup(d, n_boot, mean_block, seed)
    t_obs = max(0.0, max(math.sqrt(T) * m[k] / w[k] for k in range(K)))
    thr = math.sqrt(2 * math.log(math.log(T))) if T > 15 else 0.0
    mus = {"c": [m[k] if math.sqrt(T) * m[k] / w[k] <= -thr else 0.0 for k in range(K)],
           "l": [min(m[k], 0.0) for k in range(K)], "u": [0.0] * K}
    res = {}
    for name, mu in mus.items():
        cnt = sum(max(0.0, max(math.sqrt(T) * (b[k] - m[k] + mu[k]) / w[k] for k in range(K))) >= t_obs for b in bm)
        res[f"p_{name}"] = _p(cnt, n_boot)
    return {"stat": t_obs, "p_value": res["p_c"], **res, "n_strategies": K, "T": T, "n_boot": n_boot, "version": 2}


def romano_wolf(d, n_boot=2000, mean_block=6, seed=17):
    K, T, m, bm, w = _setup(d, n_boot, mean_block, seed)
    t = [math.sqrt(T) * m[k] / w[k] for k in range(K)]
    tb = [[math.sqrt(T) * (b[k] - m[k]) / w[k] for k in range(K)] for b in bm]
    order = sorted(range(K), key=lambda k: -t[k])
    p_adj, prev = [None] * K, 0.0
    for j, k in enumerate(order):
        act = order[j:]
        prev = max(prev, _p(sum(max(r[a] for a in act) >= t[k] for r in tb), n_boot))
        p_adj[k] = prev
    return [{"t": t[k], "p_adj": p_adj[k]} for k in range(K)]
