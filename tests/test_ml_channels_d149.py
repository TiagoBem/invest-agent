"""D-149: no weights/network needed. Optional real RF/XGB tests run when installed."""
import importlib.util
import json
import math
import os
import random
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.evaluation import ml_channels as ML, model_questions as MQ
from agent.debate.day_packet import build_day_packet
from scripts.historical_sim import brier_levers as BL


def day(i):
    return (date(2025, 1, 1) + timedelta(days=i)).isoformat()


def rows(n=300):
    return [{"made": day(i), "settle": day(i + 5), "x": [i % 2], "y": i % 2} for i in range(n)]


class Signal:
    name = "test_signal"
    def fit(self, train):
        self.train = train
    def predict(self, row):
        assert all(r["settle"] < row["made"] for r in self.train)
        return 0.1 + 0.8 * row["x"][0]


class WalkForward(unittest.TestCase):
    def test_calibration_is_prior_oof_not_training_fit(self):
        fc = ML.walk_forward(rows(), Signal(), min_train=20, min_cal=20)
        for r in fc:
            if r["train_through"]:
                self.assertLess(r["train_through"], r["fold_start"])
            if r["cal_through"]:
                self.assertLess(r["cal_through"], r["fold_start"])
            self.assertTrue(0 < r["p"] < 1)
        self.assertGreater(ML.score(fc, day(400))["bss"], 0.9)

    def test_future_label_poison_does_not_change_past_predictions(self):
        a = rows()
        b = [dict(r, y=1-r["y"]) if r["settle"] >= day(200) else dict(r) for r in a]
        fa = ML.walk_forward(a, Signal(), min_train=20, min_cal=20)
        fb = ML.walk_forward(b, Signal(), min_train=20, min_cal=20)
        fields = ("p", "raw", "clim", "train_n", "cal_n")
        self.assertEqual([[r[k] for k in fields] for r in fa if r["made"] < day(200)],
                         [[r[k] for k in fields] for r in fb if r["made"] < day(200)])

    def test_full_vs_prefix_forecasts_identical(self):
        full = ML.walk_forward(rows(), Signal(), min_train=20, min_cal=20)
        prefix = ML.walk_forward(rows()[:173], Signal(), min_train=20, min_cal=20)
        self.assertEqual(full[:173], prefix)

    def test_reference_is_existing_climatology_not_new_rule(self):
        r = rows()
        a = ML.walk_forward(r, Signal())
        b = BL.walk([dict(x) for x in r], 1)
        self.assertEqual([x["clim"] for x in a], [x["clim"] for x in b])

    def test_unreleased_and_open_labels_are_never_scored(self):
        r = rows()
        r[-1].update(y=None, settle=None)
        fc = ML.walk_forward(r, Signal(), min_train=20, min_cal=20)
        self.assertEqual(ML.score(fc, day(200)), ML.score(fc[:200], day(200)))

    def test_invalid_folds_and_nonfinite_probability_refused(self):
        with self.assertRaises(ValueError):
            ML.walk_forward(rows(), Signal(), fold_size=0)
        with self.assertRaises(ValueError):
            ML.walk_forward(list(reversed(rows())), Signal())
        with self.assertRaises(ValueError):
            ML.clip(float("nan"))


