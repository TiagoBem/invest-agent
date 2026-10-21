"""Benchmarks built from the SAME point-in-time data and the same simulator/cost model as the strategy,
so strategy-minus-benchmark differences are not artefacts of different data or accounting."""
from .simulator import run


def static_weights_benchmark(store, calendar, weights: dict, cost_model, rebalance_every: int | None = None,
                             cash_rate_daily: float = 0.0):
    """Buy-and-hold of `weights` from the first fill (rebalance_every=None) or periodic rebalancing every k days."""
    insts = sorted(weights)
    state = {"k": 0}

    def strat(view, t, w):
        k = state["k"]
        state["k"] += 1
        if k == 0 or (rebalance_every and k % rebalance_every == 0):
            return dict(weights)
        return None

    return run(store, calendar, insts, strat, cost_model, cash_rate_daily=cash_rate_daily,
               max_gross=max(1.0, sum(abs(x) for x in weights.values())))
