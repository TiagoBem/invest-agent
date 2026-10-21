"""Temporal validation splits: walk-forward and purged k-fold with embargo (Lopez de Prado style). Stdlib.

Samples are indexed 0..n-1 in time order; sample i's label uses information from i to i+label_horizon (inclusive)."""


def walk_forward(n: int, train: int, test: int, step: int | None = None, gap: int = 0, expanding: bool = False) -> list:
    """-> [(train_idx, test_idx)]; train always strictly precedes test, separated by `gap` samples."""
    if min(n, train, test) <= 0 or gap < 0:
        raise ValueError("bad sizes")
    step = step or test
    out, start = [], 0
    while True:
        tr0 = 0 if expanding else start
        tr1 = start + train            # exclusive
        te0, te1 = tr1 + gap, tr1 + gap + test
        if te1 > n:
            break
        out.append((list(range(tr0, tr1)), list(range(te0, te1))))
        start += step
    return out


def purged_kfold(n: int, k: int, label_horizon: int = 0, embargo: int = 0) -> list:
    """Contiguous test folds. Training excludes (a) samples whose label window [i, i+h] overlaps the test span
    (purging) and (b) `embargo` samples right after the test span."""
    if k < 2 or n < k:
        raise ValueError("need 2 <= k <= n")
    bounds = [round(j * n / k) for j in range(k + 1)]
    out = []
    for j in range(k):
        t0, t1 = bounds[j], bounds[j + 1]          # test = [t0, t1)
        test = list(range(t0, t1))
        train = [i for i in range(n)
                 if not (t0 <= i < t1)                       # not test
                 and not (i < t0 and i + label_horizon >= t0)  # purge: label leaks into test span
                 and not (t1 <= i < t1 + embargo)]           # embargo after test
        out.append((train, test))
    return out


def leakage(splits: list, label_horizon: int) -> list:
    """Diagnostics: (fold, train_i, test_j) where train label window overlaps any test sample. Empty == clean."""
    bad = []
    for f, (tr, te) in enumerate(splits):
        lo, hi = min(te), max(te)
        for i in tr:
            if i < lo and i + label_horizon >= lo:
                bad.append((f, i, lo))
            if lo <= i <= hi:
                bad.append((f, i, i))
    return bad
