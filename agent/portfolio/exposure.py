"""Exposure analysis of a hypothetical weight vector (fractions of equity; cash = 1 - sum of weights)."""
import math


def exposures(weights: dict, meta: dict, dims=("asset_class", "currency", "sector", "country")) -> dict:
    missing = sorted(set(weights) - set(meta))
    if missing:
        raise ValueError(f"no metadata for {missing}")
    gross = sum(abs(w) for w in weights.values())
    net = sum(weights.values())
    out = {"gross": gross, "net": net, "long": sum(w for w in weights.values() if w > 0),
           "short": sum(w for w in weights.values() if w < 0), "cash": 1 - net}
    for d in dims:
        agg = {}
        for i, w in weights.items():
            k = meta[i].get(d) or "unknown"
            agg[k] = agg.get(k, 0.0) + w
        out[f"by_{d}"] = dict(sorted(agg.items()))
    aw = [abs(w) / gross for w in weights.values()] if gross else []
    hhi = sum(a * a for a in aw)
    out["concentration"] = {"max_abs_weight": max((abs(w) for w in weights.values()), default=0.0), "hhi": hhi,
                            "effective_n": (1 / hhi) if hhi else None}
    return out


def portfolio_vol(weights: dict, cov: dict) -> float:
    """cov[(i, j)] per-period covariance; returns per-period volatility."""
    ks = list(weights)
    var = sum(weights[i] * weights[j] * cov[(i, j)] if (i, j) in cov else weights[i] * weights[j] * cov[(j, i)]
              for i in ks for j in ks)
    if var < -1e-15:
        raise ValueError("covariance not positive semi-definite for these weights")
    return math.sqrt(max(var, 0.0))


def historical_var_es(returns: list, level: float = 0.95) -> dict:
    """Historical VaR/ES of a return series (positive numbers = losses). Small samples are flagged."""
    n = len(returns)
    if n == 0:
        raise ValueError("empty series")
    losses = sorted(-r for r in returns)
    k = min(n - 1, math.ceil(level * n) - 1)
    var = losses[k]
    tail = losses[k:]
    return {"var": var, "es": sum(tail) / len(tail), "level": level, "n": n, "small_sample": n < 250}
