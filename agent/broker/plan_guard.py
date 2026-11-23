"""Dry-run plan guard for `--submit` (D-169, incident 2026-11-16 midday CARG).

The operating rule is "EXE submits only after a clean dry-run". Before D-169 nothing enforced that the
submit run would send only what the dry-run had shown: both runs recompute the plan from live quotes, so a
lot sitting on the `min_trade_usd` edge can be absent from the dry-run and present minutes later at submit
(16 Nov: CARG trim of 25.02 USD against a 25 USD floor).

Recomputing the plan inside the submit run cannot catch that, because the submit run is itself the
recomputation. The guard therefore compares against the plan the operator actually saw:

* a dry-run with a plan directory saves its plan for (trading date, resolved phase, protocol);
* a submit with a plan directory loads that plan and refuses every new order whose
  (symbol, side, order type) is not in it, or whose quantity exceeds the shown quantity by more than
  `QTY_TOL`. A missing, stale or unclean plan refuses every new order.

Refused orders are reported as blocked and the cycle record is not marked `complete`, so a fresh dry-run
followed by a new submit can still trade the same phase. Kill-switch handling, cancels, sync, reconciliation
and marks are not gated: the guard only filters newly planned orders.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = "alpaca_dry_run_plan/1"
QTY_TOL = 0.10            # submit qty may exceed the shown qty by at most 10% (equity/price drift on sizing)
MAX_AGE_MIN = 45          # a dry-run older than this does not authorise a submit


def _norm(sym: str) -> str:
    return str(sym).replace("/", "").upper()


def plan_path(plan_dir: Path, trading_date: str, phase: str, protocol_id: str) -> Path:
    return Path(plan_dir) / f"{trading_date}_{protocol_id}_{phase}.json"


def _key(o: dict) -> tuple[str, str, str]:
    return (_norm(o["symbol"]), str(o["side"]), str(o.get("order_type") or o.get("type") or "limit"))


def _row(o: dict) -> dict:
    return {"symbol": o["symbol"], "side": o["side"], "order_type": o.get("order_type") or o.get("type") or "limit",
            "qty": float(o["qty"]), "limit_price": o.get("limit_price"), "stop_price": o.get("stop_price"),
            "tier": o.get("tier"), "ref_price": o.get("ref_price")}


def save(plan_dir: Path, *, trading_date: str, phase: str, protocol_id: str, plan: list[dict],
         clean: bool, reasons: list[str], now: datetime) -> Path:
    """Write the dry-run plan (runtime state, gitignored). Overwrites the previous dry-run of the same phase:
    only the latest dry-run the operator read authorises a submit."""
    orders = [_row(o) for o in plan]
    body = {"schema": SCHEMA, "trading_date": trading_date, "phase": phase, "protocol_id": protocol_id,
            "created_at_utc": now.astimezone(timezone.utc).isoformat(timespec="seconds"),
            "clean": bool(clean), "not_clean_reasons": list(reasons), "orders": orders}
    body["sha256"] = hashlib.sha256(json.dumps(orders, sort_keys=True, default=str).encode()).hexdigest()
    p = plan_path(plan_dir, trading_date, phase, protocol_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.part")
    tmp.write_text(json.dumps(body, indent=1, default=str))
    tmp.replace(p)
    return p


def load(plan_dir: Path, *, trading_date: str, phase: str, protocol_id: str, now: datetime,
         max_age_min: int = MAX_AGE_MIN) -> tuple[dict | None, str | None]:
    """Return (plan, None) when a usable plan exists, else (None, reason)."""
    p = plan_path(plan_dir, trading_date, phase, protocol_id)
    if not p.is_file():
        return None, f"no dry-run plan for {trading_date}/{phase} (run --dry-run first)"
    try:
        body = json.loads(p.read_text())
    except (OSError, ValueError) as e:
        return None, f"dry-run plan unreadable: {e}"
    if body.get("schema") != SCHEMA or body.get("trading_date") != trading_date or body.get("phase") != phase \
            or body.get("protocol_id") != protocol_id:
        return None, "dry-run plan does not match this trading date / phase / protocol"
    try:
        at = datetime.fromisoformat(body["created_at_utc"])
    except (KeyError, ValueError):
        return None, "dry-run plan has no valid timestamp"
    age = now.astimezone(timezone.utc) - at
    if age > timedelta(minutes=max_age_min):
        return None, f"dry-run plan is {int(age.total_seconds() // 60)} min old (max {max_age_min})"
    if age < timedelta(minutes=-5):
        return None, "dry-run plan is timestamped in the future"
    if not body.get("clean"):
        return None, "dry-run was not clean: " + "; ".join(body.get("not_clean_reasons") or ["unknown"])
    return body, None


def explain(order: dict, plan: dict | None, used: dict | None = None, qty_tol: float = QTY_TOL) -> str | None:
    """None when `order` is explained by the dry-run plan, else the refusal reason.

    `used` tracks quantity already consumed per key so two submit lots cannot share one shown lot."""
    if plan is None:
        return "no usable dry-run plan"
    k = _key(order)
    shown = sum(float(o["qty"]) for o in plan.get("orders") or [] if _key(o) == k)
    if shown <= 0:
        return f"{order['side']} {order['symbol']} was not in the dry-run plan"
    prior = (used or {}).get(k, 0.0)
    q = float(order["qty"])
    if prior + q > shown * (1 + qty_tol) + 1e-9:
        return f"{order['side']} {q:g} {order['symbol']} exceeds the dry-run qty {shown:g} by more than {qty_tol:.0%}"
    if used is not None:
        used[k] = prior + q
    return None
