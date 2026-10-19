import json
import shutil
import unittest

from agent.common import hashchain
from agent.registry import Registry, RegistryError
from tests.helpers import TempBase


def forecast_body(**over):
    b = {"asset": {"ticker": "TST"}, "reference_price": {"price": 20.0, "price_date": "2025-02-14", "source": "fixture"},
         "horizon": "12 months", "evaluation_date": "2026-02-14", "question": "q?",
         "expected_outcome": None, "expected_outcome_null_reason": "no method",
         "probability": None, "probability_null_reason": "no calibration",
         "price_interval": None, "price_interval_null_reason": "no model",
         "assumptions": [], "sources": [], "methodology_version": "m0.1.0", "code_git_commit": "abc",
         "data_snapshot_hashes": [], "supersedes": None}
    b.update(over)
    return b


class RegistryTests(unittest.TestCase):
    def test_analysis_versioning_and_supersedes(self):
        with TempBase() as d:
            r = Registry(d / "registry.jsonl")
            body = {"asset": {"ticker": "TST"}, "report_path": "x", "report_sha256": "y", "data_snapshot_hashes": [], "code_git_commit": "c"}
            self.assertEqual(r.next_record_id("ANL:TST:f"), "ANL:TST:f:v1")
            a1 = r.register_analysis("ANL:TST:f", body)
            with self.assertRaises(RegistryError):
                r.register_analysis("ANL:TST:f", body)                  # revision must supersede v1
            with self.assertRaises(RegistryError):
                r.register_analysis("ANL:TST:f", body, supersedes="ANL:TST:f:v9")
            a2 = r.register_analysis("ANL:TST:f", body, supersedes=a1["record_id"])
            self.assertEqual((a2["version"], a2["supersedes"]), (2, a1["record_id"]))
            self.assertEqual(len(r.entries()), 2)                       # v1 still there, unedited
            self.assertTrue(r.verify().ok)

    def test_forecast_nulls_require_reasons(self):
        with TempBase() as d:
            r = Registry(d / "registry.jsonl")
            with self.assertRaises(RegistryError):
                r.register_forecast("FC:TST:x", forecast_body(probability_null_reason=""))
            with self.assertRaises(RegistryError):
                r.register_forecast("FC:TST:x", forecast_body(probability=1.5, probability_null_reason=None))
            b = forecast_body(); del b["horizon"]
            with self.assertRaises(RegistryError):
                r.register_forecast("FC:TST:x", b)
            f = r.register_forecast("FC:TST:x", forecast_body())
            self.assertIsNone(f["probability"])
            self.assertEqual(f["record_type"], "forecast")
            self.assertTrue(f["created_at_utc"].endswith("Z"))
            self.assertIn("+", f["created_at_lisbon"][19:] + "+")

    def test_tamper_detection_on_copy(self):
        with TempBase() as d:
            r = Registry(d / "registry.jsonl")
            r.register_forecast("FC:TST:x", forecast_body())
            r.register_forecast("FC:TST:y", forecast_body())
            cp = d / "copy.jsonl"
            shutil.copy(d / "registry.jsonl", cp)
            lines = cp.read_text().splitlines()
            e = json.loads(lines[0]); e["probability"] = 0.9
            lines[0] = json.dumps(e)
            cp.write_text("\n".join(lines) + "\n")
            v = hashchain.verify(cp)
            self.assertFalse(v.ok)
            self.assertEqual(v.first_broken_index, 0)
            with self.assertRaises(hashchain.IntegrityError):
                hashchain.append(cp, {"x": 1})
            self.assertTrue(r.verify().ok)     # original untouched


if __name__ == "__main__":
    unittest.main()
