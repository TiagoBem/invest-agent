"""Host responder helper: write responses/<id>.json from compact JSON on stdin.

stdin: {"id": ..., "targets": {...}, "lesson": "..."}  -> wraps provenance, validates p in (0,1), |w|<=0.03.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

Q = Path(sys.argv[1] if len(sys.argv) > 1 else "studies/historical_sim/advanced_lived/host_queue")


def main():
    d = json.loads(sys.stdin.read())
    rid = d["id"]
    req = json.loads((Q / "requests" / f"{rid}.json").read_text())
    want = set(req["rule_draft"]["targets"])
    assert set(d["targets"]) == want, (set(d["targets"]), want)
    for s, t in d["targets"].items():
        assert 0 < t["m0_after"] < 1 and abs(t["weight"]) <= 0.03, s
    doc = {"output": {"targets": d["targets"], "lesson": d["lesson"]},
           "provenance": {"provider": "grok-bot-host-session", "model": "Grok Bot executor (lived DAC+M0)",
                          "note": "packet-only; parametric_leakage_risk true", "day": req["packet"]["day"]}}
    tmp = Q / "responses" / f".{rid}.tmp"
    tmp.write_text(json.dumps(doc, indent=1))
    os.replace(tmp, Q / "responses" / f"{rid}.json")
    print("OK", req["packet"]["day"])


if __name__ == "__main__":
    main()
