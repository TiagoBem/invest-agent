"""Learning loop: scoring rules (hand-checked), maturity + explicit outcome states, diagnosis records,
pre-registered chronological OOS experiments, promotion gate, activation/rollback, degradation monitor."""
import math
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from agent.learning import scoring as S
from agent.learning.experiments import Experiments
from agent.learning.log import LearningError, LearningLog
from agent.learning.maturity import MaturityRule, evaluate_due, state
from agent.registry import Registry, RegistryError
from tests.helpers import TempBase
from tests.test_registry_v2 import v2


class Scoring(unittest.TestCase):
    def test_hand_checked(self):
        self.assertAlmostEqual(S.brier_loss(0.8, True), 0.04)
        self.assertAlmostEqual(S.log_loss(0.8, False), -math.log(0.2))
        self.assertAlmostEqual(S.interval_score(1, 3, 4, 0.2), 12)
        self.assertAlmostEqual(S.interval_score(1, 3, 2, 0.2), 2)
        self.assertAlmostEqual(S.interval_score(1, 3, 0, 0.2), 12)
        self.assertAlmostEqual(S.pinball(10, 0.9, 12), 1.8)
        self.assertAlmostEqual(S.pinball(10, 0.9, 8), 0.2)
        self.assertAlmostEqual(S.crps_ensemble([1, 2, 3], 2), 2 / 9)
        self.assertAlmostEqual(S.crps_gaussian(0, 1, 0), 2 / math.sqrt(2 * math.pi) - 1 / math.sqrt(math.pi))
        # Gaussian CRPS ~ large-ensemble CRPS (sanity, not a proof)
        import random
        r = random.Random(1)
        xs = [r.gauss(0, 1) for _ in range(600)]
        self.assertAlmostEqual(S.crps_ensemble(xs, 0.5), S.crps_gaussian(0, 1, 0.5), delta=0.03)
        for bad in [lambda: S.interval_score(3, 1, 2, 0.2), lambda: S.pinball(1, 1.0, 1), lambda: S.brier_loss(1.2, True)]:
            with self.assertRaises(ValueError):
                bad()

    def test_score_vs_baseline_and_no_invented_baseline(self):
        fc = {"scoring_method": "brier", "probability": 0.8, "baseline_forecast": {"probability": 0.5}}
        r = S.score_forecast(fc, True)
        self.assertAlmostEqual(r["score"], 0.04)
        self.assertAlmostEqual(r["baseline_score"], 0.25)
        self.assertAlmostEqual(r["skill_vs_baseline"], 0.21)
        r = S.score_forecast({"scoring_method": "brier", "probability": 0.8}, True)
        self.assertIsNone(r["baseline_score"])
        self.assertIn("not machine-readable", r["baseline_score_null_reason"])
        r = S.score_forecast({"scoring_method": "directional_accuracy", "direction": 1}, 0.0)
        self.assertIsNone(r["score"])
        self.assertTrue(r["tie"])


