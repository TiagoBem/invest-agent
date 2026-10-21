import unittest

from agent.analytics import rates_scenarios as RS


class RatesScenarios(unittest.TestCase):
    def test_par_bond_prices_at_par_and_duration_formula(self):
        self.assertAlmostEqual(RS.par_price(0.05, 0.05, 10), 100.0, places=9)
        md = RS.mod_duration(0.05, 10)
        self.assertAlmostEqual(md, 7.7946, places=3)                      # textbook 10y 5% semi-annual par bond
        bump = 1e-6                                                       # numerical duration matches closed form
        num = -(RS.par_price(0.05 + bump, 0.05, 10) - RS.par_price(0.05 - bump, 0.05, 10)) / (2 * bump * 100)
        self.assertAlmostEqual(num, md, places=4)

    def test_convexity_asymmetry_and_breakeven(self):
        m = RS.tenor_metrics({"10Yr": 0.05, "3Mo": 0.04})
        up, dn = m["10Yr"]["scenario_price_change"]["parallel_up_100bp"], m["10Yr"]["scenario_price_change"]["parallel_down_100bp"]
        self.assertLess(up, 0); self.assertGreater(dn, -up)                # positive convexity
        self.assertAlmostEqual(m["10Yr"]["one_year_carry_breakeven_bp"], 0.05 / RS.mod_duration(0.05, 10) * 1e4)
        self.assertIsNone(m["3Mo"]["one_year_carry_breakeven_bp"])

    def test_mandates_weighted_and_missing_tenor_reported(self):
        curve = {t: 0.045 for t in RS.TENOR_YEARS}
        mm = RS.mandate_metrics(curve)
        self.assertEqual(mm["MODEL-BULLET-10"]["status"], "ok")
        self.assertAlmostEqual(mm["MODEL-BULLET-10"]["mod_duration"], RS.mod_duration(0.045, 10))
        self.assertIn("not personalised", mm["MODEL-LADDER-1-10"]["caveat"])
        del curve["30Yr"]
        self.assertEqual(RS.mandate_metrics(curve)["MODEL-BARBELL-2-30"]["status"], "unavailable")
