"""Hypothesis factory: registry discipline, PIT view, engine costs, walk-forward isolation, multiple-testing
calibration, decision gates, error table. SYNTHETIC data only (labelled); real results live in reports/."""
import random
import tempfile
import unittest
from pathlib import Path

from agent.hypotheses import catalogue, decision as DE, errors as ER, metrics as MX, multiple_testing as MT
from agent.hypotheses.engine import LookAhead, View, backtest, walk_forward
from agent.hypotheses.registry import HypothesisRegistry, RegistryError
from agent.hypotheses.spec import HypothesisSpec
from agent.hypotheses.strategies import SIGNALS


def spec(i="H-T1", grid=None):
    return HypothesisSpec(i, 1, "rates_duration", "synthetic thesis", "monthly", ("A",), "enter", "exit", ("r",),
                          {"bps_per_unit_turnover": 10}, ("inval",), ("synthetic",), "bh", grid or {"x": [1, 2]}, "tsmom_10y")


def panel(n=200, seed=1, drift=0.0):
    rng = random.Random(seed)
    r = [None] + [rng.gauss(drift, 0.02) for _ in range(n - 1)]
    return {"months": [f"{2000 + k // 12}-{k % 12 + 1:02d}" for k in range(n)], "ret": {"10Yr": r, "2Yr": r},
            "cash": [None] + [0.002] * (n - 1), "y_sig": {"10Yr": [0.05] * n, "3Mo": [0.02] * n, "2Yr": [0.03] * n},
            "y_end": {"10Yr": [0.05] * n, "3Mo": [0.02] * n, "2Yr": [0.03] * n}}


class Registry(unittest.TestCase):
    def test_discipline(self):
        with tempfile.TemporaryDirectory() as d:
            reg = HypothesisRegistry(Path(d) / "r.jsonl")
            with self.assertRaises(RegistryError):
                reg.record_trial("H-T1", {}, {}, "c")                       # trial before registration
            reg.register(spec())
            reg.register(spec())                                            # idempotent
            with self.assertRaises(RegistryError):
                reg.register(spec(grid={"x": [3]}))                          # changed spec, same id
            reg.record_trial("H-T1", {"x": 1}, {}, "c")
            reg.record_trial("H-T1", {"x": 2}, {}, "c")
            self.assertEqual(len(reg.trials("H-T1")), 2)
            with self.assertRaises(RegistryError):
                reg.record_trial("H-T1", {}, {}, "c", window="holdout")
            reg.touch_holdout("H-T1", "gates passed", {"x": 1}, ["2024-10", "2026-09"])
            with self.assertRaises(RegistryError):
                reg.touch_holdout("H-T1", "again", {"x": 1}, [])             # one touch only
            with self.assertRaises(RegistryError):
                reg.record_trial("H-T1", {"x": 3}, {}, "c")                  # no tuning after the touch
            reg.record_holdout_result("H-T1", {}, False, "rule")
            self.assertEqual(reg.counts(), {"hypotheses": 1, "trials": 2, "holdout_touches": 1})
            self.assertTrue(reg.verify().ok)

    def test_blocked_spec_needs_reason(self):
        with self.assertRaises(ValueError):
            HypothesisSpec("H-X", 1, "equity", "t", "m", (), "e", "x", (), {}, ("i",), (), "b", status="blocked")
        self.assertTrue(all(s.status == "blocked" and s.blocked_by for s in catalogue.BLOCKED))
        self.assertEqual(len({s.hypothesis_id for s in catalogue.BATCH1}), len(catalogue.BATCH1))


class PointInTime(unittest.TestCase):
    def test_view_refuses_lookahead(self):
        v = View(panel(), 50)
        v.ret("ret", "10Yr", 48)
        with self.assertRaises(LookAhead):
            v.ret("ret", "10Yr", 49)                                       # month i-1 not complete
        with self.assertRaises(LookAhead):
            v.level("y_end", "10Yr", 49)

    def test_signal_cannot_see_current_month(self):
        p = panel()
        def peek(v, prm):
            return {"10Yr": 1.0 if v.p["ret"]["10Yr"][v.i] > 0 else 0.0}   # deliberate cheat via raw panel
        honest = backtest(p, ["10Yr"], lambda a, i: p["ret"][a][i], lambda i: p["cash"][i], SIGNALS["tsmom_10y"],
                          {"lookback": 3}, 10, 200, 0)
        cheat = backtest(p, ["10Yr"], lambda a, i: p["ret"][a][i], lambda i: p["cash"][i], peek, {}, 10, 200, 0)
        self.assertGreater(MX.sharpe(cheat["net"]), 2)                    # the harness would reveal cheating as absurd SR
        self.assertLess(abs(MX.sharpe([a - b for a, b in zip(honest["net"], honest["rf"])]) or 0), 1.5)


