"""D-167 no-transaction band: default OFF, skip small core rebalances, never block entries/exits."""
import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

from agent.broker import risk
from agent.broker.cycle import Cycle
from agent.broker.ledger import BrokerLedger
from agent.broker.market_data import AlpacaData
from agent.broker.alpaca_paper import AlpacaPaper
from agent.broker.nt_band import dollar_band, should_skip_cost_te, should_skip_lot
from agent.broker.protocols import limits_for
from tests.test_broker_alpaca import CREDS, FakeAlpaca, make_paper_ledger

PROTO = "docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md"
QQQ_PX = 725.25
QQQ_QTY = 41.25  # ~$29,916.56; target 30% of 100k is ~$83 of drift


class NtBandHelpers(unittest.TestCase):
    def test_default_limits_band_is_off(self):
        self.assertEqual(limits_for("002").core_rebalance_band, 0.0)
        self.assertEqual(limits_for("001").core_rebalance_band, 0.0)
        self.assertEqual(risk.LIMITS.core_rebalance_band, 0.0)

    def test_held_core_name_uses_equity_band(self):
        b = dollar_band(protocol_id="002", tier="core", target_weight=0.30, current_qty=41.25,
                        equity=100_000, min_trade_usd=25, core_rebalance_band=0.005)
        self.assertAlmostEqual(b, 500.0)

    def test_initial_entry_ignores_weight_band(self):
        b = dollar_band(protocol_id="002", tier="dev_supported", target_weight=0.004, current_qty=0.0,
                        equity=100_000, min_trade_usd=25, core_rebalance_band=0.005)
        self.assertEqual(b, 25.0)
        # 0.4% of equity is above the $25 floor, so the first buy is not skipped.
        self.assertFalse(should_skip_lot(target_weight=0.004, delta_qty=12.9, ref_price=31.0, band_usd=b))

    def test_target_zero_exit_is_never_skipped_by_band(self):
        b = dollar_band(protocol_id="002", tier="core", target_weight=0.0, current_qty=10.0,
                        equity=100_000, min_trade_usd=25, core_rebalance_band=0.02)
        self.assertEqual(b, 25.0)
        self.assertFalse(should_skip_lot(target_weight=0.0, delta_qty=-10.0, ref_price=725.25, band_usd=b))

    def test_protocol_001_keeps_legacy_percent_of_target(self):
        b = dollar_band(protocol_id="001", tier="exploratory", target_weight=0.03, current_qty=10.0,
                        equity=100_000, min_trade_usd=25, rebalance_band=0.25, target_value=3000.0)
        self.assertEqual(b, 750.0)

    def test_small_qqq_drift_skipped_only_when_band_on(self):
        delta = 0.115
        ref = QQQ_PX
        self.assertGreater(abs(delta) * ref, 25.0)
        self.assertLess(abs(delta) * ref / 100_000, 0.005)
        self.assertFalse(should_skip_lot(target_weight=0.30, delta_qty=delta, ref_price=ref, band_usd=25.0))
        self.assertTrue(should_skip_lot(target_weight=0.30, delta_qty=delta, ref_price=ref, band_usd=500.0))

    def test_cost_te_diagnostic_gate(self):
        # $2 cost, $100k equity, 0.1% drift -> threshold = 1.0 * 100k * 1e-6 = $0.10, skip
        self.assertTrue(should_skip_cost_te(modelled_cost_usd=2.0, equity=100_000,
                                           weight_drift=0.001, te_cost_frac=1.0))
        # 1% drift -> threshold = $10, $2 cost does not skip
        self.assertFalse(should_skip_cost_te(modelled_cost_usd=2.0, equity=100_000,
                                            weight_drift=0.01, te_cost_frac=1.0))
        self.assertFalse(should_skip_cost_te(modelled_cost_usd=2.0, equity=100_000,
                                            weight_drift=0.001, te_cost_frac=None))


class NtBandCycle(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name)
        self.pl = make_paper_ledger(self.p)
        self.debate = self.p / "debate"
        self.debate.mkdir()
        self.kill = self.p / "KILL"
        self.ledger_path = self.p / "broker.jsonl"

    def tearDown(self):
        self.d.cleanup()

    def _cycle(self, fa, limits=None):
        fa.prices.setdefault("FFF", 10.0)
        b = AlpacaPaper(CREDS, transport=fa)
        return Cycle(broker=b, data=AlpacaData(CREDS, transport=fa), ledger=BrokerLedger(self.ledger_path),
                     paper_ledger=self.pl, submit=False, kill_file=self.kill, summary_dir=self.p / "sum",
                     sleep=lambda s: None, basket_n=3, protocol="002", session_phase="open",
                     debate_dir=self.debate, limits=limits,
                     now=lambda: datetime(2026, 10, 21, 18, 0, tzinfo=timezone.utc))

    def _seed_qqq(self, fa, qty=QQQ_QTY, px=QQQ_PX):
        notional = qty * px
        led = BrokerLedger(self.ledger_path)
        led.append({"record_type": "open", "start_cash": 100000.0, "start_equity": 100000.0,
                    "protocol": {"path": PROTO, "sha256": "0" * 64, "protocol_id": "ALPACA-PAPER-002"}})
        led.append({"record_type": "intent", "cid": "ia-ut-qqq", "trading_date": "2026-10-21", "phase": "open",
                    "symbol": "QQQ", "side": "buy", "qty": qty, "limit_price": px, "tier": "core",
                    "asset_class": "us_equity", "thesis_id": "CORE"})
        led.append({"record_type": "ack", "cid": "ia-ut-qqq", "broker_order_id": "oid-qqq", "status": "filled"})
        led.append({"record_type": "fill", "cid": "ia-ut-qqq", "broker_order_id": "oid-qqq", "symbol": "QQQ",
                    "side": "buy", "qty": qty, "price": px, "modelled_cost_usd": 0})
        led.append({"record_type": "order_end", "cid": "ia-ut-qqq", "status": "filled"})
        fa.cash = 100000.0 - notional
        fa.positions["QQQ"] = {"qty": qty, "cls": "us_equity", "cost": notional}
        fa.prices["QQQ"] = px

    def test_default_cycle_still_plans_a_small_qqq_rebalance(self):
        fa = FakeAlpaca()
        self._seed_qqq(fa)
        out = self._cycle(fa).run()
        self.assertFalse(out["killed"], out.get("recon"))
        qqq = [p for p in out["plan"] if p["symbol"] == "QQQ"]
        self.assertEqual(len(qqq), 1, out["blocked"])
        self.assertGreater(qqq[0]["qty"] * qqq[0]["limit_price"], 25.0)

    def test_half_percent_band_skips_the_small_qqq_rebalance(self):
        fa = FakeAlpaca()
        self._seed_qqq(fa)
        L = replace(limits_for("002"), core_rebalance_band=0.005)
        out = self._cycle(fa, limits=L).run()
        self.assertFalse(out["killed"], out.get("recon"))
        self.assertFalse(any(p["symbol"] == "QQQ" for p in out["plan"]), out["plan"])

    def test_half_percent_band_still_plans_initial_core_buys(self):
        fa = FakeAlpaca()
        L = replace(limits_for("002"), core_rebalance_band=0.005)
        out = self._cycle(fa, limits=L).run()
        self.assertFalse(out["killed"], out.get("recon"))
        self.assertTrue(any(p["symbol"] == "SPY" and p["side"] == "buy" for p in out["plan"]))
        self.assertTrue(any(p["symbol"] == "QQQ" and p["side"] == "buy" for p in out["plan"]))


if __name__ == "__main__":
    unittest.main()
