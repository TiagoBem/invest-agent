import importlib.util
import unittest
from pathlib import Path

from agent.studies import fundamental_forecast as FF


def _firm(revs, restate=None):
    """revs: {fy: revenue}; each FY reported in its own 10-K filed Mar 1 of fy+1 with the prior year as comparative."""
    f = []
    for y, v in revs.items():
        filed = f"{y + 1}-03-01"
        f.append([f"{y}-01-01", f"{y}-12-31", v, filed, "10-K", f"a{y}"])
        if y - 1 in revs:
            pv = (restate or {}).get(y - 1, revs[y - 1])
            f.append([f"{y - 1}-01-01", f"{y - 1}-12-31", pv, filed, "10-K", f"a{y}"])
    return FF.Firm({"cik": 1, "name": "T", "facts": {"Revenues": f}})


class FundamentalForecastTests(unittest.TestCase):
    def test_row_is_point_in_time(self):
        rows = FF.rows_for(_firm({2015: 100e6, 2016: 110e6, 2017: 121e6}, restate={2016: 115e6}))
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual((r["end"], r["origin"], r["outcome_filed"]), ("2016-12-31", "2017-03-01", "2018-03-01"))
        self.assertAlmostEqual(r["g_t"], __import__("math").log(110 / 100))     # as filed at origin, not the restatement
        self.assertAlmostEqual(r["y_rev"], __import__("math").log(121 / 115))   # outcome on the t+1 filing's basis

    def test_small_firms_and_missing_years_dropped(self):
        self.assertEqual(FF.rows_for(_firm({2015: 1e6, 2016: 2e6, 2017: 3e6})), [])
        self.assertEqual(FF.rows_for(_firm({2015: 100e6, 2017: 121e6})), [])

    def test_vault_and_training_cut(self):
        rows = []
        for i in range(600):
            for y in range(2009, 2025):
                rows.append({"cik": i, "origin": f"{y}-03-01", "outcome_filed": f"{y + 1}-03-01", "g_t": 0.01 * (i % 7), "y_rev": 0.02,
                             "ln_size": 18.0, "roa": 0.05, "accruals": 0.0, "loss": 0.0, "issuance": 0.0, "buyback": 0.0})
        ev = FF.evaluate(rows, "rev")
        years = {x[0] for x in ev["RW"]}
        self.assertTrue(years <= set(range(2012, 2024)))
        self.assertNotIn(2024, years)
        s = FF.summarise(ev)
        self.assertLess(s["B2"]["rel_mae_vs_rw"], 0.01)       # constant target: median model is exact

    def test_t_cdf(self):
        self.assertAlmostEqual(FF.t_cdf(-2.201, 11), 0.025, places=3)
        self.assertAlmostEqual(FF.t_cdf(0.0, 5), 0.5, places=6)

    def test_holm(self):
        spec = importlib.util.spec_from_file_location("f1", Path(__file__).resolve().parents[1] / "scripts/study_fundamental_f1.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        self.assertEqual(m.holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
        self.assertEqual(len(m.SPECS), 10)


if __name__ == "__main__":
    unittest.main()
