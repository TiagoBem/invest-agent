"""Performance statistics with sample-size disclosure.

sharpe/sortino use per-period returns and annualise by sqrt(periods_per_year).
Bootstrap CI is an iid bootstrap (seeded; ignores autocorrelation; stated in output).
Deflated Sharpe ratio follows Bailey & Lopez de Prado (2014): the probability that
the true Sharpe exceeds the expected maximum Sharpe of N independent trials with
the observed cross-trial variance, adjusted for skewness and kurtosis."""
import math
import random
from statistics import NormalDist, fmean

N = NormalDist()
EULER = 0.5772156649015329


def _std(x):
    m = fmean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)) if len(x) > 1 else float("nan")


def max_drawdown(equity) -> float:
    peak, mdd = equity[0], 0.0
    for v in equity:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    return mdd


def sharpe(returns, rf_per_period=0.0, ppy=252) -> float | None:
    ex = [r - rf_per_period for r in returns]
    s = _std(ex)
    if len(ex) < 2 or not s or s != s:
        return None
    return fmean(ex) / s * math.sqrt(ppy)


def sortino(returns, rf_per_period=0.0, ppy=252) -> float | None:
    ex = [r - rf_per_period for r in returns]
    if len(ex) < 2:
        return None
    dd = math.sqrt(sum(min(r, 0) ** 2 for r in ex) / len(ex))
    return None if dd == 0 else fmean(ex) / dd * math.sqrt(ppy)


def moments(x):
    m, s = fmean(x), _std(x)
    n = len(x)
    if not s or n < 3:
        return 0.0, 3.0
    sk = sum(((v - m) / s) ** 3 for v in x) / n
    ku = sum(((v - m) / s) ** 4 for v in x) / n
    return sk, ku


def bootstrap_sharpe_ci(returns, n_boot=2000, alpha=0.05, seed=12345, ppy=252) -> dict:
    rng = random.Random(seed)
    n = len(returns)
    vals = []
    for _ in range(n_boot):
        s = sharpe([returns[rng.randrange(n)] for _ in range(n)], ppy=ppy)
        if s is not None:
            vals.append(s)
    vals.sort()
    if not vals:
        return {"lo": None, "hi": None, "n_boot": 0}
    lo = vals[int(alpha / 2 * len(vals))]
    hi = vals[min(int((1 - alpha / 2) * len(vals)), len(vals) - 1)]
    return {"lo": lo, "hi": hi, "n_boot": len(vals), "method": "iid bootstrap (ignores autocorrelation)", "seed": seed}


def probabilistic_sharpe(sr_pp: float, sr_benchmark_pp: float, n: int, skew: float, kurt: float) -> float:
    """PSR with per-period Sharpe ratios (not annualised)."""
    den = math.sqrt(max(1 - skew * sr_pp + (kurt - 1) / 4 * sr_pp ** 2, 1e-12))
    return N.cdf((sr_pp - sr_benchmark_pp) * math.sqrt(n - 1) / den)


def expected_max_sharpe(n_trials: int, var_trial_sr: float) -> float:
    if n_trials <= 1:
        return 0.0
    return math.sqrt(var_trial_sr) * ((1 - EULER) * N.inv_cdf(1 - 1 / n_trials)
                                      + EULER * N.inv_cdf(1 - 1 / (n_trials * math.e)))


def deflated_sharpe(returns, n_trials: int, var_trial_sr_pp: float) -> dict:
    """var_trial_sr_pp: variance of per-period Sharpe across ALL configurations tried."""
    n = len(returns)
    s = _std(returns)
    if n < 3 or not s:
        return {"dsr": None, "reason": "insufficient sample"}
    sr = fmean(returns) / s
    sk, ku = moments(returns)
    sr0 = expected_max_sharpe(n_trials, var_trial_sr_pp)
    return {"dsr": probabilistic_sharpe(sr, sr0, n, sk, ku), "sr_pp": sr, "sr0_pp": sr0, "n_trials": n_trials,
            "n_obs": n, "skew": sk, "kurtosis": ku}


def summary(res, ppy=252, rf_per_period=0.0, benchmark_returns=None) -> dict:
    r = res.returns
    n = len(r)
    tot = res.equity[-1] / res.equity[0] - 1
    out = {"n_periods": n, "total_return": tot,
           "cagr": (res.equity[-1] / res.equity[0]) ** (ppy / n) - 1 if n and res.equity[-1] > 0 else None,
           "vol_ann": _std(r) * math.sqrt(ppy) if n > 1 else None,
           "sharpe": sharpe(r, rf_per_period, ppy), "sortino": sortino(r, rf_per_period, ppy),
           "max_drawdown": max_drawdown(res.equity), "turnover_total": sum(res.turnover),
           "turnover_ann": sum(res.turnover) * ppy / n if n else None, "costs_total": sum(res.costs),
           "sample_size_warning": n < 252 * 3}
    if n >= 10:
        out["sharpe_ci95"] = bootstrap_sharpe_ci(r, ppy=ppy)
    if benchmark_returns is not None:
        if len(benchmark_returns) != n:
            raise ValueError("benchmark length mismatch")
        active = [a - b for a, b in zip(r, benchmark_returns)]
        te = _std(active) * math.sqrt(ppy) if n > 1 else None
        out["benchmark"] = {"total_return": math.prod(1 + b for b in benchmark_returns) - 1,
                            "excess_total_return": tot - (math.prod(1 + b for b in benchmark_returns) - 1),
                            "tracking_error_ann": te,
                            "information_ratio": (fmean(active) * ppy / te) if te else None}
    return out


def block_bootstrap_sharpe_ci(returns, block_len: int | None = None, n_boot=2000, alpha=0.05, seed=12345, ppy=252) -> dict:
    """Circular moving-block bootstrap: resamples contiguous blocks so serial dependence inside a block survives.
    Default block length ~ n^(1/3) (a common rule of thumb; not optimised)."""
    n = len(returns)
    if n < 10:
        return {"lo": None, "hi": None, "n_boot": 0, "reason": "insufficient sample"}
    L = block_len or max(2, round(n ** (1 / 3)))
    if L > n:
        raise ValueError("block length exceeds sample")
    rng = random.Random(seed)
    vals = []
    for _ in range(n_boot):
        s = []
        while len(s) < n:
            st = rng.randrange(n)
            s.extend(returns[(st + j) % n] for j in range(L))
        sr = sharpe(s[:n], ppy=ppy)
        if sr is not None:
            vals.append(sr)
    vals.sort()
    lo = vals[int(alpha / 2 * len(vals))]
    hi = vals[min(int((1 - alpha / 2) * len(vals)), len(vals) - 1)]
    return {"lo": lo, "hi": hi, "n_boot": len(vals), "block_len": L, "method": "circular moving-block bootstrap", "seed": seed}
