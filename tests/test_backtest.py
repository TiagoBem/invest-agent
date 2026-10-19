"""Backtesting v0 validated on SYNTHETIC data with known answers.
These tests show the machinery computes what it claims; they are NOT evidence
that any strategy is profitable."""
import math
import random
import unittest
from datetime import date, timedelta
from pathlib import Path

from agent.backtest import stats as ST
from agent.backtest.costs import CostModel
from agent.backtest.experiments import ExperimentError, ExperimentRegistry
from agent.backtest.simulator import run
from agent.core.observations import Observation
from agent.core.pit import LeakageError, PointInTimeStore
from tests.helpers import TempBase


def cal(n, start=date(2025, 1, 1)):
    return [f"{start + timedelta(days=i)}T21:00:00+00:00" for i in range(n)]


def store(series: dict, calendar):
    obs = []
    for inst, prices in series.items():
        for t, p in zip(calendar, prices):
            obs.append(Observation(inst, "close", p, "USD", "USD", "daily", t, t, t, None, "synthetic", None))
    return PointInTimeStore(obs)


def buy_once(view, t, w):
    return {"A": 1.0} if all(v == 0 for v in w.values()) else None


class Simulator(unittest.TestCase):
    def test_buy_and_hold_known_answer_with_costs(self):
        c = cal(4)
        s = store({"A": [100, 110, 121, 133.1]}, c)
        r = run(s, c, ["A"], buy_once, CostModel(commission_bps=10))
        # decision at day0, filled at day1 close (110): cost 0.001 on notional 1.0
        self.assertAlmostEqual(r.equity[1], 0.999)
        self.assertAlmostEqual(r.equity[2], 1.1 - 0.001)
        self.assertAlmostEqual(r.equity[3], 1.21 - 0.001)
        self.assertAlmostEqual(sum(r.costs), 0.001)
        self.assertEqual(len(r.trades), 1)
        self.assertEqual(r.trades[0]["date"], c[1])
        self.assertAlmostEqual(r.turnover[0], 1.0)

    def test_zero_cost_model_default_and_min_commission(self):
        self.assertEqual(CostModel().cost(1e6), 0.0)
        self.assertEqual(CostModel(commission_bps=1, min_commission=5).cost(1000), 5)
        self.assertAlmostEqual(CostModel(1, 2, 3).cost(-10_000), 6.0)

    def test_lookahead_is_refused(self):
        c = cal(3)
        s = store({"A": [1, 2, 3]}, c)

        def cheat(view, t, w):
            i = c.index(t)
            view.get("A", "close", c[i + 1])   # tomorrow's close
            return None
        with self.assertRaises(LeakageError):
            run(s, c, ["A"], cheat, CostModel())

    def test_fills_strictly_after_decisions(self):
        c = cal(10)
        rng = random.Random(1)
        s = store({"A": [100 * (1 + 0.01 * i) for i in range(10)]}, c)
        decisions = []

        def flip(view, t, w):
            decisions.append(t)
            return {"A": rng.choice([0.0, 1.0])}
        r = run(s, c, ["A"], flip, CostModel())
        for tr in r.trades:
            self.assertGreater(tr["date"], decisions[c.index(tr["date"]) - 1] if c.index(tr["date"]) else "")
            self.assertIn(c[c.index(tr["date"]) - 1], decisions)

    def test_rebalance_turnover_two_assets(self):
        c = cal(3)
        s = store({"A": [100, 100, 200], "B": [100, 100, 100]}, c)
        r = run(s, c, ["A", "B"], lambda v, t, w: {"A": 0.5, "B": 0.5}, CostModel())
        # day1: buy 0.5/0.5 (turnover 1.0). day2: A doubles -> weights 2/3,1/3; rebalance at day2 close:
        # equity 1.5, target 0.75 each -> trade 0.25 in each -> turnover 0.5/1.5
        self.assertAlmostEqual(r.turnover[0], 1.0)
        self.assertAlmostEqual(r.turnover[1], 0.5 / 1.5)
        self.assertAlmostEqual(r.equity[-1], 1.5)

    def test_gross_limit_and_unknown_instrument(self):
        c = cal(3)
        s = store({"A": [1, 1, 1]}, c)
        with self.assertRaises(ValueError):
            run(s, c, ["A"], lambda v, t, w: {"A": 1.5}, CostModel())
        with self.assertRaises(ValueError):
            run(s, c, ["A"], lambda v, t, w: {"B": 1.0}, CostModel())


