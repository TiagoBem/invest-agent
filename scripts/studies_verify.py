#!/usr/bin/env python3
"""Verify the standalone studies/ base (hash chains of its snapshot manifest and experiment registry, file hashes).
Separate from `python -m agent verify`, which covers the daily/product base and is left unchanged."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.backtest.experiments import ExperimentRegistry  # noqa: E402
from agent.snapshots import SnapshotStore  # noqa: E402
from agent.studies import STUDIES_BASE  # noqa: E402


def main():
    r1 = SnapshotStore(STUDIES_BASE).verify()
    print("STUDIES_MANIFEST " + json.dumps(r1.as_dict()))
    ok = r1.ok
    ep = STUDIES_BASE / "experiments.jsonl"
    if ep.exists():
        r2 = ExperimentRegistry(ep).verify()
        print("STUDIES_EXPERIMENTS " + json.dumps(r2.as_dict()))
        ok = ok and r2.ok
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
