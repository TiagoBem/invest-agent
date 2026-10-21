"""Accounting and execution invariants for a SimResult. Returns a list of violations (empty = all hold).

  I1 equity_t == cash_t + sum(units_t * price_t)
  I2 P&L attribution: equity_t - equity_{t-1} == sum(units_{t-1} * (p_t - p_{t-1})) + cash_{t-1} * r - costs_t
     (day 1 uses no prior prices: units_0 = 0)
  I3 costs non-negative and equal to the sum of trade costs per day
  I4 turnover_t == sum(|notional|) / pre-trade equity
  I5 every trade fills strictly after the date it was decided (no same-bar execution)
  I6 returns_t == equity_t / equity_{t-1} - 1"""


def check(res, tol: float = 1e-9) -> list[str]:
    v = []
    n = len(res.equity)
    if not (len(res.cash) == len(res.positions) == n):
        return ["result lacks cash/positions history (simulator too old)"]
    for t in range(n):
        if t == 0:
            continue
        px = res.prices[t]
        mv = sum(res.positions[t][i] * px[i] for i in px)
        if abs(res.cash[t] + mv - res.equity[t]) > tol * max(1, abs(res.equity[t])):
            v.append(f"I1 day {res.dates[t]}: equity != cash + positions")
        prev_px = res.prices[t - 1]
        pnl = sum(res.positions[t - 1][i] * (px[i] - prev_px[i]) for i in px) if prev_px else 0.0
        expected = pnl + res.cash[t - 1] * res.cash_rate_daily - res.costs[t - 1]
        if abs((res.equity[t] - res.equity[t - 1]) - expected) > tol * max(1, abs(res.equity[t])) * 10:
            v.append(f"I2 day {res.dates[t]}: P&L attribution off by {res.equity[t] - res.equity[t - 1] - expected:.3e}")
        if abs(res.returns[t - 1] - (res.equity[t] / res.equity[t - 1] - 1)) > tol:
            v.append(f"I6 day {res.dates[t]}: return inconsistent with equity")
    by_day = {}
    for tr in res.trades:
        by_day.setdefault(tr["date"], []).append(tr)
        if tr["cost"] < 0:
            v.append(f"I3 negative cost on {tr['date']}")
        if tr.get("decided_on") is None or tr["decided_on"] >= tr["date"]:
            v.append(f"I5 trade on {tr['date']} decided on {tr.get('decided_on')} (same-bar or undated)")
    for k in range(1, n):
        d = res.dates[k]
        trs = by_day.get(d, [])
        c = sum(tr["cost"] for tr in trs)
        if abs(c - res.costs[k - 1]) > tol:
            v.append(f"I3 day {d}: costs {res.costs[k - 1]} != sum of trade costs {c}")
        notional = sum(abs(tr["notional"]) for tr in trs)
        # pre-trade equity = cash_{k-1} * (1 + r) + sum(units_{k-1} * p_k)
        px = res.prices[k]
        pre = res.cash[k - 1] * (1 + res.cash_rate_daily) + sum(res.positions[k - 1][i] * px[i] for i in px)
        exp_to = notional / pre if pre else 0.0
        if abs(exp_to - res.turnover[k - 1]) > tol:
            v.append(f"I4 day {d}: turnover {res.turnover[k - 1]} != {exp_to}")
    return v
