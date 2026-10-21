import unittest

from agent.backtest import corporate_actions as CA, fx as FX, validation as V


class CorporateActions(unittest.TestCase):
    ROWS = [{"date": "2026-01-02", "close": 100.0}, {"date": "2026-01-05", "close": 102.0},
            {"date": "2026-01-06", "close": 51.5}, {"date": "2026-01-07", "close": 50.0}]

    def test_split_is_not_a_crash(self):
        tr = CA.total_returns(self.ROWS, [{"date": "2026-01-06", "type": "split", "ratio": 2.0}])
        self.assertAlmostEqual(tr[1][1], 51.5 * 2 / 102 - 1)        # +0.98 %, not -49.5 %
        self.assertEqual(CA.unexplained_jumps(self.ROWS, [{"date": "2026-01-06", "type": "split", "ratio": 2.0}]), [])
        self.assertEqual([d for d, _ in CA.unexplained_jumps(self.ROWS, [])], ["2026-01-06"])   # missing split flagged

    def test_dividend_counts_in_total_not_price_return(self):
        acts = [{"date": "2026-01-07", "type": "dividend", "amount": 1.5}, {"date": "2026-01-06", "type": "split", "ratio": 2.0}]
        tr = dict(CA.total_returns(self.ROWS, acts))
        pr = dict(CA.price_return_only(self.ROWS, acts))
        self.assertAlmostEqual(tr["2026-01-07"], (50 + 1.5) / 51.5 - 1)
        self.assertAlmostEqual(pr["2026-01-07"], 50 / 51.5 - 1)

    def test_back_adjusted_reproduces_total_returns(self):
        acts = [{"date": "2026-01-06", "type": "split", "ratio": 2.0}, {"date": "2026-01-07", "type": "dividend", "amount": 1.5}]
        adj = CA.back_adjusted(self.ROWS, acts)
        self.assertEqual(adj[-1]["close"], 50.0)
        for (d, r), a, b in zip(CA.total_returns(self.ROWS, acts), adj, adj[1:]):
            self.assertAlmostEqual(b["close"] / a["close"] - 1, r)

    def test_bad_inputs_refused(self):
        with self.assertRaises(ValueError):
            CA.total_returns(self.ROWS, [{"date": "2026-02-01", "type": "split", "ratio": 2}])
        with self.assertRaises(ValueError):
            CA.total_returns(self.ROWS, [{"date": "2026-01-06", "type": "merger", "ratio": 2}])


class Currency(unittest.TestCase):
    FX = {"2026-01-02": 1.10, "2026-01-05": 1.12}            # USD per EUR

    def test_conversion_uses_last_rate_on_or_before(self):
        out = FX.convert_series({"2026-01-05": 112.0, "2026-01-06": 112.0}, self.FX)
        self.assertAlmostEqual(out["2026-01-05"]["value"], 100.0)
        self.assertEqual(out["2026-01-06"]["fx_date"], "2026-01-05")

    def test_stale_and_missing_refused(self):
        with self.assertRaises(FX.StaleFX):
            FX.rate_at(self.FX, "2026-01-20")
        with self.assertRaises(FX.StaleFX):
            FX.rate_at(self.FX, "2025-12-31")

    def test_base_currency_return(self):
        # USD asset +10 %, USD weakens 1.10 -> 1.21 USD/EUR: EUR investor return = 1.1 * 1.10/1.21 - 1 = 0
        self.assertAlmostEqual(FX.base_currency_return(0.10, 1.10, 1.21), 0.0)


class TemporalValidation(unittest.TestCase):
    def test_walk_forward_ordering_and_gap(self):
        sp = V.walk_forward(20, train=8, test=4, gap=2)
        self.assertEqual(len(sp), 2)                               # test windows [10,14) and [14,18)
        for tr, te in sp:
            self.assertEqual(min(te) - max(tr), 3)                # gap of two samples
        exp = V.walk_forward(20, train=8, test=4, expanding=True)
        self.assertEqual(exp[-1][0][0], 0)

    def test_purged_kfold_has_no_leakage(self):
        sp = V.purged_kfold(100, 5, label_horizon=5, embargo=3)
        self.assertEqual(V.leakage(sp, 5), [])
        naive = V.purged_kfold(100, 5, label_horizon=0, embargo=0)
        self.assertTrue(V.leakage(naive, 5))                       # unpurged folds leak with a 5-step label
        tr, te = sp[1]
        self.assertNotIn(19, tr)                                    # purged (19+5 >= 20)
        self.assertNotIn(40, tr); self.assertNotIn(42, tr); self.assertIn(43, tr)   # embargo of 3 after test [20,40)
