"""Hand-checked expectations for the synthetic fixture (see tests/fixture_data.py)."""
import unittest

from agent import facts as F, metrics as M
from tests import fixture_data as FD


class Metrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        e = F.extract_annual(FD.build_companyfacts(), "TST", "2025-12-31")
        F.apply_split_adjustment(e["facts"], [{"date": "2023-06-01", "ratio": 2.0}], "test")
        cls.m = M.compute(e, "TST")

    def v(self, name, end="2024-12-31"):
        return self.m[f"M:TST:{name}:{end}"]["value"]

    def test_cagr_function(self):
        self.assertAlmostEqual(M.cagr(100, 133.1, 3), 0.10, places=12)
        self.assertIsNone(M.cagr(0, 10, 3))
        self.assertIsNone(M.cagr(-5, 10, 3))
        self.assertIsNone(M.cagr(None, 10, 3))

    def test_revenue_cagr_3y_is_ten_percent(self):
        self.assertAlmostEqual(self.v("revenue_cagr_3y"), 0.10, places=9)

    def test_margins(self):
        self.assertAlmostEqual(self.v("gross_margin"), 0.40, places=12)
        self.assertAlmostEqual(self.v("operating_margin"), 0.20, places=12)
        self.assertAlmostEqual(self.v("effective_tax_rate"), 0.25, places=12)

    def test_fcf_identity_and_missing_capex(self):
        self.assertEqual(self.v("fcf"), 33.0 - 7.0)
        m21 = self.m["M:TST:fcf:2021-12-31"]
        self.assertIsNone(m21["value"])
        self.assertTrue(m21["null_reason"])
        self.assertIsNone(self.v("fcf_cagr_3y"))   # start year FCF missing -> null, not guessed

    def test_debt_and_net_debt(self):
        self.assertEqual(self.v("total_debt", "2021-12-31"), 5 + 25 + 2)   # fallback: current + non-current
        self.assertEqual(self.v("total_debt"), 25 + 2)
        self.assertEqual(self.v("net_debt"), 27 - 16 - 5)
        self.assertEqual(self.v("net_debt_incl_lt"), 27 - 16 - 5 - 20)

    def test_roe_roic(self):
        self.assertAlmostEqual(self.v("roe"), 19.965 / ((60 + 65) / 2), places=12)
        ic23 = 60 + 27 - 14 - 5
        ic24 = 65 + 27 - 16 - 5
        self.assertAlmostEqual(self.v("roic_approx"), 26.62 * 0.75 / ((ic23 + ic24) / 2), places=12)

    def test_payouts(self):
        self.assertAlmostEqual(self.v("total_payout"), 7 / 19.965, places=12)
        self.assertAlmostEqual(self.v("buybacks_to_fcf"), 4 / 26, places=12)

    def test_split_adjusted_eps_cagr(self):
        self.assertAlmostEqual(self.v("eps_diluted_cagr_3y"), (0.99825 / 0.75) ** (1 / 3) - 1, places=12)
        self.assertAlmostEqual(self.v("share_change_yoy", "2022-12-31"), 0.0, places=12)

    def test_every_metric_has_formula_and_inputs_or_reason(self):
        for m in self.m.values():
            self.assertTrue(m["formula"])
            if m["value"] is None:
                self.assertTrue(m["null_reason"], m["metric_id"])
            else:
                self.assertTrue(m["inputs"], m["metric_id"])


if __name__ == "__main__":
    unittest.main()