class Engine(unittest.TestCase):
    def test_costs_and_cash(self):
        p = panel()
        flip = lambda v, prm: {"10Yr": float(v.i % 2)}                      # noqa: E731
        r = backtest(p, ["10Yr"], lambda a, i: p["ret"][a][i], lambda i: p["cash"][i], flip, {}, 2, 12, 50)
        for g, n, t in zip(r["gross"], r["net"], r["turnover"]):
            self.assertAlmostEqual(g - n, t * 50 / 1e4)
        self.assertAlmostEqual(r["gross"][0], p["cash"][2])                 # weight 0 (i=2) -> cash return

    def test_walk_forward_uses_only_training(self):
        seen = []
        def run(g, i0, i1):
            seen.append((g["x"], i0, i1))
            return {"net": [0.01 * g["x"]] * (i1 - i0), "gross": [0] * (i1 - i0), "rf": [0] * (i1 - i0),
                    "turnover": [0] * (i1 - i0), "weights": [{}] * (i1 - i0), "months": list(range(i0, i1))}
        wf = walk_forward(run, [{"x": 1}, {"x": 2}], 0, 300, train_min=120, test_len=36, purge=1, embargo=1)
        tests = [s["test"] for s in wf["selections"]]
        self.assertEqual(tests[0], [120, 156])
        for s in wf["selections"]:
            self.assertLessEqual(s["train"][1], s["test"][0] - 2)            # purge + embargo gap
        self.assertEqual(wf["months"], list(range(120, 300)))


class MultipleTesting(unittest.TestCase):
    def test_null_family_not_rejected(self):
        rng = random.Random(4)
        d = [[rng.gauss(0, 0.02) for _ in range(240)] for _ in range(8)]
        self.assertGreater(MT.hansen_spa(d, n_boot=500)["p_value"], 0.05)
        self.assertGreater(MT.white_reality_check(d, n_boot=500)["p_value"], 0.05)
        self.assertTrue(all(x["p_adj"] > 0.05 for x in MT.romano_wolf(d, n_boot=500)))

    def test_real_edge_detected(self):
        rng = random.Random(5)
        d = [[rng.gauss(0, 0.02) for _ in range(240)] for _ in range(7)] + [[rng.gauss(0.008, 0.02) for _ in range(240)]]
        self.assertLess(MT.hansen_spa(d, n_boot=500)["p_value"], 0.05)
        rw = MT.romano_wolf(d, n_boot=500)
        self.assertLess(rw[-1]["p_adj"], 0.05)
        self.assertGreater(min(x["p_adj"] for x in rw[:-1]), 0.05)

    def test_rw_monotone(self):
        rng = random.Random(6)
        d = [[rng.gauss(0.002 * k, 0.02) for _ in range(200)] for k in range(5)]
        rw = MT.romano_wolf(d, n_boot=300)
        order = sorted(range(5), key=lambda k: -rw[k]["t"])
        ps = [rw[k]["p_adj"] for k in order]
        self.assertEqual(ps, sorted(ps))


class Decision(unittest.TestCase):
    def test_wait_unless_all_gates(self):
        rng = random.Random(7)
        good = [rng.gauss(0.01, 0.01) for _ in range(180)]
        c = {"id": "A", "net": good, "bench": [0.0] * 180, "mt_pass": True, "dsr": 0.99, "stress_active_ann": 0.05,
             "holdout_passed": True, "data_quality": 1.0}
        bad = dict(c, id="B", holdout_passed=None)
        r = DE.rank([c, bad])
        self.assertEqual(r[0]["decision"], "candidate_for_paper_tracking")
        self.assertEqual(r[1]["decision"], "wait / do not invest")
        self.assertIn("holdout_passed", r[1]["failed_gates"])
        self.assertLess(r[0]["scenario_12m_active"]["p05"], r[0]["scenario_12m_active"]["p95"])
        self.assertTrue(DE.overall([r[1]]).startswith("WAIT"))


class Equity(unittest.TestCase):
    def test_equity_momentum_fixture(self):
        # SYNTHETIC fixture: ticker A trends up, B flat, C down; the blocked equity spec's signal picks A
        n = 30
        p = {"months": list(range(n)), "tickers": ["A", "B", "C"],
             "ret": {"A": [None] + [0.02] * (n - 1), "B": [None] + [0.0] * (n - 1), "C": [None] + [-0.02] * (n - 1)}}
        w = SIGNALS["eq_xs_momentum"](View(p, 20), {"lookback": 12, "n": 1})
        self.assertEqual(w, {"A": 1.0})


class ErrorTable(unittest.TestCase):
    def test_from_registries(self):
        with tempfile.TemporaryDirectory() as d:
            reg = HypothesisRegistry(Path(d) / "studies/hypotheses/registry.jsonl")
            reg.register(spec())
            reg.record_trial("H-T1", {"x": 1}, {}, "c")
            reg.record_verdict("H-T1", "rejected_in_development", {"failed_gates": ["dsr_ge_0.95"]})
            t = ER.table(Path(d))
            self.assertEqual(t["hypotheses"]["rates_duration"]["failed:dsr_ge_0.95"], 1)
            self.assertEqual(t["sources"], {})


class StaticGuards(unittest.TestCase):
    def test_signals_use_view_accessors_only(self):
        import inspect
        for name, fn in SIGNALS.items():
            src = inspect.getsource(fn).replace('v.p["tickers"]', "")
            self.assertNotIn("v.p[", src, f"{name} reads the raw panel")
            self.assertNotIn("v.i]", src, f"{name} indexes the current month")

    def test_bond_approximation_close_to_exact_repricing(self):
        from agent.analytics.rates_scenarios import par_price
        from agent.hypotheses.data import duration_convexity
        D, C = duration_convexity(0.05, 10.0)
        self.assertAlmostEqual(D, 7.79, places=1)
        for dy in (-0.01, -0.0025, 0.0025, 0.01):
            exact = par_price(0.05 + dy, 0.05, 10.0) / 100 - 1
            approx = -D * dy + 0.5 * C * dy * dy
            self.assertLess(abs(exact - approx), 5e-4)
