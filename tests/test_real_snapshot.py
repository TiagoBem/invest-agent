"""Regression / reproducibility test on the committed REAL SEC/FRED/Yahoo
snapshots used by the registered analysis ANL:AAPL:fundamental:v1.
Offline: reads only files committed in this repo. Skips if they are absent."""
import json
import unittest
from pathlib import Path

from agent import pipeline
from agent.registry import Registry

REPO = Path(__file__).resolve().parent.parent
REG = REPO / "registry" / "registry.jsonl"


@unittest.skipUnless(REG.exists() and any((REPO / "data" / "snapshots").rglob("*.gz")),
                     "no registry or raw snapshot cache (e.g. publication export, D-085)")
class RealSnapshotRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = Registry(REG).latest("ANL:AAPL:fundamental")
        ids = {s["name"]: s["snapshot_id"] for s in cls.rec["data_snapshot_hashes"]}
        cls.b = pipeline.analyze(REPO, "AAPL", "320193", cls.rec["as_of"], REPO / "config" / "assumptions_AAPL_v1.json", ids)

    def test_reproduces_registered_core_hash(self):
        self.assertEqual(pipeline.bundle_core_hash(self.b), self.rec["bundle_core_sha256"])

    def test_key_facts_match_10k(self):
        f = self.b["facts"]
        rev = f["F:AAPL:revenue:2025-09-27"]
        self.assertEqual((rev["value"], rev["accession"], rev["filed"]), (416161000000, "0000320193-25-000079", "2025-10-31"))
        self.assertEqual(f["F:AAPL:net_income:2025-09-27"]["value"], 112010000000)
        self.assertEqual(self.b["metrics"]["M:AAPL:fcf:2025-09-27"]["value"], 111482000000 - 12715000000)

    def test_no_quality_failures(self):
        self.assertEqual([c["check_id"] for c in self.b["quality_checks"] if c["status"] == "fail"], [])

    def test_report_on_disk_matches_registered_hash(self):
        from agent.common.hashchain import sha256_hex
        self.assertEqual(sha256_hex((REPO / self.rec["report_path"]).read_bytes()), self.rec["report_sha256"])


if __name__ == "__main__":
    unittest.main()