class Stats(unittest.TestCase):
    def test_drawdown_sharpe_sortino(self):
        self.assertAlmostEqual(ST.max_drawdown([1, 1.2, 0.9, 1.0]), -0.25)
        self.assertAlmostEqual(ST.sharpe([0.02, 0.0], ppy=1), 0.01 / math.sqrt(0.0002))
        self.assertAlmostEqual(ST.sharpe([0.01, -0.01, 0.01, -0.01]), 0.0)
        self.assertIsNone(ST.sharpe([0.01, 0.01]))          # zero variance -> undefined, not infinite
        self.assertAlmostEqual(ST.sortino([0.02, -0.01], ppy=1), 0.005 / math.sqrt(0.0001 / 2))
        self.assertIsNone(ST.sortino([0.01, 0.02]))

    def test_expected_max_sharpe_and_dsr(self):
        self.assertAlmostEqual(ST.expected_max_sharpe(10, 1.0), 1.5745, places=3)
        self.assertEqual(ST.expected_max_sharpe(1, 1.0), 0.0)
        rng = random.Random(7)
        r = [rng.gauss(0.0005, 0.01) for _ in range(500)]
        one = ST.deflated_sharpe(r, 1, 0.0)
        many = ST.deflated_sharpe(r, 100, 0.05 ** 2)
        sr = one["sr_pp"]
        sk, ku = ST.moments(r)
        self.assertAlmostEqual(one["dsr"], ST.probabilistic_sharpe(sr, 0.0, 500, sk, ku))
        self.assertLess(many["dsr"], one["dsr"])

    def test_multiple_testing_on_pure_noise(self):
        """20 random-signal 'strategies' on a zero-drift random walk: the best
        in-sample Sharpe looks positive, the deflated Sharpe does not confirm it."""
        rng = random.Random(42)
        n = 300
        c = cal(n)
        p = [100.0]
        for _ in range(n - 1):
            p.append(p[-1] * (1 + rng.gauss(0, 0.01)))
        s = store({"A": p}, c)
        srs, best = [], None
        for k in range(20):
            sr_rng = random.Random(1000 + k)
            res = run(s, c, ["A"], lambda v, t, w, g=sr_rng: {"A": g.choice([0.0, 1.0])}, CostModel())
            m = ST.summary(res)
            spp = ST.sharpe(res.returns, ppy=1)
            srs.append(spp)
            if best is None or spp > best[0]:
                best = (spp, res)
        from statistics import pvariance
        self.assertGreater(best[0], 0)
        d = ST.deflated_sharpe(best[1].returns, 20, pvariance(srs))
        self.assertLess(d["dsr"], 0.95)
        self.assertTrue(m["sample_size_warning"])

    def test_summary_with_benchmark_and_ci(self):
        c = cal(30)
        rng = random.Random(3)
        p = [100.0]
        for _ in range(29):
            p.append(p[-1] * (1 + rng.gauss(0.001, 0.01)))
        s = store({"A": p}, c)
        res = run(s, c, ["A"], buy_once, CostModel())
        bench = [0.0] + [p[i + 1] / p[i] - 1 for i in range(1, 29)]
        m = ST.summary(res, benchmark_returns=bench)
        self.assertAlmostEqual(m["benchmark"]["excess_total_return"], 0.0, places=12)
        self.assertLessEqual(m["sharpe_ci95"]["lo"], m["sharpe"])
        self.assertGreaterEqual(m["sharpe_ci95"]["hi"], m["sharpe"])
        self.assertEqual(ST.bootstrap_sharpe_ci(res.returns), ST.bootstrap_sharpe_ci(res.returns))  # seeded


class Experiments(unittest.TestCase):
    def test_declare_first_and_count_trials(self):
        with TempBase() as d:
            er = ExperimentRegistry(Path(d) / "exp.jsonl")
            with self.assertRaises(ExperimentError):
                er.record_run("E1", {}, "in_sample", {}, "c")
            with self.assertRaises(ExperimentError):
                er.declare("E0", "h", "rule", ["2020-01-01", "2022-12-31"], ["2022-06-01", "2023-12-31"], "x", True)
            er.declare("E1", "random signals do not beat buy-and-hold", "DSR>0.95 out of sample",
                       ["2020-01-01", "2022-12-31"], ["2023-01-01", "2023-12-31"], "synthetic", True)
            for k in range(3):
                er.record_run("E1", {"seed": k}, "in_sample", {"sharpe_pp": 0.01 * k}, "c")
            er.record_run("E1", {"seed": 2}, "out_of_sample", {"sharpe_pp": -0.01}, "c")
            with self.assertRaises(ExperimentError):
                er.record_run("E1", {"seed": 9}, "in_sample", {}, "c")
            dsc = er.disclosure("E1")
            self.assertEqual((dsc["n_trials"], dsc["n_out_of_sample_runs"]), (4, 1))
            self.assertTrue(er.verify().ok)


if __name__ == "__main__":
    unittest.main()
