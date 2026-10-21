"""Event-driven daily simulator.

Timeline per trading day t (sorted decision times from the calendar):
  1. strategy(view_t, t, weights) -> target weights, where view_t is a
     PointInTimeView at t: data published after t raise LeakageError.
  2. Orders are filled at the NEXT day's close (t+1). Same-bar fills are not
     supported, so a signal can never trade on the price it was computed from.
  3. Costs = CostModel on traded notional at fill; cash earns cash_rate_daily.
Weights: dict instrument -> fraction of equity (sum |w| <= max_gross). The rest is cash.
"""
from dataclasses import dataclass, field

from ..core.pit import PointInTimeStore


@dataclass
class SimResult:
    dates: list
    equity: list
    returns: list
    turnover: list            # one-sided traded notional / pre-trade equity, per fill day
    costs: list
    weights: list
    trades: list = field(default_factory=list)
    cash: list = field(default_factory=list)          # cash after each day (index aligned with equity)
    positions: list = field(default_factory=list)     # units per instrument after each day
    prices: list = field(default_factory=list)        # prices used each day (index 1..)
    cash_rate_daily: float = 0.0


def run(store: PointInTimeStore, calendar: list[str], instruments: list[str], strategy, cost_model,
        initial_equity: float = 1.0, cash_rate_daily: float = 0.0, max_gross: float = 1.0,
        price_field: str = "close") -> SimResult:
    if len(calendar) < 2:
        raise ValueError("need at least two calendar dates")
    if calendar != sorted(calendar):
        raise ValueError("calendar not sorted")

    def px(t, inst):
        # price at close t, read through a view AT t (so it must be published by t)
        return store.view(t).get(inst, price_field, t).value

    cash = initial_equity
    pos = {i: 0.0 for i in instruments}       # units held
    weights = {i: 0.0 for i in instruments}
    eq_hist, ret_hist, to_hist, cost_hist, w_hist, trades = [initial_equity], [], [], [], [dict(weights)], []
    cash_hist, pos_hist, px_hist = [cash], [dict(pos)], [None]
    pending, decided_on = None, None
    for k in range(1, len(calendar)):
        t_prev, t = calendar[k - 1], calendar[k]
        # decision at t_prev with information available at t_prev
        target = strategy(store.view(t_prev), t_prev, dict(weights))
        if target is not None:
            if set(target) - set(instruments):
                raise ValueError(f"unknown instruments {set(target) - set(instruments)}")
            if sum(abs(w) for w in target.values()) > max_gross + 1e-12:
                raise ValueError("gross exposure above max_gross")
            pending, decided_on = target, t_prev
        # cash accrues over (t_prev, t]
        cash *= (1 + cash_rate_daily)
        prices = {i: px(t, i) for i in instruments}
        equity_pre = cash + sum(pos[i] * prices[i] for i in instruments)
        traded, cost_t = 0.0, 0.0
        if pending is not None:
            for i in instruments:
                tgt_units = pending.get(i, 0.0) * equity_pre / prices[i]
                d_units = tgt_units - pos[i]
                if abs(d_units) > 1e-15:
                    notional = d_units * prices[i]
                    c = cost_model.cost(notional)
                    cash -= notional + c
                    pos[i] = tgt_units
                    traded += abs(notional)
                    cost_t += c
                    trades.append({"date": t, "decided_on": decided_on, "instrument": i, "units": d_units, "price": prices[i],
                                   "notional": notional, "cost": c})
            pending = None
        equity = cash + sum(pos[i] * prices[i] for i in instruments)
        weights = {i: (pos[i] * prices[i] / equity if equity else 0.0) for i in instruments}
        ret_hist.append(equity / eq_hist[-1] - 1)
        eq_hist.append(equity)
        to_hist.append(traded / equity_pre if equity_pre else 0.0)
        cost_hist.append(cost_t)
        w_hist.append(dict(weights))
        cash_hist.append(cash)
        pos_hist.append(dict(pos))
        px_hist.append(prices)
    return SimResult(list(calendar), eq_hist, ret_hist, to_hist, cost_hist, w_hist, trades, cash_hist, pos_hist, px_hist,
                     cash_rate_daily)
