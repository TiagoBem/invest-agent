import unittest
from datetime import date, timedelta
from pathlib import Path

from agent.registry import Registry, RegistryError
from tests.helpers import TempBase


def v2(**over):
    today = date.today()
    b = {"asset": "SYN", "reference_price": None, "reference_price_null_reason": "synthetic", "horizon": "1d",
         "evaluation_date": (today - timedelta(days=1)).isoformat(), "question": "Will SYN close up?",
         "expected_outcome": None, "expected_outcome_null_reason": "probability-only", "probability": 0.6,
         "price_interval": None, "price_interval_null_reason": "not forecast", "assumptions": [], "sources": [],
         "methodology_version": "m0.2.0", "code_git_commit": "abc", "data_snapshot_hashes": [],
         "forecast_schema": "forecast/2", "asset_class": "equity", "instrument_id": "EQ:SYN",
         "information_cutoff": f"{(today - timedelta(days=2)).isoformat()}T00:00:00+00:00",
         "baseline": "climatological base rate of up-days", "benchmark": "p=0.5",
         "outcome_definition": "close(t+1) > close(t) per validated source", "scoring_method": "brier",
         "model_version": None, "model_version_null_reason": "deterministic rule", "prompt_version": None,
         "prompt_version_null_reason": "no LLM", "strategy_version": "s0", "code_version": "abc"}
    b.update(over)
    return b


class RegistryV2(unittest.TestCase):
    def test_valid_and_invalid(self):
        with TempBase() as d:
            r = Registry(Path(d) / "r.jsonl")
            fc = r.register_forecast("FC:SYN:up", v2())
            bad = [dict(information_cutoff="2025-01-01T00:00:00"),               # naive
                   dict(information_cutoff="2999-01-01T00:00:00+00:00"),          # future
                   dict(scoring_method="brier", probability=None, probability_null_reason="x"),
                   dict(scoring_method="not_scorable"),
                   dict(baseline=""),
                   dict(prompt_version_null_reason=None),
                   dict(data_snapshot_hashes=[{"snapshot_id": "S:x", "retrieved_at_utc": "2999-01-01T00:00:00Z"}]),
                   dict(evaluation_date="2000-01-01")]
            for i, o in enumerate(bad):
                with self.assertRaises(RegistryError, msg=str(o)):
                    r.register_forecast(f"FC:SYN:bad{i}", v2(**o))
            body = v2()
            del body["benchmark"]
            with self.assertRaises(RegistryError):
                r.register_forecast("FC:SYN:nobench", body)
            # evaluation appended, forecast untouched
            ev = r.register_evaluation(fc["record_id"], {"evaluated_on": date.today().isoformat(), "outcome": True,
                                                         "outcome_sources": ["synthetic"], "score": 0.16, "scoring_method": "brier"})
            self.assertEqual(ev["record_type"], "evaluation")
            with self.assertRaises(RegistryError):
                r.register_evaluation(fc["record_id"], {"evaluated_on": date.today().isoformat(), "outcome": None,
                                                        "outcome_sources": [], "score": None, "score_null_reason": "x",
                                                        "scoring_method": "brier"})
            with self.assertRaises(RegistryError):
                r.register_evaluation(fc["record_id"], {"evaluated_on": date.today().isoformat(), "outcome": True,
                                                        "outcome_sources": [], "score": 1, "scoring_method": "log_loss"})
            self.assertTrue(r.verify().ok)
            self.assertEqual(r.entries()[0], fc)


if __name__ == "__main__":
    unittest.main()
