"""D-162: liquidity-aware cost model and exec-quality alert hygiene."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent.broker.cost_model import (
    IMPACT_BPS, LIQUID_ETF_BPS, SINGLE_NAME_PRIOR_BPS, cost_bps, describe, half_spread_bps,
)
from agent.broker import exec_quality as EQ


class CostModel(unittest.TestCase):
    def test_liquid_etf_keeps_d100_ten_bps(self):
        self.assertEqual(cost_bps("SPY"), LIQUID_ETF_BPS)
        self.assertEqual(cost_bps("QQQ"), LIQUID_ETF_BPS)
        self.assertEqual(cost_bps("IEF"), LIQUID_ETF_BPS)
        self.assertEqual(cost_bps("UUP"), LIQUID_ETF_BPS)

    def test_single_name_prior_is_25_not_a_per_symbol_fit(self):
        self.assertEqual(cost_bps("KROS", price=11.36), SINGLE_NAME_PRIOR_BPS)
        self.assertEqual(cost_bps("FICO", price=715.27), SINGLE_NAME_PRIOR_BPS)
        self.assertEqual(cost_bps("NVR", price=5865.55), SINGLE_NAME_PRIOR_BPS)

    def test_quote_half_spread_plus_impact(self):
        # bid 10, ask 10.10 -> mid 10.05, full spread 99.5 bps, half ~49.75 + 5 impact
        bps = cost_bps("KROS", bid=10.0, ask=10.10)
        self.assertAlmostEqual(half_spread_bps(10.0, 10.10) + IMPACT_BPS, bps, places=2)
        self.assertGreater(bps, 50)

    def test_adv_buckets_are_published_not_fitted(self):
        self.assertEqual(cost_bps("XYZ", adv_usd=2e9), 7.0)   # 2 + 5
        self.assertEqual(cost_bps("XYZ", adv_usd=1.5e8), 10.0)  # 5 + 5
        self.assertEqual(cost_bps("XYZ", adv_usd=3e6), 35.0)   # 30 + 5

    def test_crypto_unchanged(self):
        self.assertEqual(cost_bps("ETH/USD", asset_class="crypto"), 15.0)

    def test_describe_reason(self):
        self.assertEqual(describe("SPY")["reason"], "liquid_etf")
        self.assertEqual(describe("KROS")["reason"], "single_name_prior")
        self.assertEqual(describe("KROS", bid=10.0, ask=10.02)["reason"], "quote_half_spread")


class ExecQualityAlerts(unittest.TestCase):
    def test_alerts_use_per_symbol_expected_and_split_new_vs_prior(self):
        # KROS 46.75 vs expected 25 -> 46.75 > 50? no. FICO 48.95 > 50? no.
        # A 60 bp slip on KROS should alert; a 46 bp slip should not (was an alert vs flat 10).
        rows = [
            {"record_type": "intent", "cid": "c1", "symbol": "KROS", "side": "buy",
             "ref_price": 10.0, "limit_price": 10.0, "created_at_utc": "2026-11-09T14:30:00+00:00",
             "created_at_lisbon": "2026-11-09T14:30:00+00:00", "phase": "open", "modelled_cost_bps": 10.0},
            {"record_type": "fill", "cid": "c1", "symbol": "KROS", "side": "buy", "price": 10.04675,
             "qty": 5, "created_at_lisbon": "2026-11-09T14:30:02+00:00",
             "broker_filled_at": "2026-11-09T14:30:02+00:00", "modelled_cost_usd": 0.05,
             "entry_hash": "h1"},
            {"record_type": "intent", "cid": "c2", "symbol": "KROS", "side": "buy",
             "ref_price": 10.0, "limit_price": 10.0, "created_at_utc": "2026-10-28T14:30:00+00:00",
             "created_at_lisbon": "2026-10-28T14:30:00+00:00", "phase": "open", "modelled_cost_bps": 10.0},
            {"record_type": "fill", "cid": "c2", "symbol": "KROS", "side": "buy", "price": 10.06,
             "qty": 5, "created_at_lisbon": "2026-10-28T14:30:02+00:00",
             "broker_filled_at": "2026-10-28T14:30:02+00:00", "modelled_cost_usd": 0.05,
             "entry_hash": "h2"},
        ]
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            led = base / "studies" / "paper"
            led.mkdir(parents=True)
            (led / "broker_ALPACA-PAPER-001.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            with mock.patch.object(EQ, "LEDGER", Path("studies") / "paper" / "broker_ALPACA-PAPER-001.jsonl"):
                rep = EQ.report(base, since="2026-10-28")
        self.assertEqual(rep["schema"], "exec_quality/2")
        # 46.75 bps vs expected 25: no alert. 60 bps (10.06) vs 25: alert.
        keys = [a["key"] for a in rep["alert_summary"]["all"]]
        self.assertTrue(any("2026-10-28 KROS buy" in k for k in keys))
        self.assertFalse(any("2026-11-09 KROS buy" in k for k in keys))
        self.assertEqual(len(rep["alerts"]), 1)
        self.assertIn("expected", rep["alerts"][0])

    def test_second_write_does_not_relist_old_alerts(self):
        rows = [
            {"record_type": "intent", "cid": "c2", "symbol": "KROS", "side": "buy",
             "ref_price": 10.0, "limit_price": 10.0, "created_at_utc": "2026-10-28T14:30:00+00:00",
             "created_at_lisbon": "2026-10-28T14:30:00+00:00", "phase": "open"},
            {"record_type": "fill", "cid": "c2", "symbol": "KROS", "side": "buy", "price": 10.06,
             "qty": 5, "created_at_lisbon": "2026-10-28T14:30:02+00:00",
             "broker_filled_at": "2026-10-28T14:30:02+00:00", "entry_hash": "h2"},
        ]
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            led = base / "studies" / "paper"
            led.mkdir(parents=True)
            (led / "broker_ALPACA-PAPER-001.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            out = base / "reports" / "alpaca_paper"
            out.mkdir(parents=True)
            with mock.patch.object(EQ, "LEDGER", Path("studies") / "paper" / "broker_ALPACA-PAPER-001.jsonl"):
                first = EQ.report(base, since="2026-10-28")
                EQ._write(base, first)
                second = EQ.report(base, since="2026-10-28")
        self.assertEqual(len(first["alerts"]), 1)
        self.assertEqual(second["alerts"], [])
        self.assertEqual(second["alert_summary"]["new_count"], 0)
        self.assertEqual(second["alert_summary"]["previously_reported"], 1)


if __name__ == "__main__":
    unittest.main()
