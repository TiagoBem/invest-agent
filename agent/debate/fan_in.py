"""Fan-in before a DAC day is marked COMPLETE (D-126).

A day with a missing role artifact or a missing data drop is DEGRADED.
The reason file is the status. This module does not invent the missing piece.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .coverage import coverage as packet_coverage, derive_drops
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
        # D-138: packets built by day_packet/dac_repack carry blocks + gaps, not a manifest; derive it.
        drops = derive_drops(packet)
        if not drops:
            return ["packet has no drops manifest and no recognised source block"]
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


def _check_family(debate_dir: Path, stem: str, validator, label: str, reasons: list[str], *, role: str | None = None):
    """Validate `<stem>.json` if present, else every `<stem>_*.json` (filtered by role when given). At least one."""
    single = debate_dir / f"{stem}.json"
    if single.exists() and role is None:
        return _check(single, validator, label, reasons)
    pattern = f"{stem}_{role}*.json" if role else f"{stem}_*.json"
    files = sorted(debate_dir.glob(pattern))
    if role and single.exists():
        files = [single] + files
    if not files:
        reasons.append(f"missing {label}: {stem}.json or {pattern}")
        return None
    last = None
    for path in files:
        last = _check(path, validator, f"{label} ({path.name})", reasons)
    return last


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
    if (debate_dir / "rounds" / "ledger.jsonl").exists():
        return _assess_tournament(debate_dir, packet, reasons)
    qnt_path = debate_dir / "10_tese_QNT.json"
    mac_path = debate_dir / "10_tese_MAC.json"
    qnt = _check(qnt_path, validate_thesis, "QNT thesis", reasons)
    mac = _check(mac_path, validate_thesis, "MAC thesis", reasons)
    theses_exist = qnt_path.exists() or mac_path.exists()
    # D-138: the live DAC writes one file per thesis / revision (20_critica_ADV_<ROLE>[_r0b].json,
    # 22_pontuavel_JUI_<thesis_id>.json, 21_risco_RSK[_<stamp>].json). Accept the single canonical file or the family.
    _check_family(debate_dir, "22_pontuavel_JUI", validate_jui, "JUI check", reasons)
    if theses_exist:
        for role, path in (("QNT", qnt_path), ("MAC", mac_path)):
            if path.exists():
                _check_family(debate_dir, "20_critica_ADV", validate_critique, f"ADV critique of {role}", reasons,
                              role=role)
        _check_family(debate_dir, "21_risco_RSK", validate_rsk, "RSK size", reasons)
    ver = _check(debate_dir / "90_veredicto.json", validate_veredicto, "veredicto", reasons)
    if ver is not None and orders_required(ver):
        _check(debate_dir / "orders_intent.json", validate_orders_intent, "orders_intent", reasons)
    status = "COMPLETE" if not reasons else "DEGRADED"
    cov = None
    if isinstance(packet, dict):
        try:
            cov = packet_coverage(packet, {"QNT": qnt, "MAC": mac})
        except Exception as exc:  # coverage is advisory; never turns a day DEGRADED
            cov = {"error": f"{type(exc).__name__}: {exc}"}
    return {
        "coverage": cov,
        "schema": SCHEMA,
        "status": status,
        "reasons": reasons,
        "trading_date": (ver or {}).get("trading_date") or (packet or {}).get("trading_date"),
        "decision": "D-126",
        "theses": {"QNT": qnt is not None, "MAC": mac is not None},
    }


def _assess_tournament(debate_dir: Path, packet, reasons: list[str]) -> dict:
    """D-156: a tournament day is COMPLETE when the round ledger chain is intact, round 0 was sealed, the attack
    phase converged, one winner exists, RSK signed its size, and the veredicto was assembled by code from them."""
    from .tournament import TournamentError, compute, verify_ledger
    root = debate_dir / "rounds"
    st = {}
    if not verify_ledger(root):
        reasons.append("tournament ledger chain broken")
    try:
        st = compute(root)
    except TournamentError as exc:
        reasons.append(f"tournament: {exc}")
    if st and st.get("phase") != "DONE":
        reasons.append(f"tournament not done: phase {st.get('phase')} (waiting on {sorted(st.get('wake') or {})})")
    ver = _check(debate_dir / "90_veredicto.json", validate_veredicto, "veredicto", reasons)
    if ver is not None:
        if ver.get("assembled_by", "").split(" ")[0] != "agent.debate.tournament.finalize":
            reasons.append("veredicto was not assembled by tournament.finalize (ORQ writes no content)")
        if st.get("winner") and ver.get("winner") != st.get("winner"):
            reasons.append(f"veredicto winner {ver.get('winner')} != tournament winner {st.get('winner')}")
        if orders_required(ver):
            _check(debate_dir / "orders_intent.json", validate_orders_intent, "orders_intent", reasons)
    cov = None
    if isinstance(packet, dict) and st.get("theses"):
        try:
            by_owner = {}
            for tid, t in st["theses"].items():
                by_owner.setdefault(st["owner"][tid], {"evidence_ids": []})["evidence_ids"] += list(t.get("evidence_ids") or [])
            cov = packet_coverage(packet, by_owner)
        except Exception as exc:
            cov = {"error": f"{type(exc).__name__}: {exc}"}
    return {"coverage": cov, "schema": SCHEMA, "status": "COMPLETE" if not reasons else "DEGRADED",
            "reasons": reasons, "trading_date": (ver or {}).get("trading_date") or debate_dir.name,
            "decision": "D-156", "mode": "torneio", "winner": st.get("winner"),
            "eliminated": [h for h in st.get("history", []) if h.get("event") == "eliminated"],
            "rounds": len([r for r in st.get("rounds", []) if r.get("complete")])}


def close_day(debate_dir: Path, *, write: bool = True) -> dict:
    """Mark COMPLETE or DEGRADED. A DEGRADED day writes DEGRADED_REASON.txt and is not a success."""
    debate_dir = Path(debate_dir)
    result = assess(debate_dir)
    if not write:
        return result
    debate_dir.mkdir(parents=True, exist_ok=True)
    ver_path = debate_dir / "90_veredicto.json"
    if ver_path.exists() and not any(r.startswith("veredicto") for r in result["reasons"]):
        # D-129 wired at close (D-138): the veredicto fingerprint is appended once to debate/<date>/ledger.jsonl.
        # Same body = noop; a different body later = conflict, reported here and not written.
        from .session_log import append_veredicto
        result["session_log"] = append_veredicto(debate_dir, ver_path.read_text(encoding="utf-8"), writer="fan_in")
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
