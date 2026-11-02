"""Host responder helper: write responses/<id>.json from compact JSON on stdin.

stdin: {"id": ..., "targets": {S: {m0_after, weight, roles?, adv_attack?, evidence?}}, "roles"?: {...}, "lesson": "..."}
-> validates p in (0,1), |w|<=0.03, the D-126 roles block (when given) and that every evidence id is printed in
the packet, then wraps provenance. A v2 request answered without ``roles`` is accepted and the runner records the
day as DEGRADED (roles_missing); ``--require-roles`` refuses it here instead, so the host can fix it first.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
Q = Path(ARGS[0] if ARGS else "studies/historical_sim/advanced_lived/host_queue")


def check(d: dict, req: dict, require_roles: bool = False) -> dict:
    want = set(req["rule_draft"]["targets"])
    assert set(d["targets"]) == want, (set(d["targets"]), want)
    known = set(req["packet"].get("evidence_ids") or [])
    for s, t in d["targets"].items():
        assert 0 < t["m0_after"] < 1 and abs(t["weight"]) <= 0.03, s
        bad = [e for e in t.get("evidence") or [] if e not in known]
        assert not bad, f"{s}: evidence ids not in packet {bad}"
    out = {"targets": d["targets"], "lesson": d["lesson"]}
    if d.get("roles") is not None:
        try:
            from agent.debate.contracts import validate_lived_roles
        except ImportError:  # pragma: no cover
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from agent.debate.contracts import validate_lived_roles  # type: ignore
        out["roles"] = validate_lived_roles(d["roles"])
    elif require_roles and req.get("prompt_version", "dac-m0-daily-1") != "dac-m0-daily-1":
        raise AssertionError("roles block required for a v2 request (--require-roles)")
    return out


def main():
    d = json.loads(sys.stdin.read())
    rid = d["id"]
    req = json.loads((Q / "requests" / f"{rid}.json").read_text())
    out = check(d, req, require_roles="--require-roles" in sys.argv)
    doc = {"output": out,
           "provenance": {"provider": "grok-bot-host-session", "model": "Grok Bot executor (lived DAC+M0)",
                          "note": "packet-only; parametric_leakage_risk true", "day": req["packet"]["day"],
                          "prompt_version": req.get("prompt_version")}}
    tmp = Q / "responses" / f".{rid}.tmp"
    tmp.write_text(json.dumps(doc, indent=1))
    os.replace(tmp, Q / "responses" / f"{rid}.json")
    print("OK", req["packet"]["day"], "roles" if "roles" in out else "no-roles")


if __name__ == "__main__":
    main()
