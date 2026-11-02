"""Forecast scoring metrics (pure functions, hand-checked tests).

Binary probability forecasts: brier, log_loss, calibration_bins (+ reliability
gap). Direction forecasts: directional_accuracy with an explicit sample size and
a Wilson 95% interval. Interval forecasts: interval_coverage vs nominal.
Every function returns n so a small-sample result cannot be reported without it."""
import math


def _check_p(p):
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"probability {p} outside [0,1]")


def brier(ps, outcomes) -> dict:
    ps, os_ = list(ps), [bool(o) for o in outcomes]
    if len(ps) != len(os_) or not ps:
        raise ValueError("need equal-length, non-empty inputs")
    for p in ps:
        _check_p(p)
    return {"brier": sum((p - o) ** 2 for p, o in zip(ps, os_)) / len(ps), "n": len(ps)}


def log_loss(ps, outcomes, eps=1e-12) -> dict:
    ps, os_ = list(ps), [bool(o) for o in outcomes]
    if len(ps) != len(os_) or not ps:
        raise ValueError("need equal-length, non-empty inputs")
    tot = 0.0
    for p, o in zip(ps, os_):
        _check_p(p)
        q = p if o else 1 - p
        tot += -math.log(min(max(q, eps), 1.0))
    return {"log_loss": tot / len(ps), "n": len(ps)}


def calibration_bins(ps, outcomes, n_bins=10) -> dict:
    """Equal-width bins on [0,1]; p == 1.0 goes in the last bin. Returns per-bin
    mean forecast, observed frequency, count, and the count-weighted mean
    absolute gap (expected calibration error)."""
    ps, os_ = list(ps), [bool(o) for o in outcomes]
    if len(ps) != len(os_) or not ps:
        raise ValueError("need equal-length, non-empty inputs")
    bins = [[] for _ in range(n_bins)]
    for p, o in zip(ps, os_):
        _check_p(p)
        bins[min(int(p * n_bins), n_bins - 1)].append((p, o))
    rows, ece = [], 0.0
    for i, b in enumerate(bins):
        if not b:
            rows.append({"bin": i, "lo": i / n_bins, "hi": (i + 1) / n_bins, "n": 0, "mean_p": None, "freq": None})
            continue
        mp = sum(p for p, _ in b) / len(b)
        fr = sum(o for _, o in b) / len(b)
        ece += len(b) / len(ps) * abs(mp - fr)
        rows.append({"bin": i, "lo": i / n_bins, "hi": (i + 1) / n_bins, "n": len(b), "mean_p": mp, "freq": fr})
    return {"bins": rows, "ece": ece, "n": len(ps)}


def wilson_interval(k: int, n: int, z: float = 1.959963984540054) -> tuple:
    if n == 0:
        return (None, None)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def directional_accuracy(pred_signs, realised) -> dict:
    """pred_signs in {-1, +1}; realised are returns. Realised == 0 is excluded and counted."""
    hits = n = ties = 0
    for s, r in zip(pred_signs, realised):
        if s not in (-1, 1):
            raise ValueError("pred sign must be -1 or +1")
        if r == 0:
            ties += 1
            continue
        n += 1
        hits += (r > 0) == (s > 0)
    lo, hi = wilson_interval(hits, n)
    return {"accuracy": hits / n if n else None, "n": n, "excluded_zero": ties, "wilson95": [lo, hi]}


def interval_coverage(intervals, realised, nominal: float) -> dict:
    hits = 0
    n = 0
    for (lo, hi), r in zip(intervals, realised):
        if lo > hi:
            raise ValueError("lo > hi")
        n += 1
        hits += lo <= r <= hi
    if n == 0:
        raise ValueError("no intervals")
    lo, hi = wilson_interval(hits, n)
    return {"coverage": hits / n, "nominal": nominal, "n": n, "wilson95": [lo, hi],
            "nominal_inside_ci": lo <= nominal <= hi}


def brier_skill(ps, outcomes, ref_ps, n_bins=10) -> dict:
    """D-146: Brier skill score vs a reference forecast (e.g. PIT climatology) + Murphy decomposition.
    BSS = 1 - Brier / Brier_ref; Brier = REL - RES + UNC (binned). Score each question separately; never pool."""
    if not ps or len(ps) != len(outcomes) or len(ps) != len(ref_ps):
        raise ValueError("ps, outcomes and ref_ps must be non-empty and aligned")
    for p in list(ps) + list(ref_ps):
        _check_p(p)
    ys = [1.0 if o else 0.0 for o in outcomes]
    n = len(ys)
    bs = sum((p - y) ** 2 for p, y in zip(ps, ys)) / n
    br = sum((p - y) ** 2 for p, y in zip(ref_ps, ys)) / n
    yb = sum(ys) / n
    bins = {}
    for p, y in zip(ps, ys):
        bins.setdefault(min(int(p * n_bins), n_bins - 1), []).append((p, y))
    rel = sum(len(b) * (sum(p for p, _ in b) / len(b) - sum(y for _, y in b) / len(b)) ** 2 for b in bins.values()) / n
    res = sum(len(b) * (sum(y for _, y in b) / len(b) - yb) ** 2 for b in bins.values()) / n
    return {"n": n, "brier": bs, "brier_ref": br, "bss": (1 - bs / br) if br > 0 else None,
            "rel": rel, "res": res, "unc": yb * (1 - yb), "base_rate": yb}
