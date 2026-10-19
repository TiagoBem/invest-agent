"""DCF / reverse-DCF checks against hand calculations."""
import unittest

from agent import valuation as V


class DCF(unittest.TestCase):
    def test_one_year_no_growth_by_hand(self):
        # FCF1 = 100; PV = 100/1.1 = 90.909..; TV = 100*1/(0.1) = 1000; PV(TV) = 909.09..; EV = 1000
        r = V.dcf(100, 0.0, 1, 0, 0.0, 0.10, 0, 10)
        self.assertAlmostEqual(r["pv_explicit"], 100 / 1.1, places=9)
        self.assertAlmostEqual(r["pv_terminal"], 1000 / 1.1, places=9)
        self.assertAlmostEqual(r["enterprise_value"], 1000.0, places=9)
        self.assertAlmostEqual(r["per_share"], 100.0, places=9)

    def test_constant_growth_equals_gordon(self):
        r = V.dcf(100, 0.03, 5, 5, 0.03, 0.08, 0, 1)
        self.assertAlmostEqual(r["enterprise_value"], 100 * 1.03 / 0.05, places=6)

    def test_two_year_hand_calc_with_net_cash(self):
        # g=10% for 2 years, gT=2%, r=10%: FCF 110, 121; PV 100 + 100; TV = 121*1.02/0.08 = 1542.75; PV = 1542.75/1.21 = 1275
        r = V.dcf(100, 0.10, 2, 0, 0.02, 0.10, 50, 5)
        self.assertAlmostEqual(r["pv_explicit"], 200.0, places=9)
        self.assertAlmostEqual(r["pv_terminal"], 1275.0, places=9)
        self.assertAlmostEqual(r["per_share"], (1475.0 + 50) / 5, places=9)

    def test_fade_path(self):
        for a, b in zip(V.growth_path(0.10, 2, 2, 0.02), [0.10, 0.10, 0.06, 0.02]):
            self.assertAlmostEqual(a, b, places=12)
        self.assertEqual(V.growth_path(0.10, 2, 2, 0.02)[-1], 0.02)

    def test_rejects_r_not_above_g(self):
        with self.assertRaises(V.ValuationError):
            V.dcf(100, 0.05, 5, 5, 0.08, 0.08, 0, 1)

    def test_reverse_dcf_round_trip(self):
        target = V.dcf(100, 0.07, 5, 5, 0.025, 0.09, 30, 10)["per_share"]
        g = V.reverse_dcf_growth(target, 100, 5, 5, 0.025, 0.09, 30, 10)
        self.assertAlmostEqual(g, 0.07, places=5)

    def test_reverse_dcf_no_solution(self):
        self.assertIsNone(V.reverse_dcf_growth(1e12, 100, 5, 5, 0.025, 0.09, 0, 10, hi=0.5))

    def test_median_percentile(self):
        self.assertEqual(V.median([3, 1, 2, None]), 2)
        self.assertEqual(V.median([1, 2, 3, 4]), 2.5)
        self.assertEqual(V.percentile_rank([10, 20, 30, 40], 25), 0.5)


if __name__ == "__main__":
    unittest.main()