class Maturity(unittest.TestCase):
    def test_states_outcomes_and_no_duplicates(self):
        today = date.today()
        iso = lambda d: d.isoformat()
        with TempBase() as d:
            reg = Registry(Path(d) / "r.jsonl")
            log = LearningLog(Path(d) / "l.jsonl")
            base = dict(baseline_forecast={"probability": 0.5}, probability=0.8)
            f1 = reg.register_forecast("FC:SYN:1", v2(**base))
            f2 = reg.register_forecast("FC:SYN:2", v2(**base))
            f3 = reg.register_forecast("FC:SYN:3", v2(**base, evaluation_date=iso(today - timedelta(days=10)),
                                                       information_cutoff=f"{iso(today - timedelta(days=11))}T00:00:00+00:00"))
            f4 = reg.register_forecast("FC:SYN:4", v2(**base, evaluation_date=iso(today + timedelta(days=5))))
            outcomes = {f1["record_id"]: {"status": "observed", "value": True, "source_id": "synthetic"},
                        f2["record_id"]: {"status": "observed", "value": True, "source_id": "yahoo_chart"},
                        f3["record_id"]: {"status": "missing", "reason": "no validated price on evaluation date"}}
            acts = {a["forecast"]: a for a in evaluate_due(reg, iso(today), lambda f: outcomes.get(f["record_id"]), MaturityRule(), log)}
            self.assertEqual(acts[f1["record_id"]]["action"], "evaluated")
            self.assertEqual(acts[f2["record_id"]]["action"], "pending")
            self.assertEqual(acts[f2["record_id"]]["outcome_status"], "ambiguous")
            self.assertEqual(acts[f3["record_id"]]["outcome_status"], "missing")
            self.assertEqual(acts[f4["record_id"]]["state"], "open")
            evs = {e["forecast_record_id"]: e for e in reg.entries() if e["record_type"] == "evaluation"}
            self.assertAlmostEqual(evs[f1["record_id"]]["score"], 0.04)
            self.assertAlmostEqual(evs[f1["record_id"]]["baseline_score"], 0.25)
            self.assertIsNone(evs[f3["record_id"]]["outcome"])
            self.assertEqual(evs[f3["record_id"]]["maturity_rule"]["rule_id"], "mat/1")
            diag = {x["forecast_record_id"]: x["category"] for x in log.entries("diagnosis")}
            self.assertEqual(diag, {f1["record_id"]: "confident_right", f3["record_id"]: "unscorable_missing"})
            # second pass: nothing re-evaluated, forecasts untouched
            acts2 = evaluate_due(reg, iso(today), lambda f: outcomes.get(f["record_id"]), MaturityRule(), log)
            self.assertEqual(sum(a["action"] == "evaluated" for a in acts2), 0)
            self.assertEqual(reg.entries()[0], f1)
            self.assertTrue(reg.verify().ok and log.verify().ok)

    def test_new_scoring_methods_require_fields(self):
        with TempBase() as d:
            reg = Registry(Path(d) / "r.jsonl")
            for o in (dict(scoring_method="pinball"), dict(scoring_method="crps"), dict(scoring_method="directional_accuracy")):
                with self.assertRaises(RegistryError):
                    reg.register_forecast("FC:SYN:x", v2(**o))
            reg.register_forecast("FC:SYN:q", v2(scoring_method="pinball", quantiles={"0.1": 1, "0.9": 3}))

    def test_state_rule(self):
        fc = {"evaluation_date": "2026-10-10"}
        r = MaturityRule(settle_days=1, grace_days=7)
        self.assertEqual(state(fc, "2026-10-10", r), "open")
        self.assertEqual(state(fc, "2026-10-11", r), "matured")
        self.assertEqual(state(fc, "2026-10-17", r), "matured_past_grace")


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def cases(n, start, inc=0.25, cand=0.20, base=0.25, created=None):
    out = []
    for i in range(n):
        t = start + timedelta(days=i)
        out.append({"case_id": f"c{i}", "information_cutoff": t.isoformat(), "forecast_created_at": (created or t).isoformat(),
                    "incumbent_loss": inc, "candidate_loss": cand + (0.01 if i % 2 else -0.01), "baseline_loss": base})
    return out


CRIT = {"min_n": 30, "min_mean_improvement": 0.01, "ci_level": 0.95, "n_boot": 500, "seed": 7, "must_beat_baseline": True}


