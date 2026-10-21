"""Position-sizing RESEARCH: produces hypothetical weight vectors for study and backtests. Not advice, no orders."""


def equal_weight(instruments: list, total: float = 1.0) -> dict:
    if not instruments:
        return {}
    return {i: total / len(instruments) for i in instruments}


def inverse_vol(vols: dict, total: float = 1.0) -> dict:
    if any(v <= 0 for v in vols.values()):
        raise ValueError("volatilities must be positive")
    inv = {i: 1 / v for i, v in vols.items()}
    s = sum(inv.values())
    return {i: total * x / s for i, x in inv.items()}


def cap_weights(w: dict, cap: float, max_iter: int = 100) -> dict:
    """Iteratively cap weights at `cap` and redistribute the excess pro rata to uncapped names (total preserved
    when feasible; if cap * n < total the result is all names at cap and the shortfall stays in cash)."""
    w = dict(w)
    total = sum(w.values())
    for _ in range(max_iter):
        over = {i: x for i, x in w.items() if x > cap + 1e-15}
        if not over:
            break
        excess = sum(x - cap for x in over.values())
        for i in over:
            w[i] = cap
        free = {i: x for i, x in w.items() if x < cap - 1e-15}
        fs = sum(free.values())
        if not free or fs == 0:
            break
        for i, x in free.items():
            w[i] = x + excess * x / fs
    assert sum(w.values()) <= total + 1e-9
    return w


def vol_target_scale(w: dict, portfolio_vol: float, target_vol: float, max_gross: float = 1.0) -> dict:
    if portfolio_vol <= 0:
        raise ValueError("portfolio_vol must be positive")
    k = target_vol / portfolio_vol
    g = sum(abs(x) for x in w.values()) * k
    if g > max_gross:
        k *= max_gross / g
    return {i: x * k for i, x in w.items()}


def kelly_fraction_binary(p: float, b: float, fraction: float = 0.25) -> float:
    """Fractional Kelly for a binary bet paying b per unit staked with win probability p (research illustration
    only; real returns are not binary and p is never known)."""
    if not 0 <= p <= 1 or b <= 0:
        raise ValueError("bad inputs")
    f = (p * (b + 1) - 1) / b
    return max(0.0, f) * fraction
