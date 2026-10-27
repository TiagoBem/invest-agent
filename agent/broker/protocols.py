"""Per-protocol limits and the ALPACA-PAPER-002 tactical-order gate (D-113, D-114).

Protocol 001 is the frozen basket subset. Protocol 002 is aggressive growth.
Neither path has a live-trading host.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..debate.m0 import sizing_probability
from ..paper import sizing as SZ
from . import risk

REPO = Path(__file__).resolve().parents[2]
PROTOCOL_FILES = {
    "001": REPO / "docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md",
    "002": REPO / "docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md",
}
CORE_WEIGHTS = (("SPY", 0.30), ("QQQ", 0.30))
BUYBACK_WEIGHT = 0.10
MAX_BET = 0.05


def protocol_path(protocol_id: str) -> Path:
    try:
        return PROTOCOL_FILES[protocol_id]
    except KeyError:
        raise KeyError(f"unknown protocol {protocol_id!r}") from None


def limits_for(protocol_id: str) -> risk.Limits:
    """001 returns the shared LIMITS object. 002 returns a new Limits with the extra brakes."""
    if protocol_id != "002":
        return risk.LIMITS
    caps = dict(SZ.CAPS)
    caps.update(core=0.40, tactical=MAX_BET, dev_supported=BUYBACK_WEIGHT)
    return risk.Limits(
        caps=caps,
        max_bet_frac=MAX_BET,
        max_risk_per_bet=0.005,
        tactical_total=0.30,
        core_total=0.60,
        day_brake_dd=-0.03,
        week_brake_dd=-0.08,
        loss_streak_postmortem=5,
    )


def load_orders_intent(path: Path) -> tuple[list, str | None]:
    """Return (orders, error). A missing file is not an error: the tactical sleeve stays empty."""
    if not path.is_file():
        return [], None
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        return [], f"orders_intent.json is not valid JSON ({e}); tactical sleeve empty"
    if not isinstance(data, dict):
        return [], "orders_intent.json must be an object; tactical sleeve empty"
    if data.get("verdict") not in ("approved", "aprova"):
        return [], "orders_intent verdict is not approved; tactical sleeve empty"
    if data.get("rsk_ok") is not True:
        return [], "orders_intent rsk_ok is not true; tactical sleeve empty"
    orders = data.get("orders") or []
    if not isinstance(orders, list):
        return [], "orders_intent orders must be a list; tactical sleeve empty"
    return orders, None


def size_tactical(order: dict) -> tuple[dict | None, str | None]:
    """Validate one tactical bet and apply the M0 anti-escalation scale. Never calls a model."""
    if not isinstance(order, dict):
        return None, "tactical order must be an object"
    if order.get("day_trade") is not True:
        return None, "tactical sleeve is day-trading only"
    if order.get("exit", "stop_limit") != "stop_limit":
        return None, "tactical exits must be stop-limit"
    if order.get("side", "buy") != "buy":
        return None, "orders_intent rows are buys; the protocol places the exit"
    try:
        pre = float(order["pre_debate_p"])
        post = float(order["post_debate_p"])
        weight = float(order["weight"])
        stop = float(order["stop_price"])
        symbol = str(order["symbol"]).strip()
    except (KeyError, TypeError, ValueError):
        return None, "tactical order missing symbol, weight, stop_price, or probabilities"
    if not symbol:
        return None, "tactical order missing symbol"
    evidence = order.get("new_evidence") or []
    if not isinstance(evidence, list):
        return None, "new_evidence must be a list"
    gate = sizing_probability(pre, post, order.get("change_reason") or "", evidence)
    if not gate["ok"]:
        return None, "; ".join(gate["reasons"])
    sized = weight
    if gate["anti_escalation"]:
        sized = 0.0 if post <= 0 else weight * (gate["sizing_p"] / post)
    if sized < 0 or sized > MAX_BET + 1e-12:
        return None, "tactical weight must be between 0 and 5%"
    if sized <= 0:
        return None, "tactical weight scales to 0"
    return {
        "symbol": symbol,
        "weight": sized,
        "stop_price": stop,
        "thesis_id": order.get("thesis_id") or "DAC",
        "pre_debate_p": pre,
        "post_debate_p": post,
        "sizing_p": gate["sizing_p"],
        "anti_escalation": gate["anti_escalation"],
        "change_reason": (order.get("change_reason") or "").strip(),
        "new_evidence": [str(x) for x in evidence if str(x).strip()],
        "tier": "tactical",
        "day_trade": True,
        "signal_ref": {"source": "orders_intent", "thesis_id": order.get("thesis_id")},
    }, None
