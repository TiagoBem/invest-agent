"""Node contracts (D-176): fixed JSON shapes for every graph node added in D-174..D-177.

Each node of a pipeline (gate, settlement feedback, lean packet, hypothesis fan-out, verifier) returns one of these
shapes, so the next node reads it without guessing. `validate(kind, obj)` returns a list of errors (empty = valid).
Thesis/critique/size/veredicto contracts stay in agent.debate.contracts (unchanged).
"""
from __future__ import annotations

NUM = (int, float)
CONTRACTS: dict[str, dict] = {
    "dac_core_packet/1": {"schema": str, "inline": dict, "ondemand": list, "read_rule": str, "packet_sha256": str},
    "debate_gate_route/1": {"schema": str, "context": str, "target_type": str, "route": str, "mode": str,
                            "effective_route": str, "reason": str, "evidence": dict, "doctrine": list},
    "bot_feedback/1": {"schema": str, "bots": dict, "how_to_read": str},
    "hyp_node/1": {"schema": str, "id": str, "family": str, "status": str, "round": int, "n": int,
                   "stat": dict, "sources": list, "pit": dict},
    "verifier_verdict/1": {"schema": str, "id": str, "skeptics": dict, "passes": int, "verdict": str},
    "hyp_graph_run/1": {"schema": str, "rounds": list, "stop_reason": str, "tried_total": int,
                        "multiple_testing": dict, "survivors": list},
}
ENUMS = {
    ("debate_gate_route/1", "route"): {"full_debate", "cheap_path"},
    ("debate_gate_route/1", "mode"): {"enforce", "shadow"},
    ("hyp_node/1", "status"): {"ok", "error", "insufficient_data"},
    ("verifier_verdict/1", "verdict"): {"pass", "fail"},
}


def validate(kind: str, obj: dict) -> list[str]:
    spec = CONTRACTS.get(kind)
    if spec is None:
        return [f"unknown contract {kind}"]
    if not isinstance(obj, dict):
        return ["not an object"]
    errs = []
    if obj.get("schema") != kind:
        errs.append(f"schema must be {kind}")
    for k, t in spec.items():
        if k not in obj:
            errs.append(f"missing {k}")
        elif not isinstance(obj[k], t) or (t is int and isinstance(obj[k], bool)):
            errs.append(f"{k} must be {t.__name__ if isinstance(t, type) else t}")
    for (kk, field), allowed in ENUMS.items():
        if kk == kind and field in obj and obj[field] not in allowed:
            errs.append(f"{field} must be one of {sorted(allowed)}")
    if kind == "verifier_verdict/1" and isinstance(obj.get("skeptics"), dict):
        for name in ("correct", "current", "source_real"):
            s = obj["skeptics"].get(name)
            if not isinstance(s, dict) or not isinstance(s.get("pass"), bool):
                errs.append(f"skeptics.{name}.pass must be a boolean")
    return errs
