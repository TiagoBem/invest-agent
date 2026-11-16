"""D-151: maturation-safe ML cache, geo-odds pool, disagreement hypothesis, shadow overlay."""
import math
import os
import sys
import unittest
from datetime import date, timedelta
from unittest import mock

from agent.debate.day_packet import build_day_packet
from agent.debate.role_rules import rules_for
from agent.evaluation import edge_overlay as EO
from agent.evaluation import ml_channels as ML
from agent.evaluation import odds_pool as OP
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_ml_channels_d149 import Signal, day, rows  # noqa: E402


class MaturationCache(unittest.TestCase):
    def tearDown(self):
        ML._WF_CACHE.clear()

    def _horizon_rows(self, n=140, horizon=20):
        return [{"made": day(i), "settle": day(i + horizon), "x": [i % 2], "y": i % 2}
                for i in range(n)]

    def _hide_unsettled(self, series, cutoff):
        hidden = []
        for row in series:
            if row["settle"] >= cutoff:
                hidden.append(dict(row, y=None, settle=None))
            else:
                hidden.append(dict(row))
        return hidden

    def test_resume_hydrates_labels_without_changing_issued_forecasts(self):
        series = self._horizon_rows()
        early = self._hide_unsettled(series[:100], day(80))
        first = ML.walk_forward(early, Signal(), fold_size=20, min_train=20, min_cal=20)
        self.assertTrue(any(r["y"] is None for r in first))
        n_before = ML.score(first, day(400))["n"]
        p_before = {r["made"]: (r["p"], r["raw"], r["clim"], r["eligible"]) for r in first}

        later = series[:100]
        resumed = ML.walk_forward(later, Signal(), fold_size=20, min_train=20, min_cal=20, resume=first)
        self.assertEqual(len(resumed), 100)
        self.assertTrue(all(r["y"] is not None for r in resumed))
        for row in resumed:
            self.assertEqual(
                (row["p"], row["raw"], row["clim"], row["eligible"]),
                p_before[row["made"]],
            )
        self.assertGreater(ML.score(resumed, day(400))["n"], n_before)

        fresh = ML.walk_forward(later, Signal(), fold_size=20, min_train=20, min_cal=20)
        for a, b in zip(resumed, fresh):
            self.assertEqual(a["p"], b["p"])
            self.assertEqual(a["y"], b["y"])
            self.assertEqual(a["settle"], b["settle"])

    def test_cache_then_more_days_matches_fresh_and_advances_calibration(self):
        ML._WF_CACHE.clear()
        series = self._horizon_rows()
        early = self._hide_unsettled(series[:100], day(80))
        first = ML._cached_walk_forward("d151", early, Signal(), fold_size=20, min_train=20, min_cal=20)
        frozen_cal = first[-1]["cal_through"]
        later = series[:140]
        cached = ML._cached_walk_forward("d151", later, Signal(), fold_size=20, min_train=20, min_cal=20)
        fresh = ML.walk_forward(later, Signal(), fold_size=20, min_train=20, min_cal=20)
        self.assertEqual([r["p"] for r in cached], [r["p"] for r in fresh])
        self.assertEqual(ML.score(cached, day(400))["n"], ML.score(fresh, day(400))["n"])
        self.assertGreater(cached[-1]["cal_through"], frozen_cal)

    def test_hydrate_refuses_a_changed_label(self):
        series = rows(40)
        fc = ML.walk_forward(series, Signal(), fold_size=20, min_train=20, min_cal=20)
        poisoned = [dict(series[0], y=1 - series[0]["y"])] + series[1:]
        with self.assertRaises(ValueError):
            ML.hydrate_forecast_labels(fc, poisoned)


