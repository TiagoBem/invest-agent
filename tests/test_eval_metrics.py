import math
import unittest

from agent.evaluation import metrics as M


class EvalMetrics(unittest.TestCase):
    def test_brier_logloss_hand(self):
        r = M.brier([0.9, 0.2, 0.5], [1, 0, 1])
        self.assertAlmostEqual(r["brier"], (0.01 + 0.04 + 0.25) / 3)
        self.assertEqual(r["n"], 3)
        ll = M.log_loss([0.9, 0.2], [1, 0])
        self.assertAlmostEqual(ll["log_loss"], -(math.log(0.9) + math.log(0.8)) / 2)
        with self.assertRaises(ValueError):
            M.brier([1.1], [1])
        with self.assertRaises(ValueError):
            M.brier([], [])

    def test_calibration(self):
        c = M.calibration_bins([0.05, 0.15, 0.15, 0.95, 1.0], [0, 0, 1, 1, 1], n_bins=10)
        b1 = c["bins"][1]
        self.assertEqual((b1["n"], b1["freq"]), (2, 0.5))
        self.assertEqual(c["bins"][9]["n"], 2)
        # ECE = 1/5*|.05-0| + 2/5*|.15-.5| + 2/5*|.975-1|
        self.assertAlmostEqual(c["ece"], 0.2 * 0.05 + 0.4 * 0.35 + 0.4 * 0.025)

    def test_directional(self):
        r = M.directional_accuracy([1, 1, -1, -1, 1], [0.1, -0.2, -0.3, 0.0, 0.05])
        self.assertEqual((r["n"], r["excluded_zero"]), (4, 1))
        self.assertAlmostEqual(r["accuracy"], 0.75)
        lo, hi = r["wilson95"]
        self.assertTrue(0 < lo < 0.75 < hi < 1)
        # Wilson for 0/0
        self.assertEqual(M.wilson_interval(0, 0), (None, None))
        # known value: k=5,n=10 -> approx (0.2366, 0.7634)
        lo, hi = M.wilson_interval(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)

    def test_coverage(self):
        r = M.interval_coverage([(0, 1), (0, 1), (2, 3), (5, 6)], [0.5, 1.0, 1.0, 7], nominal=0.8)
        self.assertEqual(r["coverage"], 0.5)
        self.assertTrue(r["nominal_inside_ci"])   # n=4 cannot reject 80%


if __name__ == "__main__":
    unittest.main()
