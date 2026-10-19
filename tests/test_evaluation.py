import math
import unittest

from agent import evaluation as E


class Scoring(unittest.TestCase):
    def test_brier(self):
        self.assertAlmostEqual(E.brier_score(0.7, True), 0.09)
        self.assertAlmostEqual(E.brier_score(0.7, False), 0.49)
        self.assertEqual(E.brier_score(0.5, True), 0.25)
        with self.assertRaises(ValueError):
            E.brier_score(1.2, True)

    def test_log_score(self):
        self.assertAlmostEqual(E.log_score(0.8, True), -math.log(0.8))
        self.assertAlmostEqual(E.log_score(0.8, False), -math.log(0.2))
        self.assertTrue(math.isfinite(E.log_score(1.0, False)))

    def test_interval_and_costs(self):
        self.assertTrue(E.interval_hit(1, 2, 1.5))
        self.assertFalse(E.interval_hit(1, 2, 2.1))
        self.assertAlmostEqual(E.simple_cost_bps(10_000, 5, 2.5, 2.5), 10.0)

    def test_stubs_raise(self):
        with self.assertRaises(NotImplementedError):
            E.evaluate_due_forecasts("x", "2026-01-01")
        with self.assertRaises(NotImplementedError):
            E.compare_versions("a", "b", [])


if __name__ == "__main__":
    unittest.main()
