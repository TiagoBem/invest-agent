"""Reproducibility of the real AAPL host-session run at the code version that produced it.

The run's registry record pins code_git_commit; specs and error texts are part of the request ids, so later
code (new spec versions) legitimately produces different requests. This test checks out that commit into a
temporary git worktree (local-only artifacts; skipped when absent, e.g. in the published repo) and replays."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "research" / "AAPL" / "RUN-20261019-host"
Q = "What do AAPL's SEC filings and our deterministic valuation tools support, what is contested, and is any forecast registrable?"


def _record():
    p = ROOT / "registry" / "registry.jsonl"
    for line in p.read_text().splitlines():
        e = json.loads(line)
        if e.get("record_id") == "RES:AAPL:agent_research:v1":
            return e
    return None


@unittest.skipUnless((RUN / "replay").is_dir() and (ROOT / "registry").is_dir() and (ROOT / ".git").exists(),
                     "local real-run artifacts not present")
class RealRunReplay(unittest.TestCase):
    def test_offline_replay_at_recorded_commit_reproduces_core(self):
        rec = _record()
        self.assertIsNotNone(rec)
        td = Path(tempfile.mkdtemp()) / "wt"
        try:
            subprocess.run(["git", "worktree", "add", "--detach", str(td), rec["code_git_commit"]], cwd=ROOT, check=True,
                           capture_output=True)
            out = td / "replay_out"
            cmd = [sys.executable, "-m", "agent", "research", "--ticker", "AAPL", "--cik", "320193",
                   "--assumptions", "config/assumptions_AAPL_v2.json", "--as-of", "2026-10-19", "--question", Q,
                   "--analysis-record", "ANL:AAPL:fundamental:v1", "--run-dir", str(out),
                   "--forecast-proposal", "config/forecast_proposal_AAPL_12m.json",
                   "--provider", "replay", "--fixture-dir", str(RUN / "replay")]
            p = subprocess.run(cmd, cwd=td, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
            core = json.loads((out / "core.json").read_text())
            self.assertEqual(core, json.loads((RUN / "core.json").read_text()))
            from agent.common.hashchain import canonical_json, sha256_hex
            self.assertEqual(sha256_hex(canonical_json(core)), rec["research_core_sha256"])
            run = json.loads((out / "run.json").read_text())
            self.assertEqual(run["forecast_gate"]["decision"], "abstain")
            self.assertEqual([c["claim"] for c in run["conflicts"]], ["RED-3"])
        finally:
            shutil.rmtree(td.parent, ignore_errors=True)
            subprocess.run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True)


if __name__ == "__main__":
    unittest.main()
