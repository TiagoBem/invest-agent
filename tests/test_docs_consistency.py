"""Cheap docs consistency check: generated ledger is current, every registry hypothesis appears, status levels valid."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocsConsistency(unittest.TestCase):
    @unittest.skipUnless((ROOT / "studies/hypotheses/registry.jsonl").exists(),
                         "studies/ is local-only (excluded from the publication export, D-036)")
    def test_docs_consistent(self):
        spec = importlib.util.spec_from_file_location("docs_ledger", ROOT / "scripts/docs_ledger.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.check(), [])

    def test_required_docs_exist(self):
        for name in ["README.md", "PROJECT_MASTER_PLAN.md", "CURRENT_STATE.md", "DECISION_LOG.md", "EXPERIMENT_LEDGER.md",
                     "DATA_SOURCES_AND_LICENSES.md", "ARCHITECTURE.md", "ROADMAP.md", "KNOWN_FAILURES_AND_LESSONS.md",
                     "NEXT_AGENT_HANDOFF.md", "CHANGELOG.md"]:
            self.assertTrue((ROOT / "docs" / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
