"""JSON contracts for DAC role outputs (D-127).

Free text is rejected. The validator is the gate; the files under debate/schema/
are the published contract. No language model sits in this module.
"""
from __future__ import annotations

import json
import re

from .printed import print_jui, print_rsk

_ABSTAIN = re.compile(r"^(no_capital_under_brakes:\S+|hold_thesis:\S+)$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_LENSES = ("correct", "current", "source_real")
_TRANSCRIPT = ("transcript", "qnt_chat", "mac_chat", "chat", "messages")


class SchemaError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def parse_role_json(text: str) -> dict:
    """Reject prose. Only a JSON object is a role artifact."""
    raw = (text or "").strip()
    if not raw.startswith("{"):
        raise SchemaError(["free text is not a JSON object; retry with the schema"])
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SchemaError([f"invalid JSON: {exc}"]) from exc
    if not isinstance(doc, dict):
        raise SchemaError(["JSON value must be an object"])
    return doc


def _num(doc: dict, key: str, errors: list[str], *, lo=None, hi=None) -> None:
    if key not in doc:
        errors.append(f"missing {key}")
        return
    try:
        value = float(doc[key])
    except (TypeError, ValueError):
        errors.append(f"{key} must be a number")
        return
    if lo is not None and value < lo or hi is not None and value > hi:
        errors.append(f"{key} out of range")


def _str(doc: dict, key: str, errors: list[str]) -> None:
    if not isinstance(doc.get(key), str) or not doc.get(key, "").strip():
        errors.append(f"{key} must be a non-empty string")



def validate_pitch_levels(doc: dict, errors: list[str], *, required: bool) -> None:
    """D-160 stock-pitch levels: target {price, horizon}, invalidation price, catalysts, key_risks.

    Tournament seal requires them on every trade thesis. Legacy live 10_tese_* files stay readable:
    when required=False, a partial pitch is rejected but a fully absent pitch is allowed.
    """
    target = doc.get("target")
    inv = doc.get("invalidation")
    cats = doc.get("catalysts")
    risks = doc.get("key_risks")
    present = any(x is not None for x in (target, inv, cats, risks))
    if not required and not present:
        return
    if not isinstance(target, dict):
        errors.append("target must be an object {price, horizon}")
    else:
        try:
            price = float(target["price"])
            if price <= 0:
                errors.append("target.price must be > 0")
        except (KeyError, TypeError, ValueError):
            errors.append("target.price must be a number > 0")
        if not isinstance(target.get("horizon"), str) or not target.get("horizon", "").strip():
            errors.append("target.horizon must be a non-empty string")
    try:
        inv_f = float(inv)
        if inv_f <= 0:
            errors.append("invalidation must be > 0")
    except (TypeError, ValueError):
        errors.append("invalidation must be a number > 0")
        inv_f = None
    if not isinstance(cats, list) or not cats or not all(isinstance(x, str) and x.strip() for x in cats):
        errors.append("catalysts must be a non-empty list of short strings")
    if not isinstance(risks, list) or not risks or not all(isinstance(x, str) and x.strip() for x in risks):
        errors.append("key_risks must be a non-empty list of short strings")
    direction = doc.get("direction")
    if inv_f is not None and isinstance(target, dict):
        try:
            tp = float(target["price"])
        except (KeyError, TypeError, ValueError):
            tp = None
        if tp is not None:
            if direction == "long" and not (tp > inv_f):
                errors.append("long thesis: target.price must be above invalidation")
            if direction == "short" and not (tp < inv_f):
                errors.append("short thesis: target.price must be below invalidation")


def validate_thesis(doc: dict) -> dict:
    errors: list[str] = []
    if doc.get("role") not in ("QNT", "MAC"):
        errors.append("role must be QNT or MAC")
    _str(doc, "thesis_id", errors)
    _str(doc, "symbol", errors)
    _str(doc, "mechanism", errors)
    _str(doc, "horizon", errors)
    _str(doc, "refutation", errors)
    _str(doc, "exit", errors)
    _num(doc, "pre_debate_p", errors, lo=0, hi=1)
    _num(doc, "baseline", errors, lo=0, hi=1)
    evidence = doc.get("evidence_ids")
    if not isinstance(evidence, list) or not evidence or not all(isinstance(x, str) and x for x in evidence):
        errors.append("evidence_ids must be a non-empty list of strings")
    abstain = bool(doc.get("abstain"))
    if abstain:
        if not _ABSTAIN.match(str(doc.get("abstain_reason") or "")):
            errors.append("abstain_reason must be no_capital_under_brakes:<brake> or hold_thesis:<id>")
    elif doc.get("direction") not in ("long", "short"):
        errors.append("direction must be long or short unless abstaining under the two allowed reasons")
    else:
        # D-160: shape-check when present; tournament path enforces required=True
        validate_pitch_levels(doc, errors, required=False)
    if errors:
        raise SchemaError(errors)
    return doc


def _lens(block, name: str, errors: list[str]) -> None:
    if not isinstance(block, dict):
        errors.append(f"lenses.{name} must be an object")
        return
    if not isinstance(block.get("material"), bool):
        errors.append(f"lenses.{name}.material must be a boolean")
    _str(block, "note", errors)


def validate_critique(doc: dict) -> dict:
    errors: list[str] = []
    if doc.get("role") != "ADV":
        errors.append("role must be ADV")
    if doc.get("fresh_context") is not True:
        errors.append("fresh_context must be true")
    _str(doc, "thesis_id", errors)
    _str(doc, "objection", errors)
    lenses = doc.get("lenses")
    if not isinstance(lenses, dict):
        errors.append("lenses must be an object")
    else:
        for name in _LENSES:
            _lens(lenses.get(name), name, errors)
    for key in doc:
        if key in _TRANSCRIPT or "transcript" in key or key.endswith("_chat"):
            errors.append(f"critique carries a transcript field {key}")
    if errors:
        raise SchemaError(errors)
    return doc


def lens_majority_material(doc: dict) -> bool:
    """True when at least two of the three skeptic lenses call the objection material."""
    lenses = doc.get("lenses") or {}
    n = 0
    for name in _LENSES:
        block = lenses.get(name) or {}
        if isinstance(block, dict) and block.get("material") is True:
            n += 1
    return n >= 2


def validate_rsk(doc: dict) -> dict:
    errors: list[str] = []
    if doc.get("role") != "RSK":
        errors.append("role must be RSK")
    _str(doc, "thesis_id", errors)
    if not isinstance(doc.get("veto"), bool):
        errors.append("veto must be a boolean")
    _num(doc, "qty", errors, lo=0)
    _num(doc, "stop_price", errors, lo=0)
    _num(doc, "max_loss_usd", errors, lo=0)
    _num(doc, "daily_loss_used_usd", errors, lo=0)
    if "printed" not in doc:
        errors.append("missing printed")
    elif not errors:
        expected = print_rsk(doc)
        if doc.get("printed") != expected:
            errors.append("printed RSK line does not match the tool output")
    if errors:
        raise SchemaError(errors)
    return doc


def validate_jui(doc: dict) -> dict:
    errors: list[str] = []
    if doc.get("role") != "JUI":
        errors.append("role must be JUI")
    _str(doc, "thesis_id", errors)
    if not isinstance(doc.get("scoreable"), bool):
        errors.append("scoreable must be a boolean")
    if not isinstance(doc.get("lens_majority_material"), bool):
        errors.append("lens_majority_material must be a boolean")
    _num(doc, "pre_debate_p", errors, lo=0, hi=1)
    _num(doc, "post_debate_p", errors, lo=0, hi=1)
    _num(doc, "baseline", errors, lo=0, hi=1)
    if doc.get("brier_metric") != "brier":
        errors.append("brier_metric must be brier")
    if "printed" not in doc:
        errors.append("missing printed")
    elif not errors:
        if doc.get("printed") != print_jui(doc):
            errors.append("printed JUI line does not match the tool output")
    if errors:
        raise SchemaError(errors)
    return doc


def validate_veredicto(doc: dict) -> dict:
    errors: list[str] = []
    if not _DATE.match(str(doc.get("trading_date") or "")):
        errors.append("trading_date must be YYYY-MM-DD")
    if doc.get("decision") not in ("approved", "aprova", "hold", "rejected"):
        errors.append("decision is not a known value")
    if not isinstance(doc.get("tactical_orders"), bool):
        errors.append("tactical_orders must be a boolean")
    if not isinstance(doc.get("dissent"), str):
        errors.append("dissent must be a string")
    if doc.get("decision") in ("approved", "aprova") and doc.get("tactical_orders") is not True:
        errors.append("an approved decision requires tactical_orders true")
    if errors:
        raise SchemaError(errors)
    return doc


def orders_required(veredicto: dict) -> bool:
    return bool(veredicto.get("tactical_orders")) or veredicto.get("decision") in ("approved", "aprova")


def validate_orders_intent(doc: dict) -> dict:
    errors: list[str] = []
    # D-138: ALPACA-PAPER-002 is the only protocol that reads orders_intent (D-113); an absent field means 002.
    if doc.get("protocol", "ALPACA-PAPER-002") != "ALPACA-PAPER-002":
        errors.append("protocol must be ALPACA-PAPER-002")
    if doc.get("verdict") not in ("approved", "aprova"):
        errors.append("verdict is not approved")
    if doc.get("rsk_ok") is not True:
        errors.append("rsk_ok must be true")
    orders = doc.get("orders")
    if not isinstance(orders, list):
        errors.append("orders must be a list")
    else:
        for i, row in enumerate(orders):
            if not isinstance(row, dict):
                errors.append(f"orders[{i}] must be an object")
                continue
            for key in ("symbol", "thesis_id", "stop_price", "pre_debate_p", "post_debate_p"):
                if key not in row:
                    errors.append(f"orders[{i}] missing {key}")
            if "target_price" in row:
                try:
                    if float(row["target_price"]) <= 0:
                        errors.append(f"orders[{i}] target_price must be > 0")
                except (TypeError, ValueError):
                    errors.append(f"orders[{i}] target_price must be a number")
    if errors:
        raise SchemaError(errors)
    return doc


def adv_context(thesis: dict, packet_facts: dict) -> dict:
    """The only object ADV may see: the thesis and packet facts, never a transcript."""
    if not isinstance(thesis, dict) or not isinstance(packet_facts, dict):
        raise SchemaError(["ADV context needs a thesis object and a packet_facts object"])
    facts = {}
    for key, value in packet_facts.items():
        if key in _TRANSCRIPT or "transcript" in key or key.endswith("_chat"):
            continue
        facts[key] = value
    return {"thesis": thesis, "packet_facts": facts}


def validate_lived_roles(roles: dict) -> dict:
    """Same role set for a hist-sim host answer. Missing or chatty roles are rejected."""
    if not isinstance(roles, dict):
        raise SchemaError(["roles must be an object"])
    errors: list[str] = []
    out = {}
    for role in ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE"):
        block = roles.get(role)
        if not isinstance(block, dict):
            errors.append(f"roles.{role} missing")
            continue
        for key in block:
            if key in _TRANSCRIPT or "transcript" in key or key.endswith("_chat"):
                errors.append(f"roles.{role} contains a transcript field {key}")
        if role in ("QNT", "MAC"):
            _num(block, "p", errors, lo=0, hi=1)
            _str(block, "why", errors)
            if block.get("abstain") and not _ABSTAIN.match(str(block.get("abstain_reason") or "")):
                errors.append(f"roles.{role} abstain_reason is not allowed")
        elif role == "ADV":
            if block.get("fresh_context") is not True:
                errors.append("roles.ADV fresh_context must be true")
            _str(block, "objection", errors)
            lenses = block.get("lenses")
            if not isinstance(lenses, dict):
                errors.append("roles.ADV lenses missing")
            else:
                for name in _LENSES:
                    _lens(lenses.get(name), name, errors)
        elif role == "JUI":
            if not isinstance(block.get("scoreable"), bool):
                errors.append("roles.JUI scoreable must be a boolean")
        elif role == "RSK":
            if not isinstance(block.get("veto"), bool):
                errors.append("roles.RSK veto must be a boolean")
        elif role == "EXE":
            if block.get("chooses_size") is not False:
                errors.append("roles.EXE chooses_size must be false")
        out[role] = {k: v for k, v in block.items() if k not in _TRANSCRIPT and "transcript" not in k and not k.endswith("_chat")}
    if errors:
        raise SchemaError(errors)
    return out