class ExperimentsPromotion(unittest.TestCase):
    def setUp(self):
        self.td = TempBase()
        self.d = self.td.__enter__()
        self.t0 = datetime(2026, 10, 1, tzinfo=timezone.utc)
        self.clock = Clock(self.t0)
        self.log = LearningLog(Path(self.d) / "l.jsonl", clock=self.clock)
        self.x = Experiments(self.log)

    def tearDown(self):
        self.td.__exit__(None, None, None)

    def declare(self, eid, **kw):
        a = dict(hypothesis="candidate lowers Brier", incumbent="cfg:A", candidate="cfg:B", scoring_method="brier",
                 train_end="2026-09-30T00:00:00+00:00", test_start="2026-10-02T00:00:00+00:00", criteria=dict(CRIT))
        a.update(kw)
        return self.x.declare(eid, **a)

    def test_declaration_rules(self):
        with self.assertRaises(LearningError):
            self.declare("E0", test_start="2026-09-01T00:00:00+00:00")       # not chronological
        with self.assertRaises(LearningError):
            self.declare("E0", criteria={"min_n": 1})                         # incomplete criteria
        with self.assertRaises(LearningError):
            self.declare("E0", candidate="cfg:A")
        self.declare("E1")
        with self.assertRaises(LearningError):
            self.declare("E1")

    def test_pass_promote_activate_rollback_monitor(self):
        self.declare("E1")
        start = datetime(2026, 10, 3, tzinfo=timezone.utc)
        early = cases(5, datetime(2026, 9, 1, tzinfo=timezone.utc))                      # before test window
        stale = cases(3, start, created=datetime(2026, 9, 20, tzinfo=timezone.utc))       # made before declaration
        r = self.x.evaluate("E1", cases(40, start) + early + stale)
        self.assertTrue(r["passed"], r["reasons"])
        self.assertEqual(r["n"], 40)
        self.assertEqual(r["excluded"], {"before_test_start": 5, "created_before_declaration": 3, "incomplete": 0})
        self.assertAlmostEqual(r["mean_improvement"], 0.05)
        with self.assertRaises(LearningError):
            self.x.evaluate("E1", cases(40, start))                                       # no second look
        with self.assertRaises(LearningError):
            self.x.activate("cfg:A", approved_by="")
        self.x.activate("cfg:A", approved_by="test-owner", initial_reason="incumbent at start")
        with self.assertRaises(LearningError):
            self.x.activate("cfg:C", approved_by="test-owner")                           # never promoted
        self.x.promote("E1")
        a = self.x.activate("cfg:B", approved_by="test-owner")
        self.assertEqual((a["previous"], a["basis"]), ("cfg:A", "E1"))
        m = self.x.monitor([0.4] * 25, reference_mean_loss=0.2)
        self.assertEqual(m["status"], "degraded")
        self.assertIn("rollback to cfg:A", m["recommended_action"])
        self.assertEqual(self.x.active()["config_id"], "cfg:B")                          # never automatic
        self.assertEqual(self.x.monitor([0.4] * 5, 0.2)["status"], "insufficient_data")
        with self.assertRaises(LearningError):
            self.x.rollback("cfg:Z", "bad", "test-owner")
        rb = self.x.rollback("cfg:A", "degradation alert", "test-owner")
        self.assertEqual((rb["kind"], self.x.active()["config_id"]), ("rollback", "cfg:A"))
        types = [e["record_type"] for e in self.log.entries()]
        self.assertEqual(types, ["experiment", "experiment_result", "active_config", "promotion", "active_config",
                                 "monitor_check", "monitor_check", "active_config"])
        self.assertTrue(self.log.verify().ok)

    def test_fail_paths(self):
        self.declare("E2")
        start = datetime(2026, 10, 3, tzinfo=timezone.utc)
        r = self.x.evaluate("E2", cases(10, start))
        self.assertFalse(r["passed"])
        self.assertTrue(any("min_n" in s for s in r["reasons"]))
        with self.assertRaises(LearningError):
            self.x.promote("E2")
        self.declare("E3")
        r = self.x.evaluate("E3", cases(40, start, cand=0.26, base=0.25, inc=0.30))      # beats incumbent, not baseline
        self.assertFalse(r["passed"])
        self.assertIn("candidate does not beat the simple baseline", r["reasons"])
        self.declare("E4")
        r = self.x.evaluate("E4", [])
        self.assertEqual(r["reasons"], ["no eligible out-of-sample cases"])


if __name__ == "__main__":
    unittest.main()
