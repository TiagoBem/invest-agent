import random
import tempfile
import unittest
from pathlib import Path

from agent.backtest.experiments import ExperimentRegistry
from agent.learning import cv_experiments as CV


def samples(n, p_up_after_up=0.5, seed=1):
    rng = random.Random(seed)
    out, prev = [], 1
    for i in range(n):
        x = 1 if rng.random() < 0.5 else -1
        y = int(rng.random() < (p_up_after_up if x > 0 else 1 - p_up_after_up))
        out.append({"t": f"2020-01-01T00:00:{i % 60:02d}+00:00", "x": x, "y": y, "label_end": ""})
    return out


class PurgedCV(unittest.TestCase):
    def test_no_skill_is_not_accepted(self):
        r = CV.purged_cv(samples(1200), "sign_conditional", "coin", 5, 10, 10)
        self.assertTrue(r["ci"]["lo"] < 0 < r["ci"]["hi"] or r["mean_loss_diff"] > 0)
        self.assertIn("NOT forward", r["label"])

    def test_real_skill_detected(self):
        r = CV.purged_cv(samples(1200, 0.75), "sign_conditional", "coin", 5, 10, 10)
        self.assertLess(r["ci"]["hi"], 0)
        h = CV.forward_holdout(samples(1200, 0.75), "sign_conditional", "coin", 900, 10)
        self.assertLess(h["mean_loss_diff"], 0)
        self.assertEqual(h["n_train"], 900 - 10)          # purged: label windows end before the test start

    def test_direction_samples_pit(self):
        from agent.core.observations import Observation
        obs = [Observation("S", "v", float(v), "u", None, "daily", f"2026-01-{d:02d}T17:00:00+00:00",
                           f"2026-01-{d + 1:02d}T00:00:00+00:00", f"2026-01-{d:02d}T17:00:00+00:00", None, "f", None)
               for d, v in zip(range(1, 11), [1, 2, 3, 2, 1, 2, 3, 4, 3, 2])]
        s = CV.direction_samples(obs, 2, 1)
        self.assertEqual(s[0]["x"], 1.0)                 # 2-1
        self.assertEqual(s[0]["y"], 0)                   # v[3]=2 > v[1]=2? no
        self.assertEqual(len(s), 10 - 1 - 2)

    def test_registry_one_look(self):
        with tempfile.TemporaryDirectory() as d:
            reg = ExperimentRegistry(Path(d) / "e.jsonl")
            reg.declare("X", "h", "r", ["2016-01-01", "2025-09-30"], ["2025-11-01", "2026-10-01"], "d", synthetic=True)
            reg.record_run("X", {}, "in_sample", {}, "c")
            reg.record_run("X", {}, "out_of_sample", {}, "c")
            with self.assertRaises(Exception):
                reg.record_run("X", {}, "in_sample", {}, "c")
