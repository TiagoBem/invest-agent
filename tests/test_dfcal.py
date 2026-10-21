import unittest
from types import SimpleNamespace as NS

from agent.studies import daily_rules_backtest as B


def mk(sid, d, v, pub=None):
    return NS(series_id=sid, value=v, observation_time=d + "T14:15:00+01:00", publication_time=pub or d + "T16:00:00+01:00", snapshot_id="S")


class T(unittest.TestCase):
    def test_interval_score(self):
        self.assertAlmostEqual(B.interval_score(1, 2, 1.5), 1)
        self.assertAlmostEqual(B.interval_score(1, 2, 2.5), 1 + 10 * 0.5)

    def test_outcome_last_le(self):
        s = [("2020-01-01", 1), ("2020-01-03", 2)]
        self.assertEqual(B.outcome(s, "2020-01-02"), ("2020-01-01", 1))
        self.assertIsNone(B.outcome(s, "2019-12-31"))

    def test_fx_no_lookahead_and_eval_cut(self):
        import math
        days = list(B.weekdays("2020-01-01", "2020-12-31"))
        obs = [mk("FX:EURUSD", d, 1.1 * math.exp(0.001 * ((i * 7) % 5 - 2))) for i, d in enumerate(days)]
        C = B.fx_cases(obs, "2020-04-01", "2020-12-31", eval_to="2020-10-31")
        self.assertTrue(C)
        self.assertTrue(all(c["max_input_date"] < c["as_of"] < c["y_date"] <= c["ev"] <= "2020-10-31" for c in C))

    def test_rates_ytd_window(self):
        days = list(B.weekdays("2019-01-01", "2020-06-30"))
        obs = [mk("UST:PAR:10Yr", d, 2 + 0.01 * (i % 3), pub=d + "T23:00:00-05:00") for i, d in enumerate(days)]
        C = B.rates_cases(obs, "2019-01-01", "2020-05-31", eval_to="2020-06-30")
        self.assertTrue(all(c["max_input_date"][:4] == c["as_of"][:4] for c in C))
        self.assertFalse(any(c["as_of"] <= "2019-02-12" for c in C))

    def test_pass_rules(self):
        self.assertFalse(B.pass_fx({"coverage_model": 0.7, "is_diff": -1, "is_diff_ci95": [-2, -0.5], "years_better": 10, "years": 10}))
        self.assertTrue(B.pass_rates({"diff": -0.01, "diff_ci95": [-0.02, -0.001], "years_better": 8, "years": 10}))


if __name__ == "__main__":
    unittest.main()
