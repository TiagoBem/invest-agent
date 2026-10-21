"""Portfolio research tools: hand-checked exposures, constraints, sizing and risk estimates (synthetic)."""
import math
import unittest

from agent.portfolio import sizing as Z
from agent.portfolio.constraints import Constraints, check
from agent.portfolio.exposure import exposures, historical_var_es, portfolio_vol

META = {"A": {"asset_class": "equity", "currency": "USD", "sector": "tech", "country": "US"},
        "B": {"asset_class": "equity", "currency": "EUR", "sector": "tech", "country": "DE"},
        "C": {"asset_class": "govt_bond", "currency": "USD", "sector": "sovereign", "country": "US"}}


class Exposure(unittest.TestCase):
    def test_hand_checked(self):
        e = exposures({"A": 0.4, "B": 0.2, "C": 0.3}, META)
        self.assertAlmostEqual(e["gross"], 0.9)
        self.assertAlmostEqual(e["cash"], 0.1)
        self.assertAlmostEqual(e["by_currency"]["USD"], 0.7)
        self.assertAlmostEqual(e["by_sector"]["tech"], 0.6)
        hhi = (0.4 / 0.9) ** 2 + (0.2 / 0.9) ** 2 + (0.3 / 0.9) ** 2
        self.assertAlmostEqual(e["concentration"]["hhi"], hhi)
        self.assertAlmostEqual(e["concentration"]["effective_n"], 1 / hhi)
        with self.assertRaises(ValueError):
            exposures({"Z": 0.1}, META)

    def test_vol_and_var(self):
        cov = {("A", "A"): 0.04, ("B", "B"): 0.09, ("A", "B"): 0.012}
        self.assertAlmostEqual(portfolio_vol({"A": 0.5, "B": 0.5}, cov), math.sqrt(0.25 * 0.04 + 0.25 * 0.09 + 2 * 0.25 * 0.012))
        r = [-0.05, -0.03, -0.01, 0.0, 0.01, 0.02, 0.02, 0.03, 0.04, 0.05]
        v = historical_var_es(r, 0.9)
        self.assertAlmostEqual(v["var"], 0.03)            # 9th smallest loss of 10 sorted losses
        self.assertAlmostEqual(v["es"], (0.03 + 0.05) / 2)
        self.assertTrue(v["small_sample"])


class ConstraintsT(unittest.TestCase):
    def test_violations_listed_not_fixed(self):
        c = Constraints("C1", max_weight=0.35, max_by_sector=0.5, max_by_currency={"USD": 0.6}, min_cash=0.05)
        w = {"A": 0.4, "B": 0.2, "C": -0.3}
        v = " | ".join(check(w, META, c))
        for s in ("short position", "A: |weight|", "sector tech"):
            self.assertIn(s, v)
        self.assertTrue(any("cash" in x for x in check({"A": 0.35, "B": 0.35, "C": 0.3}, META, c)))
        self.assertEqual(w, {"A": 0.4, "B": 0.2, "C": -0.3})
        self.assertEqual(check({"A": 0.3, "B": 0.2, "C": 0.3}, META, Constraints("C2", max_weight=0.35, max_by_sector=0.6)), [])


class Sizing(unittest.TestCase):
    def test_methods(self):
        self.assertEqual(Z.equal_weight(["A", "B"]), {"A": 0.5, "B": 0.5})
        iv = Z.inverse_vol({"A": 0.1, "B": 0.2})
        self.assertAlmostEqual(iv["A"], 2 / 3)
        cw = Z.cap_weights({"A": 0.6, "B": 0.3, "C": 0.1}, 0.4)
        self.assertAlmostEqual(cw["A"], 0.4)
        self.assertAlmostEqual(sum(cw.values()), 1.0)
        self.assertEqual({k: round(v, 12) for k, v in cw.items()}, {"A": 0.4, "B": 0.4, "C": 0.2})   # B overflows after the first pass
        cw2 = Z.cap_weights({"A": 0.5, "B": 0.5}, 0.3)
        self.assertAlmostEqual(sum(cw2.values()), 0.6)    # infeasible: shortfall stays in cash
        vt = Z.vol_target_scale({"A": 0.5, "B": 0.5}, 0.2, 0.1)
        self.assertAlmostEqual(vt["A"], 0.25)
        self.assertAlmostEqual(Z.kelly_fraction_binary(0.6, 1.0, 1.0), 0.2)
        self.assertEqual(Z.kelly_fraction_binary(0.4, 1.0), 0.0)

    def test_no_order_surface(self):
        import agent.portfolio as P
        import pkgutil
        names = [m.name for m in pkgutil.iter_modules(P.__path__)]
        self.assertNotIn("orders", names)
        self.assertNotIn("broker", names)


if __name__ == "__main__":
    unittest.main()
