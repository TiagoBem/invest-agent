#!/usr/bin/env python3
"""Pre-register plan ML4T-2026-11-22 (12 factors, 24 trials) in the hypothesis registry BEFORE any result (D-173).
Idempotent: an existing identical spec is left as is; a changed spec under the same id is refused by the registry."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_ml4t as C
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE


def main(path=None):
    reg = HypothesisRegistry(path or STUDIES_BASE / "hypotheses/registry.jsonl")
    prior = len(reg.trials(family="equity"))
    if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN["plan_id"] for e in reg.entries()):
        if path is None and prior != C.PRIOR_EQUITY_TRIALS:
            raise SystemExit(f"prior equity trials {prior} != frozen {C.PRIOR_EQUITY_TRIALS}: update the plan first")
        code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        reg._append({"record_type": "plan", **C.PLAN, "hypotheses": [s.hypothesis_id for s in C.SPECS], "code_version": code})
    return [reg.register(s) for s in C.SPECS]


if __name__ == "__main__":
    for r in main():
        print(r["index"], r["hypothesis_id"], r["digest"][:12])