class Gate(unittest.TestCase):
    def test_bss_strictly_positive_and_legacy_gate_required(self):
        for bss in (None, -0.1, 0, float("nan")):
            self.assertFalse(ML.promotion_gate({"bss": bss, "n": 100, "verdict": "better"}))
        self.assertTrue(ML.promotion_gate({"bss": 1e-12, "n": 100, "verdict": "better"}))
        self.assertFalse(ML.promotion_gate({"bss": 0.2, "n": 100, "verdict": "not_demonstrated"}))
        self.assertFalse(ML.promotion_gate({"bss": 0.2, "n": 29, "verdict": "better"}))
        self.assertFalse(ML.promotion_gate({"bss": 0.2, "n": 100, "verdict": "better"}, demo=True))

    def test_packet_promotes_only_own_question_and_never_dummy(self):
        r = rows()
        r[-1].update(y=None, settle=None)
        fc = ML.walk_forward(r, Signal(), min_train=20, min_cal=20)
        backend = Signal()
        packet = ML.channel_packet("ust10y_dir_5d", backend, fc, day(301))
        self.assertTrue(packet["promoted"])
        backend.demo = True
        gated = ML.channel_packet("ust10y_vol_5d", backend, fc, day(301))
        self.assertFalse(gated["promoted"])
        self.assertEqual(gated["p_use"], gated["pit_climatology"])
        self.assertNotEqual(gated["p_model"], gated["p_use"])

    def test_stale_packet_cannot_promote_even_with_positive_skill(self):
        r = rows()
        r[-1].update(y=None, settle=None)
        fc = ML.walk_forward(r, Signal(), min_train=20, min_cal=20)
        packet = ML.channel_packet("ust10y_dir_5d", Signal(), fc, day(310))
        self.assertTrue(packet["stale"])
        self.assertFalse(packet["promoted"])
        self.assertEqual(packet["p_use"], packet["pit_climatology"])

    def test_missing_skill_gates_off_and_no_half_fallback(self):
        r = rows(10)
        r[-1].update(y=None, settle=None)
        fc = ML.walk_forward(r, Signal())
        fc[-1]["clim"] = 0.17
        p = ML.channel_packet("ust10y_dir_5d", Signal(), fc, day(11))
        self.assertFalse(p["promoted"])
        self.assertEqual(p["p_use"], 0.17)
        self.assertEqual(p["n_scored"], 0)


class PathsAndPIT(unittest.TestCase):
    def test_samples_map_to_existing_direction_and_variance(self):
        paths = [[101, 102, 103, 104, 105], [99, 98, 97, 96, 95]]
        self.assertEqual(ML.event_probability(paths, 100, "direction"), 0.5)
        self.assertLess(ML.event_probability(paths, 100, "vol", threshold=5), 0.001)  # strict >
        self.assertGreater(ML.event_probability(paths, 100, "vol", threshold=4.9), 0.999)
        p = ML.event_probability([[1.1]*5, [1]*5], 1, "vol", logret=True, threshold=0.001)
        self.assertEqual(p, 0.5)
        with self.assertRaises(ValueError):
            ML.event_probability([[1]], 1, "direction")

    def test_refuse_pretrained_in_2006_even_if_disguised_context(self):
        p = ML.Provenance("ecb_fx", pretrained=True, weights_available_on="2025-08-01")
        for context in ("hist_sim", "live"):
            with self.assertRaises(ValueError):
                p.check("2006-08-29", context)
        with self.assertRaises(ValueError):
            ML.PathBackend(ML.KronosSampler(lambda *a, **kw: []), [], "direction", p, context="hist_sim")
        p.check("2026-11-08")

    def test_weight_release_and_training_cutoff_required(self):
        with self.assertRaises(ValueError):
            ML.Provenance("ecb_fx", pretrained=True).check("2026-11-08")
        with self.assertRaises(ValueError):
            ML.Provenance("ecb_fx", trained_through="2026-11-08").check("2026-11-08", "hist_sim")
        with self.assertRaises(ValueError):
            ML.PathBackend(ML.KronosSampler(None), [], "direction", ML.Provenance("ecb_fx"))

    def test_pretrained_guard_applies_even_before_any_fit(self):
        p = ML.Provenance("ecb_fx", True, "2025-08-01")
        b = ML.PathBackend(ML.KronosSampler(None), [], "direction", p)
        with self.assertRaises(ValueError):
            ML.walk_forward([{"made": "2006-08-29", "settle": None, "y": None, "x": []}], b)

    def test_no_unlicensed_source(self):
        for source in ("yahoo", "yfinance", "stooq", "alpaca_iex"):
            with self.assertRaises(ValueError):
                ML.Provenance(source).check("2026-11-08")

    def test_kronos_adapter_is_individual_draws_and_gets_no_future_bars(self):
        seen = []
        def draw(history, horizon, seed):
            seen.append((history[-1][0], seed))
            return [history[-1][1] + (seed % 2 * 2 - 1)] * horizon
        pts = [(day(i), 100 + i * 0.1) for i in range(330)]
        b = ML.PathBackend(ML.KronosSampler(draw), pts, "direction",
                           ML.Provenance("treasury", True, day(0)), n=10)
        p = b.predict({"made": day(325)})
        self.assertEqual(p, 0.5)
        self.assertEqual(len(seen), 10)
        self.assertEqual(len({s for _, s in seen}), 10)
        self.assertEqual({d for d, _ in seen}, {day(325)})

    def test_question_features_and_dummy_prediction_prefix_invariant(self):
        rng = random.Random(149)
        pts = [(day(i), 100 + rng.random()) for i in range(430)]
        a = BL.series_questions("ust10y", pts, False, open_tail=True)
        b = BL.series_questions("ust10y", pts[:390], False, open_tail=True)
        for q in ("ust10y_dir_5d", "ust10y_vol_5d"):
            self.assertEqual([r["x"] for r in a[q] if r["made"] <= day(389)], [r["x"] for r in b[q]])
        one = ML.PathBackend(ML.DummySampler(), pts, "vol", ML.Provenance("treasury"))
        two = ML.PathBackend(ML.DummySampler(), pts[:390], "vol", ML.Provenance("treasury"))
        self.assertEqual(one.predict({"made": day(389)}), two.predict({"made": day(389)}))
        # Reproduce the existing question label from a deterministic realized path.
        class Realized:
            name, pretrained, demo = "realized_test", False, True
            def sample(self, history, horizon, n, logret=False):
                t = len(history)
                return [[v for _, v in pts[t:t+5]]] * n
        backend = ML.PathBackend(Realized(), pts, "vol", ML.Provenance("treasury"))
        for r in a["ust10y_vol_5d"]:
            if r["y"] is not None:
                self.assertEqual(backend.predict(r) > 0.5, bool(r["y"]))


