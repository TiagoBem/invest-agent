"""Backtest correctness v1 (synthetic, known answers): accounting invariants, execution timing, block bootstrap,
same-data benchmark, survivorship control. Not evidence that any strategy works."""
import random
import unittest

from agent.backtest import stats as ST
from agent.backtest.benchmark import static_weights_benchmark
from agent.backtest.costs import CostModel
from agent.backtest.invariants import check
from agent.backtest.simulator import run
from agent.backtest.universe import check_no_survivorship, universe
from tests.test_backtest import cal, store


def prices(seed, n, drift=0.0005, vol=0.01):
    r = random.Random(seed)
    p = [100.0]
    for _ in range(n - 1):
        p.append(p[-1] * (1 + drift + r.gauss(0, vol)))
    return p


class Invariants(unittest.TestCase):
    def setUp(self):
        self.c = cal(60)
        self.s = store({"A": prices(1, 60), "B": prices(2, 60)}, self.c)

    def strat(self, view, t, w):
        i = self.c.index(t)
        return {"A": 0.6, "B": 0.3} if i % 10 == 0 else ({"A": 0.2, "B": 0.7} if i % 10 == 5 else None)

    def test_invariants_hold_with_costs_and_cash_rate(self):
        r = run(self.s, self.c, ["A", "B"], self.strat, CostModel(5, 2, 1, min_commission=0.0001), cash_rate_daily=0.0001)
        self.assertEqual(check(r), [])
        self.assertGreater(len(r.trades), 4)
        self.assertTrue(all(t["decided_on"] < t["date"] for t in r.trades))

    def test_tampering_is_detected(self):
        r = run(self.s, self.c, ["A", "B"], self.strat, CostModel(5))
        r.equity[10] += 0.01
        r.trades[0]["decided_on"] = r.trades[0]["date"]
        r.costs[3] += 0.5
        v = " ".join(check(r))
        for code in ("I1", "I2", "I5", "I3"):
            self.assertIn(code, v)

    def test_fill_is_next_bar_close(self):
        c = cal(3)
        s = store({"A": [100, 50, 200]}, c)
        r = run(s, c, ["A"], lambda v, t, w: {"A": 1.0} if t == c[0] else None, CostModel())
        self.assertEqual(r.trades[0]["price"], 50)          # filled at day-1 close, not at the decision-day 100
        self.assertAlmostEqual(r.equity[2], 4.0)
        self.assertEqual(check(r), [])


class Bootstrap(unittest.TestCase):
    def test_block_ci_wider_than_iid_under_autocorrelation(self):
        rng = random.Random(3)
        x, r = 0.0, []
        for _ in range(500):
            x = 0.9 * x + rng.gauss(0, 0.01)
            r.append(0.0005 + x)
        iid = ST.bootstrap_sharpe_ci(r, n_boot=400, seed=1)
        blk = ST.block_bootstrap_sharpe_ci(r, block_len=25, n_boot=400, seed=1)
        self.assertGreater(blk["hi"] - blk["lo"], 1.5 * (iid["hi"] - iid["lo"]))
        self.assertEqual(blk["block_len"], 25)
        self.assertIsNone(ST.block_bootstrap_sharpe_ci(r[:5])["lo"])


class Benchmarks(unittest.TestCase):
    def test_same_data_benchmark_known_answer(self):
        c = cal(4)
        s = store({"A": [100, 100, 110, 121], "B": [50, 50, 50, 50]}, c)
        b = static_weights_benchmark(s, c, {"A": 0.5, "B": 0.5}, CostModel())
        self.assertAlmostEqual(b.equity[-1], 0.5 * 1.21 + 0.5)
        self.assertEqual(check(b), [])
        rb = static_weights_benchmark(s, c, {"A": 0.5, "B": 0.5}, CostModel(), rebalance_every=1)
        self.assertGreater(len(rb.trades), len(b.trades))
        self.assertEqual(check(rb), [])


class Survivorship(unittest.TestCase):
    M = {"A": {"listed_from": "2020-01-01T00:00:00+00:00", "delisted_at": None},
         "D": {"listed_from": "2020-01-01T00:00:00+00:00", "delisted_at": "2021-06-01T00:00:00+00:00"},
         "N": {"listed_from": "2022-01-01T00:00:00+00:00", "delisted_at": None}}

    def test_universe_and_detection(self):
        self.assertEqual(universe(self.M, "2021-01-01T00:00:00+00:00"), ["A", "D"])
        self.assertEqual(universe(self.M, "2023-01-01T00:00:00+00:00"), ["A", "N"])
        ok = {"2021-01-01T00:00:00+00:00": ["A", "D"], "2023-01-01T00:00:00+00:00": ["A", "N"]}
        self.assertEqual(check_no_survivorship(ok, self.M), [])
        bad = {"2021-01-01T00:00:00+00:00": ["A", "N"]}        # survivors-only + future listing
        v = check_no_survivorship(bad, self.M)
        self.assertTrue(any("N not listed" in x for x in v))
        self.assertTrue(any("D was listed but excluded" in x for x in v))


if __name__ == "__main__":
    unittest.main()
