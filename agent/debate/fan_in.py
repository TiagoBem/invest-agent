"""Fan-in before a DAC day is marked COMPLETE (D-126).

A day with a missing role artifact or a missing data drop is DEGRADED.
The reason file is the status. This module does not invent the missing piece.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contracts import (
    SchemaError,
    orders_required,
    validate_critique,
    validate_jui,
    validate_orders_intent,
    validate_rsk,
    validate_thesis,
    validate_veredicto,
)

SCHEMA = "dac_day_status/1"


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as exc:
        return exc


def _drop_reasons(packet: dict) -> list[str]:
    drops = packet.get("drops")
    if not isinstance(drops, list) or not drops:
        return ["packet has no drops manifest"]
    reasons = []
    for drop in drops:
        if not isinstance(drop, dict) or not drop.get("id"):
            reasons.append("drop entry missing id")
            continue
        if drop.get("status") not in ("ok", "explicit_gap"):
            reasons.append(f"drop {drop.get('id')} status {drop.get('status')!r} is not ok or explicit_gap")
    return reasons


def _check(path: Path, validator, label: str, reasons: list[str]):
    loaded = _load(path)
    if loaded is None:
        reasons.append(f"missing {label}: {path.name}")
        return None
    if isinstance(loaded, json.JSONDecodeError):
        reasons.append(f"{label} is not JSON ({loaded})")
        return None
    if not isinstance(loaded, dict):
        reasons.append(f"{label} must be a JSON object")
        return None
    try:
        return validator(loaded)
    except SchemaError as exc:
        reasons.append(f"{label} failed schema: {exc}")
        return None


def assess(debate_dir: Path) -> dict:
    """Read the day folder. Do not write."""
    debate_dir = Path(debate_dir)
    reasons: list[str] = []
    packet_path = debate_dir / "00_pacote.json"
    packet = _load(packet_path)
    if packet is None:
        reasons.append("missing data drop: 00_pacote.json")
    elif isinstance(packet, json.JSONDecodeError):
        reasons.append(f"00_pacote.json is not JSON ({packet})")
        packet = None
    elif not isinstance(packet, dict):
        reasons.append("00_pacote.json must be an object")
        packet = None
    else:
        reasons.extend(_drop_reasons(packet))
    qnt_path = debate_dir / "10_tese_QNT.json"
    mac_path = debate_dir / "10_tese_MAC.json"
    qnt = _check(qnt_path, validate_thesis, "QNT thesis", reasons)
    mac = _check(mac_path, validate_thesis, "MAC thesis", reasons)
    theses_exist = qnt_path.exists() or mac_path.exists()
    _check(debate_dir / "22_pontuavel_JUI.json", validate_jui, "JUI check", reasons)
    if theses_exist:
        _check(debate_dir / "20_critica_ADV.json", validate_critique, "ADV critique", reasons)
        _check(debate_dir / "21_risco_RSK.json", validate_rsk, "RSK size", reasons)
    ver = _check(debate_dir / "90_veredicto.json", validate_veredicto, "veredicto", reasons)
    if ver is not None and orders_required(ver):
        _check(debate_dir / "orders_intent.json", validate_orders_intent, "orders_intent", reasons)
    status = "COMPLETE" if not reasons else "DEGRADED"
    return {
        "schema": SCHEMA,
        "status": status,
        "reasons": reasons,
        "trading_date": (ver or {}).get("trading_date") or (packet or {}).get("trading_date"),
        "decision": "D-126",
        "theses": {"QNT": qnt is not None, "MAC": mac is not None},
    }


def close_day(debate_dir: Path, *, write: bool = True) -> dict:
    """Mark COMPLETE or DEGRADED. A DEGRADED day writes DEGRADED_REASON.txt and is not a success."""
    debate_dir = Path(debate_dir)
    result = assess(debate_dir)
    if not write:
        return result
    debate_dir.mkdir(parents=True, exist_ok=True)
    (debate_dir / "status.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    reason = debate_dir / "DEGRADED_REASON.txt"
    if result["status"] == "DEGRADED":
        reason.write_text("\n".join(result["reasons"]) + "\n", encoding="utf-8")
    elif reason.exists():
        reason.unlink()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Close a DAC day only when every expected artifact is present.")
    parser.add_argument("--root", required=True, help="debate/<date> directory")
    parser.add_argument("--close", action="store_true", help="write status.json")
    args = parser.parse_args(argv)
    result = close_day(Path(args.root), write=args.close)
    json.dump(result, sys.stdout, indent=1)
    sys.stdout.write("\n")
    return 0 if result["status"] == "COMPLETE" else 2


if __name__ == "__main__":
    sys.exit(main())