class LedgerAndPacket(unittest.TestCase):
    def test_channels_use_existing_ledger_and_settle_without_pooling(self):
        r = rows()
        r[-1].update(y=None, settle=None)
        p = ML.channel_packet("ust10y_dir_5d", Signal(), ML.walk_forward(r, Signal()), day(301))
        p["promoted"] = False
        p["p_use"] = p["pit_climatology"]
        block = {"as_of": day(301), "questions": {}, "channels": {"questions": {"ust10y_dir_5d": {"signal": p}}}}
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            with mock.patch.object(MQ, "_now", return_value=day(300) + "T00:00:00Z"):
                self.assertEqual(MQ.register(base, block)["registered"], 1)
            self.assertEqual(MQ.register(base, block)["already"], 1)
            future = {"ust10y_dir_5d": [{"made": p["made"], "settle": day(310), "y": 1}]}
            with mock.patch.object(BL, "question_forecasts", return_value=future):
                self.assertEqual(MQ.settle(base, corpus={})["settled"], 1)
            sb = MQ.scoreboard(base, write=False)
            self.assertEqual(sb["portfolio"]["n_questions"], 0)
            self.assertEqual(sb["questions"], {})
            self.assertEqual(sb["channels"]["ust10y_dir_5d"]["signal"]["n"], 1)
            self.assertEqual(sb["channels"]["ust10y_dir_5d"]["signal"]["bss"], 0)
            self.assertIn("bss_model", sb["channels"]["ust10y_dir_5d"]["signal"])
            for record in MQ.read_ledger(base):
                self.assertEqual(record["sha256"], MQ._sha({k:v for k,v in record.items() if k != "sha256"}))

    def test_packet_only_promoted_evidence_can_be_second_channel(self):
        blk = {"channels": {"questions": {"ust10y_dir_5d": {
            "rf": {"evidence_id": "off", "promoted": False}, "xgb": {"evidence_id": "on", "promoted": True}}}}}
        pk = build_day_packet({"as_of": day(300), "free_evidence": {"model_questions": blk}}, {})
        self.assertEqual(pk["evidence_keys"]["model_channels"], ["on"])
        self.assertEqual(pk["model_questions"], blk)

    def test_explicit_kronos_adapter_wires_live_and_excludes_pre_release_rows(self):
        pts = [(day(i), 100 + math.sin(i)) for i in range(600)]
        c = {"ust10y": pts, "eurusd": pts, "ust2y": pts, "ust3m": pts,
             "fed_target_hi": pts, "cpi": []}
        seen = []
        def draw(history, horizon, seed):
            seen.append(history[-1][0])
            return [history[-1][1]] * horizon
        release = day(350)
        adapter = {"eurusd": (draw, ML.Provenance("ecb_fx", True, release))}
        with mock.patch.dict("os.environ", {"INVEST_AGENT_KRONOS_ADAPTER": "test:factory"}), \
             mock.patch.object(ML, "load_kronos_adapter", return_value=adapter):
            result = ML.live_channels(c, day(600), ["kronos"])
        packet = result["questions"]["eurusd_vol_5d"]["kronos"]
        self.assertTrue(all(d >= release for d in seen))
        self.assertLess(packet["cal_through"], packet["fold_start"])
        self.assertEqual(packet["provenance"]["weights_available_on"], release)

    def test_optional_runtime_failure_leaves_native_questions_available(self):
        from test_brier_d148 import _fake_corpus
        c = _fake_corpus(400)
        asof = (date.fromisoformat(c["ust10y"][-1][0]) + timedelta(days=1)).isoformat()
        with mock.patch.dict("os.environ", {"INVEST_AGENT_ML_CHANNELS": "rf"}), \
             mock.patch.object(ML, "live_channels", side_effect=RuntimeError("test failure")):
            b = MQ.live_block(asof, corpus=c)
        self.assertEqual(len([q for q in b["questions"] if q in MQ.LIVE_QUESTIONS]), 6)
        self.assertTrue(set(b["questions"]) - set(MQ.LIVE_QUESTIONS) <= set(MQ.D181_QUESTIONS))
        self.assertTrue(b["channels"]["gaps"])

    def test_opt_in_dependency_failure_does_not_break_live_questions(self):
        # Synthetic corpus helper from D-148, no network and no persistent writes.
        from test_brier_d148 import _fake_corpus
        c = _fake_corpus(400)
        asof = (date.fromisoformat(c["ust10y"][-1][0]) + timedelta(days=1)).isoformat()
        with mock.patch.dict("os.environ", {"INVEST_AGENT_ML_CHANNELS": "unknown"}):
            b = MQ.live_block(asof, corpus=c)
        self.assertEqual(len([q for q in b["questions"] if q in MQ.LIVE_QUESTIONS]), 6)
        self.assertTrue(set(b["questions"]) - set(MQ.LIVE_QUESTIONS) <= set(MQ.D181_QUESTIONS))
        self.assertTrue(b["channels"]["gaps"])


class OptionalTrees(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("sklearn"), "optional scikit-learn not installed")
    def test_real_random_forest_in_same_calibrated_harness(self):
        fc = ML.walk_forward(rows(180), ML.TreeBackend("rf"), fold_size=20, min_train=20, min_cal=20)
        self.assertTrue(all(0 < r["p"] < 1 for r in fc))
        self.assertGreater(ML.score(fc, day(200))["bss"], 0)

    @unittest.skipUnless(importlib.util.find_spec("xgboost"), "optional xgboost not installed")
    def test_real_xgboost_in_same_calibrated_harness(self):
        fc = ML.walk_forward(rows(180), ML.TreeBackend("xgb"), fold_size=20, min_train=20, min_cal=20)
        self.assertTrue(all(0 < r["p"] < 1 for r in fc))
        self.assertGreater(ML.score(fc, day(200))["bss"], 0)


if __name__ == "__main__":
    unittest.main()
