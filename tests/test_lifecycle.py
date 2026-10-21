"""M2 lifecycle: hand-checked numbers on synthetic forecasts (no real forecast is scorable yet)."""
import unittest

from agent.core.pit import LeakageError
from agent.evaluation.lifecycle import Memory, MemoryEntry, diagnose, score_vs_baseline, state


def bf(i, p, base=0.5, ev="2026-10-01"):
    return {"forecast_id": f"F{i}", "scoring_method": "brier", "probability": p, "baseline_probability": base, "evaluation_date": ev}


class Lifecycle(unittest.TestCase):
    def test_states(self):
        f = bf(1, 0.6)
        self.assertEqual(state(f, "2026-09-30"), "open")
        self.assertEqual(state(f, "2026-10-03"), "due")
        self.assertEqual(state(f, "2026-10-20"), "unscorable")
        self.assertEqual(state(f, "2026-10-02", {"value": None, "missing_outcome_reason": "price source unvalidated"}), "unscorable")
        self.assertEqual(state(f, "2026-10-02", {"value": 1}), "scored")
        with self.assertRaises(ValueError):
            state(f, "2026-09-01", {"value": 1})

    def test_brier_skill_hand_checked_and_small_n(self):
        pairs = [(bf(1, 0.8), {"value": 1}), (bf(2, 0.6), {"value": 0}), (bf(3, 0.3), {"value": 0}),
                 (bf(4, 0.7), {"value": None, "missing_outcome_reason": "no outcome source"})]
        r = score_vs_baseline(pairs)
        self.assertAlmostEqual(r["model_brier"], 0.49 / 3)
        self.assertAlmostEqual(r["baseline_brier"], 0.25)
        self.assertAlmostEqual(r["brier_skill"], 1 - (0.49 / 3) / 0.25)
        self.assertEqual((r["n"], r["missing"], r["verdict"]), (3, 1, "inconclusive_small_n"))

    def test_conclusive_needs_thirty(self):
        r = score_vs_baseline([(bf(i, 0.9), {"value": 1}) for i in range(30)])
        self.assertEqual(r["verdict"], "beats_baseline")
        r = score_vs_baseline([(bf(i, 0.1), {"value": 1}) for i in range(30)])
        self.assertEqual(r["verdict"], "does_not_beat_baseline")

    def test_directional_vs_baseline(self):
        mk = lambda i, d: {"forecast_id": f"D{i}", "scoring_method": "directional_accuracy", "direction": d, "baseline_direction": 1, "evaluation_date": "2026-10-01"}
        pairs = [(mk(1, 1), {"value": 0.02}), (mk(2, 1), {"value": -0.01}), (mk(3, -1), {"value": -0.03}), (mk(4, 1), {"value": 0.0})]
        r = score_vs_baseline(pairs)
        self.assertAlmostEqual(r["model"]["accuracy"], 2 / 3)
        self.assertAlmostEqual(r["baseline"]["accuracy"], 1 / 3)
        self.assertEqual(r["model"]["excluded_zero"], 1)

    def test_diagnosis_hand_checked(self):
        pairs = [(bf(1, 0.8), {"value": 1}), (bf(2, 0.6), {"value": 0}), (bf(3, 0.3), {"value": 0}),
                 (bf(4, 0.52), {"value": 1}), (bf(5, 0.9), {"value": 0}),
                 (bf(6, 0.7), {"value": None, "missing_outcome_reason": "no outcome source"})]
        d = diagnose(pairs)
        cats = {i: c for i, c, _ in d["per_forecast"]}
        self.assertEqual(cats, {"F1": "confident_right", "F2": "hedged", "F3": "confident_right",
                                "F4": "no_information_vs_baseline", "F5": "confident_wrong", "F6": "unscorable"})
        self.assertAlmostEqual(d["mean_probability_minus_outcome"], 1.12 / 5)
        self.assertEqual(d["bias"], "over_forecasting")
        self.assertTrue(d["small_sample"])

    def test_memory_is_point_in_time(self):
        m = Memory()
        m.add(MemoryEntry("M1", "AAPL", "past_evaluation", "earlier evaluation", "2026-10-10T12:00:00+01:00"))
        m.add(MemoryEntry("M2", "AAPL", "past_evaluation", "evaluation made after the run", "2026-10-20T08:00:00+01:00"))
        m.add(MemoryEntry("M3", "MSFT", "past_abstention", "other asset", "2026-10-01T08:00:00+01:00"))
        got = [e.entry_id for e in m.retrieve("2026-10-19T23:59:59+01:00", asset="AAPL")]
        self.assertEqual(got, ["M1"])
        self.assertEqual([e.entry_id for e in m.retrieve("2026-10-19T23:59:59+01:00")], ["M1", "M3"])
        with self.assertRaises(ValueError):
            m.add(MemoryEntry("M4", "AAPL", "past_evaluation", "naive time", "2026-10-10T12:00:00"))
        m.entries.append(MemoryEntry("M5", "AAPL", "past_evaluation", "x", "2026-10-25T00:00:00+00:00"))
        self.assertNotIn("M5", [e.entry_id for e in m.retrieve("2026-10-19T23:59:59+01:00")])
        self.assertTrue(issubclass(LeakageError, Exception))


if __name__ == "__main__":
    unittest.main()
