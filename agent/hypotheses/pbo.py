"""Probability of Backtest Overfitting via Combinatorially Symmetric Cross-Validation (CSCV).
Bailey, Borwein, López de Prado & Zhu (2017), "The Probability of Backtest Overfitting", J. Computational Finance 20(4).

Input: a T x N performance matrix (T periods, N strategy configurations that were ALL tried). Rows are split into S
contiguous, equal blocks (S even; the last T mod S rows are dropped and reported). For every one of the C(S, S/2)
ways to pick S/2 blocks as in-sample (IS) and the complement as out-of-sample (OOS):
  n* = argmax IS performance; w = OOS rank of n* among the N configs, scaled to (0, 1) as rank/(N+1);
  logit = ln(w / (1 - w)).
PBO = share of splits with logit <= 0 (the IS winner is at or below the OOS median).
Also returned: the regression slope of OOS on IS performance of n* ("performance degradation") and
P(OOS performance of n* < 0) ("probability of loss"). Performance metric: per-period Sharpe (mean/sd), default."""
import math
from itertools import combinations
from statistics import fmean, pstdev


def sharpe_pp(x):
    s = pstdev(x) if len(x) > 1 else 0.0
    return fmean(x) / s if s > 0 else (0.0 if not x else math.copysign(1e9, fmean(x)) if fmean(x) else 0.0)


def cscv(M, S=16, metric=sharpe_pp, max_splits=None):
    T, N = len(M), len(M[0]) if M else 0
    if S % 2 or S < 2:
        raise ValueError("S must be an even integer >= 2")
    if N < 2:
        raise ValueError("need at least 2 configurations")
    blk = T // S
    if blk < 2:
        raise ValueError("too few periods for S blocks")
    blocks = [list(range(i * blk, (i + 1) * blk)) for i in range(S)]
    cols = [[M[t][n] for t in range(T)] for n in range(N)]
    logits, is_best, oos_best = [], [], []
    for k, ins in enumerate(combinations(range(S), S // 2)):
        if max_splits and k >= max_splits:
            break
        oos = [b for b in range(S) if b not in ins]
        ii = [t for b in ins for t in blocks[b]]
        oo = [t for b in oos for t in blocks[b]]
        pis = [metric([c[t] for t in ii]) for c in cols]
        poo = [metric([c[t] for t in oo]) for c in cols]
        nstar = max(range(N), key=lambda n: pis[n])
        rank = 1 + sum(1 for n in range(N) if poo[n] < poo[nstar]) + 0.5 * sum(1 for n in range(N) if n != nstar and poo[n] == poo[nstar])
        w = rank / (N + 1)
        logits.append(math.log(w / (1 - w)))
        is_best.append(pis[nstar]); oos_best.append(poo[nstar])
    n = len(logits)
    mi, mo = fmean(is_best), fmean(oos_best)
    vx = sum((a - mi) ** 2 for a in is_best)
    slope = sum((a - mi) * (b - mo) for a, b in zip(is_best, oos_best)) / vx if vx else None
    return {"pbo": sum(1 for l in logits if l <= 0) / n, "n_splits": n, "S": S, "N": N, "T_used": blk * S, "T_dropped": T - blk * S,
            "logit_median": sorted(logits)[n // 2], "degradation_slope": slope, "prob_oos_loss": sum(1 for b in oos_best if b < 0) / n,
            "mean_is_sharpe_pp": mi, "mean_oos_sharpe_pp": mo}
