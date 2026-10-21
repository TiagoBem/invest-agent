"""Pre-trade risk gate for ALPACA-PAPER-001 (D-093/D-096 sizing doctrine + D-100 §4.4 hard caps, D-101).
Every order must pass every check; a failed check drops the order (recorded) — it is never resized silently."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..paper import sizing as SZ


@dataclass(frozen=True)
class Limits:
    caps: dict = field(default_factory=lambda: dict(SZ.CAPS))     # validated 0.20, dev_supported 0.05, exploratory 0.03
    exploratory_total: float = SZ.EXPLORATORY_TOTAL                 # 0.15
    brake_dd: float = SZ.BRAKE_DD                                   # -0.20: halve, no new entries
    stop_dd: float = SZ.STOP_DD                                     # -0.30: flatten + kill
    max_gross: float = 1.00                                         # no leverage, even though Alpaca multiplier = 4
    max_order_frac: float = 0.10                                    # single order <= 10% equity
    max_orders_day: int = 30
    max_turnover_day: float = 0.50
    limit_band: float = 0.005                                       # limit within +-0.5% of the reference price
    allow_short: bool = False
    rebalance_band: float = 0.25                                    # trade only if |delta| >= 25% of target value ...
    min_trade_usd: float = 25.0                                     # ... and >= 25 USD
    open_buffer_min: int = 15
    close_buffer_min: int = 15

    def as_dict(self):
        return dict(self.__dict__)


LIMITS = Limits()


def drawdown(equity: float, peak: float) -> float:
    return equity / peak - 1 if peak > 0 else 0.0


def check_order(o: dict, ctx: dict, L: Limits = LIMITS) -> list[str]:
    """o: {symbol, side, qty, limit_price, ref_price, tier}; ctx: {equity, cash_free, gross_committed, held_qty,
    pending_sell_qty, orders_today, turnover_today, allow_list, dd, killed, bought_today:set}. Returns violations."""
    v = []
    eq = ctx["equity"]
    notional = o["qty"] * o["limit_price"]
    if ctx.get("killed"):
        v.append(f"kill switch active: {ctx['killed']}")
    if o.get("type", "limit") != "limit":
        v.append("only limit orders allowed")
    if o["symbol"] not in ctx["allow_list"]:
        v.append("symbol not in the report-v3 allow-list")
    if o["qty"] <= 0 or o["limit_price"] <= 0:
        v.append("non-positive qty/price")
    if ctx["orders_today"] + 1 > L.max_orders_day:
        v.append(f"daily order cap {L.max_orders_day} reached")
    if ctx["turnover_today"] + notional > L.max_turnover_day * eq + 1e-6:
        v.append(f"daily turnover cap {L.max_turnover_day:.0%} exceeded")
    if notional > L.max_order_frac * eq + 1e-6:
        v.append(f"single order > {L.max_order_frac:.0%} of equity")
    ref = o["ref_price"]
    if o["side"] == "buy":
        if o["limit_price"] > ref * (1 + L.limit_band) + 1e-9:
            v.append("buy limit above reference +0.5%")
        if ctx["dd"] <= L.brake_dd:
            v.append("drawdown brake (-20%): new buys blocked")
        if ctx["gross_committed"] + notional > L.max_gross * eq + 1e-6:
            v.append("gross exposure would exceed 100% of equity (no leverage)")
        if notional > ctx["cash_free"] + 1e-6:
            v.append("not enough free cash (no margin)")
        cap = L.caps.get(o["tier"])
        if cap is None:
            v.append(f"unknown tier {o['tier']!r}")
        elif o.get("tier_weight_after", 0) > cap * 1.02 + 1e-9:
            v.append(f"tier cap {cap:.0%} exceeded")
        if o["tier"] == "exploratory" and ctx.get("exploratory_after", 0) > L.exploratory_total * 1.02 + 1e-9:
            v.append(f"exploratory total cap {L.exploratory_total:.0%} exceeded")
    else:
        if o["limit_price"] < ref * (1 - L.limit_band) - 1e-9:
            v.append("sell limit below reference -0.5%")
        if not L.allow_short and o["qty"] > ctx["held_qty"] - ctx["pending_sell_qty"] + 1e-9:
            v.append("sell exceeds held quantity (no shorting in v1)")
        if o["symbol"] in ctx.get("bought_today", set()):
            v.append("no same-day round trip (PDT hygiene)")
    return v
