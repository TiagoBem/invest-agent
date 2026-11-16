"""D-150: hist-sim packet attaches gated ML channels; pretrained Kronos stays out."""
import os
import sys
import unittest
from datetime import date, timedelta
from unittest import mock

from agent.evaluation import ml_channels as ML
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_brier_d148 import _fake_corpus  # noqa: E402
from test_ml_channels_d149 import Signal, day, rows  # noqa: E402


class HistSimChannels(unittest.TestCase):
    def test_hist_sim_refuses_kronos_as_oracle(self):
        corpus = _fake_corpus(400)
        as_of = (date.fromisoformat(corpus["ust10y"][-1][0]) + timedelta(days=1)).isoformat()
        result = ML.live_channels(corpus, as_of, ["kronos"], context="hist_sim")
        self.assertTrue(any("live-only" in gap or "oracle" in gap for gap in result["gaps"]))
        self.assertFalse(any("kronos" in kinds for kinds in result["questions"].values()))

    def test_unknown_context_is_rejected(self):
        with self.assertRaises(ValueError):
            ML.live_channels(_fake_corpus(80), "2021-01-04", ["dummy"], context="replay")

    def test_packet_from_full_history_matches_prefix_as_of(self):
        series = rows()
        full = ML.walk_forward(series, Signal(), min_train=20, min_cal=20)
        pref = ML.walk_forward(series[:201], Signal(), min_train=20, min_cal=20)
        a = ML.channel_packet("ust10y_vol_5d", Signal(), full, day(201), require_open=False)
        b = ML.channel_packet("ust10y_vol_5d", Signal(), pref, day(201), require_open=False)
        self.assertEqual(a["p_model"], b["p_model"])
        self.assertEqual(a["p_use"], b["p_use"])
        self.assertEqual(a["promoted"], b["promoted"])
        self.assertEqual(a["made"], day(200))

    def test_walk_forward_resume_matches_from_scratch(self):
        series = rows()
        prefix = ML.walk_forward(series[:170], Signal(), min_train=20, min_cal=20)
        resumed = ML.walk_forward(series[:190], Signal(), min_train=20, min_cal=20, resume=prefix)
        fresh = ML.walk_forward(series[:190], Signal(), min_train=20, min_cal=20)
        self.assertEqual(resumed, fresh)
        with self.assertRaises(ValueError):
            ML.walk_forward(series[:100], Signal(), resume=prefix)

    def test_dummy_hist_sim_channels_are_not_a_second_channel(self):
        corpus = _fake_corpus(400)
        as_of = (date.fromisoformat(corpus["ust10y"][-1][0]) + timedelta(days=1)).isoformat()
        block = ML.live_channels(corpus, as_of, ["dummy"], context="hist_sim")
        self.assertTrue(block["questions"])
        for kinds in block["questions"].values():
            for item in kinds.values():
                self.assertFalse(item["promoted"])
                self.assertEqual(item["p_use"], item["pit_climatology"])

    def test_attach_only_promoted_evidence_ids(self):
        pk = {"model_questions": {"id": "bt:levers", "questions": {"ust10y_vol_5d": {}}},
              "evidence_ids": ["bt:levers"]}
        ch = {"questions": {"ust10y_vol_5d": {
            "rf": {"evidence_id": "off", "promoted": False},
            "xgb": {"evidence_id": "on", "promoted": True}}}}
        out = ML.attach_to_host_packet(pk, ch)
        self.assertEqual(out["model_questions"]["id"], "bt:levers")
        self.assertEqual(out["model_questions"]["channels"], ch)
        self.assertEqual(out["evidence_ids"], ["bt:levers", "on"])

    def test_hist_sim_default_enables_trees_empty_env_disables(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INVEST_AGENT_ML_CHANNELS", None)
            self.assertEqual(ML.hist_sim_enabled(), ["rf", "xgb"])
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ML_CHANNELS": ""}):
            self.assertEqual(ML.hist_sim_enabled(), [])
            self.assertIsNone(ML.hist_sim_channel_block("/tmp/unused-cache", "2007-02-14", enabled=[]))


if __name__ == "__main__":
    unittest.main()
