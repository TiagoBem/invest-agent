"""Multiple-testing corrections on a family of strategies vs a benchmark (stdlib).

Inputs: d[k][t] = loss-differential series (strategy k excess over benchmark, per period; larger is better), all of
equal length T and time-aligned.
  - stationary_bootstrap_indices: Politis & Romano (1994), mean block length 1/p.
  - white_reality_check: White (2000) RC p-value for H0: max_k E[d_k] <= 0 (non-studentized).
  - hansen_spa: Hansen (2005) SPA test, studentized, consistent ('c') recentring with the -sqrt(2 loglog T) threshold;
    also returns the lower ('l') and upper ('u'=RC-like studentized) p-values.
  - romano_wolf: Romano & Wolf (2005) stepdown, studentized max-t, familywise-error adjusted p-values per strategy.
All bootstraps reuse the SAME resampled time indices across strategies (keeps cross-sectional dependence)."""
import math
import random
from statistics import fmean


def stationary_bootstrap_indices(T: int, mean_block: float, rng: random.Random) -> list:
    p = 1.0 / mean_block
    idx, t = [], rng.randrange(T)
    for _ in range(T):
        idx.append(t)
        t = rng.randrange(T) if rng.random() < p else (t + 1) % T
    return idx


def _hac_sd(x, lags=None):
    """Newey-West long-run sd of the sample mean * sqrt(T) (Bartlett kernel)."""
    T = len(x)
    m = fmean(x)
    e = [v - m for v in x]
    L = lags if lags is not None else int(4 * (T / 100) ** (2 / 9))
    g0 = sum(v * v for v in e) / T
    s = g0
    for l in range(1, L + 1):
        g = sum(e[t] * e[t - l] for t in range(l, T)) / T
        s += 2 * (1 - l / (L + 1)) * g
    return math.sqrt(max(s, 1e-18))


def _boot_means(d, n_boot, mean_block, seed):
    T = len(d[0])
    rng = random.Random(seed)
    out = []
    for _ in range(n_boot):
        idx = stationary_bootstrap_indices(T, mean_block, rng)
        out.append([sum(dk[i] for i in idx) / T for dk in d])
    return out


def white_reality_check(d, n_boot=2000, mean_block=6, seed=11) -> dict:
    T = len(d[0])
    m = [fmean(dk) for dk in d]
    stat = max(math.sqrt(T) * x for x in m)
    bm = _boot_means(d, n_boot, mean_block, seed)
    cnt = sum(1 for b in bm if max(math.sqrt(T) * (b[k] - m[k]) for k in range(len(d))) >= stat)
    return {"stat": stat, "p_value": cnt / n_boot, "n_strategies": len(d), "T": T, "n_boot": n_boot, "mean_block": mean_block}


def hansen_spa(d, n_boot=2000, mean_block=6, seed=13) -> dict:
    K, T = len(d), len(d[0])
    m = [fmean(dk) for dk in d]
    w = [_hac_sd(dk) for dk in d]
    t_obs = max(0.0, max(math.sqrt(T) * m[k] / w[k] for k in range(K)))
    thr = math.sqrt(2 * math.log(math.log(T))) if T > 15 else 0.0
    mu_c = [m[k] if math.sqrt(T) * m[k] / w[k] <= -thr else 0.0 for k in range(K)]
    mu_l = [min(m[k], 0.0) for k in range(K)]
    bm = _boot_means(d, n_boot, mean_block, seed)
    res = {}
    for name, mu in (("c", mu_c), ("l", mu_l), ("u", [0.0] * K)):
        cnt = 0
        for b in bm:
            tb = max(0.0, max(math.sqrt(T) * (b[k] - m[k] + mu[k]) / w[k] for k in range(K)))
            cnt += tb >= t_obs
        res[f"p_{name}"] = cnt / n_boot
    return {"stat": t_obs, "p_value": res["p_c"], **res, "n_strategies": K, "T": T, "n_boot": n_boot, "mean_block": mean_block}


def romano_wolf(d, n_boot=2000, mean_block=6, seed=17) -> list:
    """-> per strategy: {'t': studentized stat, 'p_adj': stepdown FWER-adjusted p}."""
    K, T = len(d), len(d[0])
    m = [fmean(dk) for dk in d]
    w = [_hac_sd(dk) for dk in d]
    t = [math.sqrt(T) * m[k] / w[k] for k in range(K)]
    bm = _boot_means(d, n_boot, mean_block, seed)
    tb = [[math.sqrt(T) * (b[k] - m[k]) / w[k] for k in range(K)] for b in bm]
    order = sorted(range(K), key=lambda k: -t[k])
    p_adj, prev = [None] * K, 0.0
    for j, k in enumerate(order):
        active = order[j:]
        cnt = sum(1 for row in tb if max(row[a] for a in active) >= t[k])
        prev = max(prev, cnt / n_boot)
        p_adj[k] = prev
    return [{"t": t[k], "p_adj": p_adj[k]} for k in range(K)]
