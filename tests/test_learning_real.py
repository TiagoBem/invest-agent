"""Plumbing test for the real-registry wiring with a temp registry. Synthetic outcomes: NOT learning evidence."""
import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from agent.learning import real as RL
from agent.learning.log import LearningLog
from agent.learning.maturity import evaluate_due
from agent.registry import Registry


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class RealWiring(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d)

    def _fc(self, reg, day: date, p):
        cut = datetime(day.year, day.month, day.day, 9, tzinfo=timezone.utc).isoformat()
        ev = (day + timedelta(days=30)).isoformat()
        body = {"forecast_schema": "forecast/2", "reference_price": None, "expected_outcome": None,
                "expected_outcome_null_reason": "binary", "price_interval": None, "price_interval_null_reason": "binary",
                "code_git_commit": "test", "code_version": "test", "model_version": None, "model_version_null_reason": "none",
                "prompt_version": None, "prompt_version_null_reason": "none", "strategy_version": None,
                "strategy_version_null_reason": "none", "asset": "UST10Y", "asset_class": "govt_bond", "instrument_id": "UST:PAR:10Yr", "question": "Will the ten-year yield be above?",
                "horizon": "30 calendar days", "evaluation_date": ev, "information_cutoff": cut, "probability": p,
                "baseline": "p = 0.5", "baseline_forecast": {"probability": 0.5}, "benchmark": "rw", "scoring_method": "brier",
                "outcome_definition": "1 if above", "outcome_spec": {"type": "binary_above", "series": "UST:PAR:10Yr", "source_id": "us_treasury", "threshold": 5.0},
                "methodology_version": "DF-RATES/1", "sources": [], "data_snapshot_hashes": [], "assumptions": [],
                "skill_claim": "none"}
        return reg.register_forecast(f"FC:T:{day.isoformat()}", body)

    def test_preregistration_noncontiguous_cases_and_one_look(self):
        from unittest import mock
        shifted = [dict(p, train_end="2024-12-31T23:59:59+00:00", test_start="2025-01-01T00:00:00+00:00",
                        criteria=dict(p["criteria"], min_n=6)) for p in RL.PREREG]
        mock.patch.object(RL, "PREREG", shifted).start()
        self.addCleanup(mock.patch.stopall)
        log = LearningLog(self.d / "learning.jsonl", clock=Clock(datetime(2024, 12, 31, 20, tzinfo=timezone.utc)))
        self.assertEqual([x["action"] for x in RL.declare_preregistered(log)], ["declared", "declared"])
        self.assertEqual([x["action"] for x in RL.declare_preregistered(log)], ["already declared"] * 2)   # idempotent
        reg = Registry(self.d / "registry.jsonl")
        start = date(2025, 1, 1)
        for k in range(200):  # 2025-01-01 .. 2025-07-19, all evaluation dates before 2026-10-20                         # one forecast per day, candidate p = 0.8, outcome always 1
            self._fc(reg, start + timedelta(days=k), 0.8)
        evaluate_due(reg, "2026-10-20",
                     lambda fc: {"status": "observed", "value": True, "source_id": "synthetic"})
        st = {s["experiment_id"]: s for s in RL.status(reg, log)["experiments"]}
        r = st["EXP-DF-RATES-1-vs-RW"]
        self.assertEqual(r["forecasts"], 200)
        self.assertEqual(r["eligible_cases"], 7)     # ceil(200/30) non-overlapping cases
        self.assertEqual(r["skipped_overlap"], 193)
        self.assertTrue(r["ready_to_evaluate"])
        self.assertFalse(st["EXP-DF-FX-1-vs-RANGE"]["ready_to_evaluate"])
        out = {x["experiment_id"]: x for x in RL.evaluate_ready(reg, log)}
        self.assertTrue(out["EXP-DF-RATES-1-vs-RW"]["passed"])
        self.assertEqual(out["EXP-DF-FX-1-vs-RANGE"]["action"], "none")
        again = {x["experiment_id"]: x for x in RL.evaluate_ready(reg, log)}
        self.assertEqual(again["EXP-DF-RATES-1-vs-RW"]["why"], "already evaluated")   # one look only
