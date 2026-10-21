"""Replays the first real daily run (2026-10-20) offline from pinned snapshots and recorded host-session answers.
Runs in a temporary copy (the repo registry is never touched). Skips if the run artefacts are absent."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from agent.agents.providers import ReplayProvider
from agent.daily import pipeline as P

REPO = Path(__file__).resolve().parent.parent
RUN = REPO / "daily" / "2026-10-20"


@unittest.skipUnless((RUN / "replay").exists() and (RUN / "inputs.json").exists()
                     and any((REPO / "data" / "snapshots").rglob("*.gz")),
                     "daily run artefacts or raw snapshot cache absent (e.g. publication export, D-085)")
class DailyReplay(unittest.TestCase):
    def test_replay_reproduces_agent_outputs(self):
        d = Path(tempfile.mkdtemp(prefix="daily-replay-"))
        try:
            shutil.copytree(REPO / "data" / "snapshots", d / "data" / "snapshots")
            (d / "daily" / "2026-10-20").mkdir(parents=True)
            shutil.copy(RUN / "inputs.json", d / "daily" / "2026-10-20" / "inputs.json")
            code, m = P.run_daily(d, "2026-10-20", ReplayProvider(RUN / "replay"))
            self.assertEqual(code, 0, m)
            got = json.loads((d / "daily/2026-10-20/agents/run.json").read_text())
            want = json.loads((RUN / "agents" / "run.json").read_text())
            strip = lambda r: [{k: v for k, v in o.items() if k != "provenance"} for o in r["outputs"]]
            self.assertEqual(strip(got), strip(want))
            self.assertEqual(got["forecast_gate"], want["forecast_gate"])
        finally:
            shutil.rmtree(d)