class OddsPool(unittest.TestCase):
    def test_equal_pool_is_between_inputs_and_not_the_arithmetic_mean(self):
        pooled = OP.geometric_mean_odds([0.2, 0.8])
        self.assertAlmostEqual(pooled, 0.5, places=12)
        arith = OP.geometric_mean_odds([0.1, 0.9])
        self.assertAlmostEqual(arith, 0.5, places=12)
        self.assertAlmostEqual(OP.geometric_mean_odds([0.3, 0.3]), 0.3, places=12)

    def test_heavier_weight_pulls_toward_that_voice(self):
        pooled = OP.geometric_mean_odds([0.2, 0.8], [1.0, 3.0])
        self.assertGreater(pooled, 0.5)
        self.assertLess(pooled, 0.8)

    def test_extremizing_is_refused_and_zero_one_are_clipped(self):
        with self.assertRaises(ValueError):
            OP.geometric_mean_odds([0.4, 0.6], extremize=1.5)
        self.assertTrue(0 < OP.geometric_mean_odds([0.0, 1.0]) < 1)
        with self.assertRaises(ValueError):
            OP.geometric_mean_odds([1.2])

    def test_weights_equal_until_everyone_has_enough_history(self):
        self.assertEqual(OP.track_record_weights([0.2, 0.4], [10, 40]), [1.0, 1.0])
        self.assertEqual(OP.track_record_weights([0.2, 0.4], [40, 40]), [0.2, 0.4])
        self.assertEqual(OP.track_record_weights([-0.1, 0.0], [40, 40]), [1.0, 1.0])


class DisagreementAndRules(unittest.TestCase):
    def test_packet_compares_polymarket_side_to_model_p_use(self):
        fe = {"model_questions": {"questions": {
            "fed_cut_20d_pool": {"p_use": 0.30, "evidence_id": "mq:fed_cut_20d_pool:x"},
            "fed_hike_20d_pool": {"p_use": 0.20, "evidence_id": "mq:fed_hike_20d_pool:x"},
        }}}
        bundle = {"tool_outputs": [
            {"output_id": "T:odds:polymarket:fed:2026-12:cut25", "value": 0.10, "unit": "probability"},
            {"output_id": "T:odds:polymarket:fed:2026-12:cut50", "value": 0.15, "unit": "probability"},
            {"output_id": "T:odds:polymarket:fed:2026-12:hike25", "value": 0.40, "unit": "probability"},
            {"output_id": "T:odds:polymarket:fed:2026-12:expected_change_bp", "value": 12, "unit": "bp"},
        ]}
        pk = build_day_packet({"as_of": "2026-11-09", "free_evidence": fe}, bundle)
        rows = {item["side"]: item for item in pk["policy_odds_disagreement"]}
        self.assertAlmostEqual(rows["cut"]["market_p"], 0.25)
        self.assertAlmostEqual(rows["cut"]["model_p"], 0.30)
        self.assertAlmostEqual(rows["cut"]["geo_odds_pool"], OP.geometric_mean_odds([0.25, 0.30]))
        self.assertAlmostEqual(rows["hike"]["market_p"], 0.40)
        self.assertIn("Hypothesis only", rows["cut"]["rule"])

    def test_empty_when_market_or_model_is_missing(self):
        pk = build_day_packet({"as_of": "2026-11-09"}, {})
        self.assertEqual(pk["policy_odds_disagreement"], [])

    def test_standing_rules_name_the_process_and_forbid_extremizing(self):
        text = rules_for("QNT")
        self.assertIn("Superforecasting process (D-151)", text)
        self.assertIn("geometric mean of odds", text)
        self.assertIn("Do not extremize", text)
        self.assertIn("Policy-market disagreement (D-151)", text)


class ShadowOverlay(unittest.TestCase):
    def test_shrinks_only_when_vol_exceeds_climatology_and_leaves_source_weight(self):
        rows = [
            {"weight": 0.02, "vol_p_use": 0.70, "vol_clim": 0.50},
            {"weight": 0.02, "vol_p_use": 0.40, "vol_clim": 0.50},
        ]
        out = EO.apply_overlay(rows)
        self.assertEqual(out[0]["weight"], 0.02)
        self.assertAlmostEqual(out[0]["shadow_weight"], 0.01)
        self.assertAlmostEqual(out[1]["shadow_weight"], 0.02)

    def test_missing_vol_keeps_the_weight(self):
        self.assertEqual(EO.vol_risk_budget(0.03, None, 0.5), 0.03)


class LiveDefault(unittest.TestCase):
    def test_unset_env_enables_trees_for_live_and_hist_sim(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INVEST_AGENT_ML_CHANNELS", None)
            self.assertEqual(ML.enabled_backends(context="live"), ["rf", "xgb"])
            self.assertEqual(ML.enabled_backends(context="hist_sim"), ["rf", "xgb"])
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ML_CHANNELS": ""}):
            self.assertEqual(ML.enabled_backends(context="live"), [])


if __name__ == "__main__":
    unittest.main()
