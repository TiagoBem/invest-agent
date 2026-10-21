"""Test-week guard: the deterministic daily bundle for 2026-10-20, rebuilt in memory from its pinned inputs with the
current code, must equal the committed bundle (read-only; nothing under daily/ is written)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAY = ROOT / "daily" / "2026-10-20"


@unittest.skipUnless((DAY / "bundle.json").exists() and (DAY / "inputs.json").exists()
                     and any((ROOT / "data" / "snapshots").rglob("*.gz")),
                     "no committed daily run or raw snapshot cache (e.g. publication export, D-085)")
class DailyBundleUnchanged(unittest.TestCase):
    def test_bundle_identical(self):
        from agent.daily import bundle as B
        b, _ = B.build(ROOT, json.loads((DAY / "inputs.json").read_text()))
        self.assertEqual(json.dumps(b, sort_keys=True), json.dumps(json.loads((DAY / "bundle.json").read_text()), sort_keys=True))
