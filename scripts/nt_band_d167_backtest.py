#!/usr/bin/env python3
"""D-167 no-transaction-band backtest on cached IEX HIST daily bars only.

Reads the pre-registration in docs/protocols/NT_BAND_D167_PREREGISTRATION.json
and writes docs/protocols/NT_BAND_D167_RESULTS.json. No downloads, no orders.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.broker.cost_model import cost_bps  # noqa: E402
from agent.broker.nt_band import dollar_band, should_skip_cost_te, should_skip_lot  # noqa: E402
from agent.prices import iex_hist  # noqa: E402

PRE = json.loads((ROOT / "docs/protocols/NT_BAND_D167_PREREGISTRATION.json").read_text())
OUT = ROOT / "docs/protocols/NT_BAND_D167_RESULTS.json"

BUYBACKS = [
    "KROS", "RUM", "GRND", "FICO", "COKE", "DBX", "CARG", "MEDP", "IBTA", "MSCI",
    "DOCS", "ADBE", "CART", "MANH", "INTA", "IDXX", "EXEL", "WING", "NVR", "PEGA",
    "YELP", "APP", "TEAM", "DECK", "CHE",
]
PRIMARY_TARGETS = {"SPY": 0.30, "QQQ": 0.30}
SECONDARY_TARGETS = {**PRIMARY_TARGETS, **{s: 0.004 for s in BUYBACKS}}
START_CASH = 100_000.0
MIN_TRADE = 25.0
MAX_ORDER_FRAC = 0.10
BANDS = [0.0, 0.005, 0.01, 0.02]


def load_panel(days, symbols):
    """{day: {symbol: close}} from cached IEX bars. Never fetches."""
    want = set(symbols)
    panel = {}
    missing = {s: [] for s in symbols}
    for d in days:
        bars = iex_hist.load_day(d)
        row = {}
        for s in want:
            b = bars.get(s)
            if b and b.get("close"):
                row[s] = float(b["close"])
            else:
                missing[s].append(d)
        panel[d] = row
    return panel, missing


def _equity(qty, cash, px, last):
    eq = cash
    for s, q in qty.items():
        p = px.get(s, last.get(s))
        if p is not None:
            eq += q * p
    return eq


def _mark_weights(qty, cash, px, last, eq):
    w = {}
    for s, q in qty.items():
        p = px.get(s, last.get(s))
        w[s] = (q * p / eq) if (p is not None and eq) else 0.0
    w["CASH"] = cash / eq if eq else 1.0
    return w


def simulate(days, panel, targets, band, te_cost_frac=None):
    last = {}
    qty = {s: 0.0 for s in targets}
    cash = START_CASH
    t_qty = {s: 0.0 for s in targets}
    t_cash = START_CASH
    entered = set()
    build_complete_on = None
    prev_eq = START_CASH
    prev_teq = START_CASH
    strat_rets, tgt_rets, l1s = [], [], []
    trades = []

    def _need():
        return [s for s in targets if any(d in panel and s in panel[d] for d in days)]

    needed = _need()

    for d in days:
        px = panel[d]
        for s, p in px.items():
            last[s] = p
        eq = _equity(qty, cash, px, last)
        teq = _equity(t_qty, t_cash, px, last)

        # Zero-cost exact-target book, same close.
        if teq > 0:
            for s, w in targets.items():
                if s not in px:
                    continue
                desired = w * teq / px[s]
                t_cash -= (desired - t_qty[s]) * px[s]
                t_qty[s] = desired
        teq_after = _equity(t_qty, t_cash, px, last)

        lots = []
        if eq > 0:
            for s, w in targets.items():
                if s not in px:
                    continue
                ref = px[s]
                cur = qty[s]
                tgt_qty = w * eq / ref
                delta = tgt_qty - cur
                band_usd = dollar_band(
                    protocol_id="002",
                    tier="core" if s in ("SPY", "QQQ") else "dev_supported",
                    target_weight=w, current_qty=cur, equity=eq,
                    min_trade_usd=MIN_TRADE, core_rebalance_band=band,
                )
                if should_skip_lot(target_weight=w, delta_qty=delta, ref_price=ref, band_usd=band_usd):
                    continue
                if w == 0 and cur <= 1e-9:
                    continue
                side = "buy" if delta > 0 else "sell"
                q = abs(delta) if w > 0 else cur
                q = math.floor(q * 1e6) / 1e6
                if q <= 0:
                    continue
                notional = q * ref
                if side == "buy":
                    cap = MAX_ORDER_FRAC * eq
                    if notional > cap + 1e-9:
                        q = math.floor((cap / ref) * 1e6) / 1e6
                        notional = q * ref
                        if q <= 0:
                            continue
                bps = cost_bps(s, price=ref)
                cost = notional * bps / 1e4
                drift = abs((cur * ref / eq) - w)
                if should_skip_cost_te(modelled_cost_usd=cost, equity=eq, weight_drift=drift,
                                       te_cost_frac=te_cost_frac):
                    continue
                lots.append({"symbol": s, "side": side, "qty": q, "price": ref,
                             "notional": notional, "cost": cost, "bps": bps, "day": d})
        lots.sort(key=lambda x: x["side"] != "sell")

        for lot in lots:
            s, side, q, ref, notional, cost = (
                lot["symbol"], lot["side"], lot["qty"], lot["price"], lot["notional"], lot["cost"])
            still_building = not (set(needed) <= entered)
            if side == "sell":
                q = min(q, qty[s])
                notional = q * ref
                cost = notional * lot["bps"] / 1e4
                cash += notional - cost
                qty[s] -= q
            else:
                # cost is paid from cash on top of the notional
                afford = cash
                need = notional + cost
                if need > afford + 1e-9:
                    scale = afford / need if need else 0.0
                    q = math.floor(q * scale * 1e6) / 1e6
                    if q <= 0:
                        continue
                    notional = q * ref
                    cost = notional * lot["bps"] / 1e4
                    if notional + cost > cash + 1e-9:
                        continue
                cash -= notional + cost
                qty[s] += q
                entered.add(s)
            lot["qty"], lot["notional"], lot["cost"] = q, notional, cost
            # Build lasts until every targeted name has been entered at least once,
            # including the lot that completes that set (pre-reg metrics.split).
            lot["build"] = still_building
            trades.append(lot)

        if build_complete_on is None and set(needed) <= entered:
            build_complete_on = d

        eq_after = _equity(qty, cash, px, last)
        wts = _mark_weights(qty, cash, px, last, eq_after)
        cash_tgt = 1.0 - sum(targets.values())
        l1 = abs(wts.get("CASH", 0.0) - cash_tgt)
        for s, w in targets.items():
            l1 += abs(wts.get(s, 0.0) - w)
        l1s.append(l1)
        if prev_eq > 0:
            strat_rets.append(eq_after / prev_eq - 1.0)
        if prev_teq > 0:
            tgt_rets.append(teq_after / prev_teq - 1.0)
        prev_eq, prev_teq = eq_after, teq_after

    def _rmse(a, b):
        n = min(len(a), len(b))
        if n == 0:
            return None
        return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(n)) / n)

    rebalance = [t for t in trades if not t["build"]]
    build = [t for t in trades if t["build"]]
    end_eq = prev_eq
    # Gross: replay marks without deducting costs (add costs back onto end equity).
    gross_eq = end_eq + sum(t["cost"] for t in trades)
    return {
        "band": band,
        "te_cost_frac": te_cost_frac,
        "n_sessions": len(days),
        "start": days[0] if days else None,
        "end": days[-1] if days else None,
        "build_complete_on": build_complete_on,
        "n_trades": len(trades),
        "n_build_trades": len(build),
        "n_rebalance_trades": len(rebalance),
        "modelled_cost_usd": round(sum(t["cost"] for t in trades), 6),
        "rebalance_cost_usd": round(sum(t["cost"] for t in rebalance), 6),
        "turnover_usd": round(sum(t["notional"] for t in trades), 6),
        "rebalance_turnover_usd": round(sum(t["notional"] for t in rebalance), 6),
        "end_equity": round(end_eq, 6),
        "net_return": round(end_eq / START_CASH - 1.0, 10),
        "gross_return": round(gross_eq / START_CASH - 1.0, 10),
        "mean_l1_weight_deviation": round(sum(l1s) / len(l1s), 10) if l1s else None,
        "te_rmse": round(_rmse(strat_rets, tgt_rets), 10) if strat_rets else None,
    }


def clearly_better(cand, control):
    """Promotion rule from the pre-registration (primary window only)."""
    if cand["net_return"] < control["net_return"] - 0.0005:
        return False, "net_return more than 5 bp below control"
    if cand["te_rmse"] is None or control["te_rmse"] is None:
        return False, "missing te_rmse"
    if cand["te_rmse"] > control["te_rmse"] + 0.0005:
        return False, "te_rmse more than 5 bp above control"
    if cand["mean_l1_weight_deviation"] > 1.5 * control["mean_l1_weight_deviation"]:
        return False, "mean_l1_weight_deviation > 1.5x control"
    if cand["modelled_cost_usd"] > control["modelled_cost_usd"] * 0.80:
        return False, "modelled cost not at least 20% below control"
    return True, "clearly better"


def pick_winner(rows):
    control = next(r for r in rows if r["band"] == 0.0 and r["te_cost_frac"] is None)
    verdicts = []
    winners = []
    for r in rows:
        if r is control:
            verdicts.append({**{k: r[k] for k in ("band", "te_cost_frac")}, "role": "control",
                             "clearly_better": False, "reason": "control"})
            continue
        ok, reason = clearly_better(r, control)
        verdicts.append({**{k: r[k] for k in ("band", "te_cost_frac")}, "role": "candidate",
                         "clearly_better": ok, "reason": reason})
        if ok:
            winners.append(r)
    if not winners:
        return 0.0, "keep band 0 (OFF): no candidate is clearly better", verdicts
    winners.sort(key=lambda r: (-r["net_return"], r["band"]))
    w = winners[0]
    return w["band"], f"promote band {w['band']}", verdicts


def main():
    cached = iex_hist.cached_days()
    primary_days = [d for d in cached if "2026-07-31" <= d <= "2026-11-09"]
    secondary_days = [d for d in cached if "2026-10-28" <= d <= "2026-11-09"]
    if len(primary_days) < 20:
        doc = {"status": "stopped", "reason": "not enough cached daily IEX bars in the primary window",
               "primary_days": primary_days, "preregistration": PRE["id"]}
        OUT.write_text(json.dumps(doc, indent=2) + "\n")
        print(json.dumps(doc, indent=2))
        return 2

    prim_panel, prim_miss = load_panel(primary_days, list(PRIMARY_TARGETS))
    sec_panel, sec_miss = load_panel(secondary_days, list(SECONDARY_TARGETS))

    def _cov(days, panel, symbols):
        return {s: sum(1 for d in days if s in panel[d]) for s in symbols}

    primary_rows = [simulate(primary_days, prim_panel, PRIMARY_TARGETS, b) for b in BANDS]
    # Diagnostic only (not in the promotion grid): band 0 + cost-vs-TE gate.
    primary_diag = simulate(primary_days, prim_panel, PRIMARY_TARGETS, 0.0, te_cost_frac=1.0)
    recommended, rec_reason, verdicts = pick_winner(primary_rows)

    secondary_rows = [simulate(secondary_days, sec_panel, SECONDARY_TARGETS, b) for b in BANDS]

    doc = {
        "id": "NT-BAND-D167-RESULTS",
        "preregistration": PRE["id"],
        "registered_utc": PRE["registered_utc"],
        "source": "IEX HIST cached daily close; no new downloads",
        "primary": {
            "window": [primary_days[0], primary_days[-1]],
            "n_sessions": len(primary_days),
            "universe": PRIMARY_TARGETS,
            "coverage": _cov(primary_days, prim_panel, PRIMARY_TARGETS),
            "missing": {s: v for s, v in prim_miss.items() if v},
            "rows": primary_rows,
            "cost_te_diagnostic": primary_diag,
            "verdicts": verdicts,
        },
        "secondary": {
            "window": [secondary_days[0], secondary_days[-1]] if secondary_days else None,
            "n_sessions": len(secondary_days),
            "universe_n": len(SECONDARY_TARGETS),
            "coverage": _cov(secondary_days, sec_panel, SECONDARY_TARGETS),
            "missing": {s: v for s, v in sec_miss.items() if v},
            "rows": secondary_rows,
            "note": "Descriptive only; cannot promote or veto by itself.",
        },
        "recommendation": {
            "live_band": recommended,
            "reason": rec_reason,
            "enable_live": False,
        },
    }
    OUT.write_text(json.dumps(doc, indent=2) + "\n")
    print(json.dumps({
        "primary_window": doc["primary"]["window"],
        "n_sessions": doc["primary"]["n_sessions"],
        "rows": [{k: r[k] for k in ("band", "n_rebalance_trades", "n_trades", "modelled_cost_usd",
                                    "net_return", "gross_return", "mean_l1_weight_deviation", "te_rmse")}
                 for r in primary_rows],
        "diagnostic": {k: primary_diag[k] for k in ("n_rebalance_trades", "modelled_cost_usd", "net_return", "te_rmse")},
        "secondary_rows": [{k: r[k] for k in ("band", "n_rebalance_trades", "n_trades", "modelled_cost_usd",
                                              "net_return", "mean_l1_weight_deviation", "te_rmse")}
                           for r in secondary_rows],
        "recommendation": doc["recommendation"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
