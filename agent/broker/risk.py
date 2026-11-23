"""Pre-trade risk gate for ALPACA-PAPER-001 (D-093/D-096 sizing doctrine + D-100 §4.4 hard caps, D-101).
Every order must pass every check; a failed check drops the order (recorded) — it is never resized silently."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ..paper import sizing as SZ
from .guard import order_fingerprint, pass_valid

FRESH_PRICE_MAX = timedelta(minutes=15)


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
    core_rebalance_band: float = 0.0                                # D-167: |weight drift| for 002 core/buyback; 0 = OFF
    open_buffer_min: int = 15
    close_buffer_min: int = 15
    # Protocol 002 only. None keeps the 001 gate unchanged.
    max_bet_frac: float | None = None
    max_risk_per_bet: float | None = None
    tactical_total: float | None = None
    core_total: float | None = None
    day_brake_dd: float | None = None
    week_brake_dd: float | None = None
    loss_streak_postmortem: int | None = None
    # Sum of max losses at the stops of today's entries (win or lose). None: do not enforce.
    max_daily_loss_usd: float | None = None

    def as_dict(self):
        return dict(self.__dict__)


LIMITS = Limits()


def drawdown(equity: float, peak: float) -> float:
    return equity / peak - 1 if peak > 0 else 0.0


def _parse_time(stamp: str) -> datetime:
    return datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))


def is_exit(order: dict, ctx: dict) -> bool:
    """An exit only reduces a quantity already held. A sell that would go short is not an exit."""
    if order.get("side") != "sell":
        return False
    held = float(ctx.get("held_qty") or 0) - float(ctx.get("pending_sell_qty") or 0)
    return float(order.get("qty") or 0) <= held + 1e-9


def entry_for_risk(order: dict, now: datetime | None) -> tuple[float | None, str | None]:
    """Price the loss is measured from.

    When a fresh quote is supplied it must be under 15 minutes old. Risk uses the
    higher of the plan entry and that quote, so a plan written earlier cannot
    understate the loss after the price has risen. A stale quote is refused.
    Returns (price, note). price is None when risk math is refused; note is None
    when the caller should keep the reference price it already has.
    """
    fresh = order.get("fresh_price")
    if fresh is None and not order.get("require_fresh_price"):
        return None, None
    stamp = order.get("fresh_price_at") or order.get("price_as_of")
    if fresh is None or not stamp:
        return None, "stale price: refused for risk math (no fresh quote under 15 minutes)"
    try:
        ts = _parse_time(stamp)
    except ValueError:
        return None, "stale price: fresh quote timestamp is not ISO-8601"
    if ts.tzinfo is None:
        return None, "stale price: fresh quote timestamp has no timezone"
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        return None, "stale price: clock has no timezone"
    age = now - ts
    if age > FRESH_PRICE_MAX or age < timedelta(0):
        return None, "stale price: fresh quote older than 15 minutes; refused for risk math"
    fresh_px = float(fresh)
    plan = order.get("plan_entry", order.get("entry"))
    if plan is None:
        plan = order.get("ref_price")
    if plan is None:
        return fresh_px, "fresh price"
    return max(float(plan), fresh_px), "higher of plan entry and fresh price"


def loss_at_stop(qty: float, entry: float, stop: float) -> float:
    """Max loss if the stop fills. Counted in full for the day, whether the trade wins or loses."""
    return float(qty) * max(0.0, float(entry) - float(stop))


def check_order(o: dict, ctx: dict, L: Limits = LIMITS, now: datetime | None = None) -> list[str]:
    """Blocking violations only. Exits turn day-limit failures into warnings."""
    return assess_order(o, ctx, L, now=now)["violations"]


def assess_order(o: dict, ctx: dict, L: Limits = LIMITS, now: datetime | None = None) -> dict:
    """o: {symbol, side, qty, limit_price, ref_price, tier}; ctx as in check_order.

    Returns violations, warnings, the order fingerprint, and the max loss at the stop.
    Day limits (order count, turnover, daily stop-loss budget) do not block an exit.
    """
    v: list[str] = []
    w: list[str] = []
    sink = ctx.get("warnings")

    def warn(msg: str) -> None:
        w.append(msg)
        if isinstance(sink, list):
            sink.append(msg)

    eq = ctx["equity"]
    notional = o["qty"] * o["limit_price"]
    exit_order = is_exit(o, ctx)
    if ctx.get("killed"):
        v.append(f"kill switch active: {ctx['killed']}")
    order_type = o.get("type", o.get("order_type", "limit"))
    if order_type not in ("limit", "stop_limit"):
        v.append("only limit or stop-limit orders allowed")
    if order_type == "stop_limit" and o["side"] != "sell":
        v.append("stop-limit is an exit only")
    if o["symbol"] not in ctx["allow_list"]:
        v.append("symbol not in the report-v3 allow-list")
    if o["qty"] <= 0 or o["limit_price"] <= 0:
        v.append("non-positive qty/price")
    if ctx["orders_today"] + 1 > L.max_orders_day:
        msg = f"daily order cap {L.max_orders_day} reached"
        if exit_order:
            warn("warning: " + msg + " (exit not blocked)")
        else:
            v.append(msg)
    if ctx["turnover_today"] + notional > L.max_turnover_day * eq + 1e-6:
        msg = f"daily turnover cap {L.max_turnover_day:.0%} exceeded"
        if exit_order:
            warn("warning: " + msg + " (exit not blocked)")
        else:
            v.append(msg)
    if notional > L.max_order_frac * eq + 1e-6:
        msg = f"single order > {L.max_order_frac:.0%} of equity"
        if exit_order:
            warn("warning: " + msg + " (exit not blocked)")
        else:
            v.append(msg)
    ref = o["ref_price"]
    measured, measure_note = entry_for_risk(o, now)
    if measure_note and measured is None:
        v.append(measure_note)
    risk_ref = measured if measured is not None else ref
    stop = o.get("stop_price")
    stale = measure_note is not None and measured is None
    max_loss = None
    if o["side"] == "buy" and stop and not stale and float(stop) > 0 and float(stop) < float(risk_ref):
        max_loss = loss_at_stop(o["qty"], risk_ref, stop)
    if o["side"] == "buy" and not exit_order:
        limit_usd = L.max_daily_loss_usd if L.max_daily_loss_usd is not None else ctx.get("max_daily_loss_usd")
        used = float(ctx.get("daily_loss_used") or 0)
        if max_loss is not None and limit_usd is not None and used + max_loss > float(limit_usd) + 1e-9:
            v.append(f"daily risk budget {used + max_loss:.2f} > {float(limit_usd):.2f} "
                     "(sum of max losses at stops)")
    if o["side"] == "buy":
        if order_type == "limit" and o["limit_price"] > ref * (1 + L.limit_band) + 1e-9:
            v.append("buy limit above reference +0.5%")
        if ctx["dd"] <= L.brake_dd:
            v.append("drawdown brake (-20%): new buys blocked")
        if L.day_brake_dd is not None and ctx.get("day_dd", 0.0) <= L.day_brake_dd:
            v.append(f"day brake ({L.day_brake_dd:.0%}): new buys blocked")
        if L.week_brake_dd is not None and ctx.get("week_dd", 0.0) <= L.week_brake_dd:
            v.append(f"week brake ({L.week_brake_dd:.0%}): new buys blocked")
        if L.loss_streak_postmortem and ctx.get("loss_streak", 0) >= L.loss_streak_postmortem:
            v.append(f"{L.loss_streak_postmortem} losses: postmortem required before new buys")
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
        if o["tier"] == "tactical" and L.tactical_total is not None and ctx.get("tactical_after", 0) > L.tactical_total * 1.02 + 1e-9:
            v.append(f"tactical sleeve cap {L.tactical_total:.0%} exceeded")
        if o["tier"] == "core" and L.core_total is not None and ctx.get("core_after", 0) > L.core_total * 1.02 + 1e-9:
            v.append(f"core sleeve cap {L.core_total:.0%} exceeded")
        if o["tier"] == "tactical" and L.max_bet_frac is not None and notional > L.max_bet_frac * eq + 1e-6:
            v.append(f"tactical bet > {L.max_bet_frac:.0%} of equity")
        if o["tier"] == "tactical" and L.max_risk_per_bet is not None:
            # Stop must sit below the live executable entry. Prefer the fresh ask when the cycle
            # attached one (quote_for_risk); otherwise the plan reference. Do not use max(plan, fresh)
            # here: a gap-down ask below the stop must void the bet (RSK entry gate).
            if not stop or float(stop) <= 0:
                v.append("tactical buy needs a stop below the reference (stop-limit exit)")
            else:
                if o.get("fresh_price") is not None and not stale:
                    entry_for_stop = float(o["fresh_price"])
                else:
                    entry_for_stop = float(risk_ref)
                if float(stop) >= entry_for_stop - 1e-12:
                    v.append(f"tactical stop {float(stop):.4g} not below entry {entry_for_stop:.4g} "
                             f"(stop-limit exit; void if live <= stop)")
                else:
                    # max-loss / risk-frac still use risk_ref (higher of plan and fresh when wired)
                    risk_frac = ((float(risk_ref) - float(stop)) / float(risk_ref)) * (notional / eq)
                    if risk_frac > L.max_risk_per_bet + 1e-12:
                        v.append(f"risk per bet {risk_frac:.3%} > {L.max_risk_per_bet:.1%}")
    else:
        if order_type != "stop_limit" and o["limit_price"] < ref * (1 - L.limit_band) - 1e-9:
            v.append("sell limit below reference -0.5%")
        if order_type == "stop_limit":
            stop_px = o.get("stop_price") or 0
            if stop_px <= 0 or o["limit_price"] > stop_px + 1e-9:
                v.append("stop-limit sell needs limit_price at or below stop_price")
        if not L.allow_short and o["qty"] > ctx["held_qty"] - ctx["pending_sell_qty"] + 1e-9:
            v.append("sell exceeds held quantity (no shorting in v1)")
        if o["symbol"] in ctx.get("bought_today", set()) and order_type != "stop_limit" and not o.get("session_close"):
            v.append("no same-day round trip (PDT hygiene)")
    fp = order_fingerprint(o)
    return {"violations": v, "warnings": w, "fingerprint": fp, "max_loss_usd": max_loss,
            "entry_used": risk_ref if measured is not None else None, "entry_note": measure_note,
            "exit": exit_order, "verdict": "BLOCK" if v else "PASS"}


def _copy_ctx(ctx: dict) -> dict:
    out = dict(ctx)
    if isinstance(out.get("bought_today"), set):
        out["bought_today"] = set(out["bought_today"])
    if isinstance(out.get("allow_list"), set):
        out["allow_list"] = set(out["allow_list"])
    return out


def check_batch(orders: list, ctx: dict, L: Limits = LIMITS, now: datetime | None = None,
                trading_date: str | None = None) -> list[dict]:
    """Check orders in file order, as if each PASS had filled.

    A batch that is legal order by order and illegal together is blocked on the
    later order. The daily risk budget adds the full stop loss of every accepted
    entry, including one that would have won.
    """
    ctx = _copy_ctx(ctx)
    positions = dict(ctx.get("positions") or {})
    use_positions = "positions" in ctx
    seen_entries: set[tuple] = set()
    results = []
    for o in orders:
        local = _copy_ctx(ctx)
        sym = o["symbol"]
        if use_positions:
            local["held_qty"] = float(positions.get(sym, 0))
        assessed = assess_order(o, local, L, now=now)
        if o.get("side") == "buy" and (sym, "buy") in seen_entries and not assessed["violations"]:
            assessed["violations"] = list(assessed["violations"]) + ["duplicate entry in this batch"]
            assessed["verdict"] = "BLOCK"
        if trading_date and assessed["verdict"] == "PASS":
            rec = {"verdict": "PASS", "trading_date": trading_date, "fingerprint": assessed["fingerprint"]}
            if not pass_valid(rec, o, trading_date):
                assessed["violations"] = list(assessed["violations"]) + ["risk pass does not match this order"]
                assessed["verdict"] = "BLOCK"
            else:
                assessed["pass_record"] = rec
        results.append(assessed)
        if assessed["verdict"] != "PASS":
            continue
        notional = o["qty"] * o["limit_price"]
        if o["side"] == "buy":
            seen_entries.add((sym, "buy"))
            ctx["cash_free"] = ctx.get("cash_free", 0) - notional
            ctx["gross_committed"] = ctx.get("gross_committed", 0) + notional
            ctx["orders_today"] = ctx.get("orders_today", 0) + 1
            ctx["turnover_today"] = ctx.get("turnover_today", 0) + notional
            positions[sym] = float(positions.get(sym, 0)) + float(o["qty"])
            if assessed.get("max_loss_usd"):
                ctx["daily_loss_used"] = float(ctx.get("daily_loss_used") or 0) + assessed["max_loss_usd"]
        else:
            positions[sym] = float(positions.get(sym, local.get("held_qty") or 0)) - float(o["qty"])
            ctx["cash_free"] = ctx.get("cash_free", 0) + notional
        if use_positions:
            ctx["positions"] = positions
    return results
