#!/usr/bin/env python3
"""Pre-register the SEC corporate-event return tests (status blocked: no licensed prices)."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses.catalogue_events import EVENTS
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE

reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
for s in EVENTS:
    reg.register(s)
if not any(e["record_type"] == "plan" and e.get("plan_id") == "EVENTS-2026-10-20" for e in reg.entries()):
    reg._append({"record_type": "plan", "plan_id": "EVENTS-2026-10-20", "status": "blocked on licensed prices",
                 "datasets": "insider_events_v1, corporate_events_v1 (PIT: filing date + 1 day)", "code_version": code})
print(reg.counts())
