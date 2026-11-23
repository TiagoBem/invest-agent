"""D-169 dry-run plan guard: --submit refuses orders the same-phase dry-run did not show (incident 2026-11-16 CARG)."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

from agent.broker import plan_guard
from agent.broker.alpaca_paper import AlpacaPaper
from agent.broker.cycle import Cycle
from agent.broker.ledger import BrokerLedger
from agent.broker.market_data import AlpacaData
from tests.test_broker_alpaca import CREDS, FakeAlpaca, make_paper_ledger

PROTO = "docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md"
NOW = datetime(2026, 10, 21, 18, 0, tzinfo=timezone.utc)
# QQQ held just inside the 25 USD floor at 725.25 (drift ~11 USD), outside it at 726.00 (drift ~33 USD):
# the 16 Nov CARG shape (25.02 USD trim against a 25 USD floor, absent from the dry-run).
QTY, PX_DRY, PX_SUBMIT = 41.38, 725.25, 726.00


class PlanGuardHelpers(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.dir = Path(self.d.name)

    def tearDown(self):
        self.d.cleanup()

    def _save(self, orders, now=NOW, clean=True):
        return plan_guard.save(self.dir, trading_date="2026-11-16", phase="midday", protocol_id="002",
                               plan=orders, clean=clean, reasons=[] if clean else ["reconciliation not OK"], now=now)

    def _load(self, now=NOW, phase="midday"):
        return plan_guard.load(self.dir, trading_date="2026-11-16", phase=phase, protocol_id="002", now=now)

    def test_missing_plan_refuses(self):
        body, why = self._load()
        self.assertIsNone(body)
        self.assertIn("run --dry-run first", why)
        self.assertIsNotNone(plan_guard.explain({"symbol": "CARG", "side": "sell", "qty": 0.7}, body))

    def test_empty_dry_run_refuses_the_carg_trim(self):
        self._save([])
        body, why = self._load(now=NOW + timedelta(minutes=5))
        self.assertIsNone(why)
        r = plan_guard.explain({"symbol": "CARG", "side": "sell", "qty": 0.708105, "order_type": "limit"}, body)
        self.assertIn("not in the dry-run plan", r)

    def test_shown_order_passes_and_qty_is_capped(self):
        self._save([{"symbol": "CARG", "side": "sell", "qty": 0.70, "order_type": "limit", "limit_price": 35.1}])
        body, _ = self._load()
        used = {}
        self.assertIsNone(plan_guard.explain({"symbol": "CARG", "side": "sell", "qty": 0.75, "order_type": "limit"}, body, used))
        # a second lot on the same key cannot reuse the shown quantity
        self.assertIsNotNone(plan_guard.explain({"symbol": "CARG", "side": "sell", "qty": 0.10, "order_type": "limit"}, body, used))
        self.assertIsNotNone(plan_guard.explain({"symbol": "CARG", "side": "sell", "qty": 0.80, "order_type": "limit"}, body))
        self.assertIsNotNone(plan_guard.explain({"symbol": "CARG", "side": "buy", "qty": 0.10, "order_type": "limit"}, body))
        self.assertIsNotNone(plan_guard.explain({"symbol": "CARG", "side": "sell", "qty": 0.10, "order_type": "stop_limit"}, body))

    def test_stale_wrong_phase_and_unclean_plans_refuse(self):
        self._save([])
        self.assertIn("min old", self._load(now=NOW + timedelta(minutes=46))[1])
        self.assertIn("no dry-run plan", self._load(phase="close")[1])
        self._save([], clean=False)
        self.assertIn("not clean", self._load()[1])


class PlanGuardCycle(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name)
        self.pl = make_paper_ledger(self.p)
        self.debate = self.p / "debate"
        self.debate.mkdir()
        self.ledger_path = self.p / "broker.jsonl"
        self.plans = self.p / "plans"
        self.fa = FakeAlpaca()
        self.fa.prices.setdefault("FFF", 10.0)
        notional = QTY * PX_DRY
        led = BrokerLedger(self.ledger_path)
        led.append({"record_type": "open", "start_cash": 100000.0, "start_equity": 100000.0,
                    "protocol": {"path": PROTO, "sha256": "0" * 64, "protocol_id": "ALPACA-PAPER-002"}})
        led.append({"record_type": "intent", "cid": "ia-ut-qqq", "trading_date": "2026-10-20", "phase": "open",
                    "symbol": "QQQ", "side": "buy", "qty": QTY, "limit_price": PX_DRY, "tier": "core",
                    "asset_class": "us_equity", "thesis_id": "CORE"})
        led.append({"record_type": "ack", "cid": "ia-ut-qqq", "broker_order_id": "oid-qqq", "status": "filled"})
        led.append({"record_type": "fill", "cid": "ia-ut-qqq", "broker_order_id": "oid-qqq", "symbol": "QQQ",
                    "side": "buy", "qty": QTY, "price": PX_DRY, "modelled_cost_usd": 0})
        led.append({"record_type": "order_end", "cid": "ia-ut-qqq", "status": "filled"})
        self.fa.cash = 100000.0 - notional
        self.fa.positions["QQQ"] = {"qty": QTY, "cls": "us_equity", "cost": notional}
        self.fa.prices["QQQ"] = PX_DRY

    def tearDown(self):
        self.d.cleanup()

    def cycle(self, submit, plan_dir="default", now=NOW):
        b = AlpacaPaper(CREDS, transport=self.fa)
        return Cycle(broker=b, data=AlpacaData(CREDS, transport=self.fa), ledger=BrokerLedger(self.ledger_path),
                     paper_ledger=self.pl, submit=submit, kill_file=self.p / "KILL", summary_dir=self.p / "sum",
                     sleep=lambda s: None, basket_n=3, protocol="002", session_phase="midday",
                     debate_dir=self.debate, plan_dir=self.plans if plan_dir == "default" else plan_dir,
                     now=lambda: now)

    def _qqq_posts(self):
        return [c for c in self.fa.calls if c[0] == "POST"]

    def test_16_nov_shape_submit_refuses_trim_absent_from_dry_run(self):
        dry = self.cycle(False).run()
        self.assertFalse(dry["killed"], dry.get("recon"))
        self.assertFalse(any(p["symbol"] == "QQQ" for p in dry["plan"]), dry["plan"])
        self.assertTrue(Path(dry["plan_file"]).is_file())
        self.fa.prices["QQQ"] = PX_SUBMIT                      # price ticks up between dry-run and submit
        sub = self.cycle(True, now=NOW + timedelta(minutes=3)).run()
        self.assertFalse(any(p["symbol"] == "QQQ" for p in sub["plan"]))
        self.assertTrue(any(b["symbol"] == "QQQ" and "D-169 plan guard" in b["reason"] for b in sub["blocked"]),
                        sub["blocked"])
        self.assertEqual(self._qqq_posts(), [])
        cyc = [e for e in BrokerLedger(self.ledger_path).entries() if e["record_type"] == "cycle"][-1]
        self.assertEqual(cyc["status"], "refused_unplanned")
        self.assertEqual(cyc["plan_guard"]["refused"][0]["symbol"], "QQQ")

    def test_fresh_dry_run_then_submit_sends_the_shown_trim(self):
        self.fa.prices["QQQ"] = PX_SUBMIT
        dry = self.cycle(False).run()
        self.assertTrue(any(p["symbol"] == "QQQ" and p["side"] == "sell" for p in dry["plan"]), dry["blocked"])
        sub = self.cycle(True, now=NOW + timedelta(minutes=3)).run()
        self.assertTrue(any(p["symbol"] == "QQQ" and p["side"] == "sell" for p in sub["plan"]), sub["blocked"])
        self.assertEqual(len(self._qqq_posts()), 1)
        cyc = [e for e in BrokerLedger(self.ledger_path).entries() if e["record_type"] == "cycle"][-1]
        self.assertEqual(cyc["status"], "complete")

    def test_refused_phase_is_not_marked_complete_so_a_rerun_can_trade(self):
        self.cycle(False).run()
        self.fa.prices["QQQ"] = PX_SUBMIT
        self.cycle(True, now=NOW + timedelta(minutes=3)).run()
        self.assertEqual(self._qqq_posts(), [])
        self.cycle(False, now=NOW + timedelta(minutes=5)).run()
        sub = self.cycle(True, now=NOW + timedelta(minutes=7)).run()
        self.assertFalse(sub["done_before"])
        self.assertEqual(len(self._qqq_posts()), 1)

    def test_submit_without_any_dry_run_sends_nothing(self):
        self.fa.prices["QQQ"] = PX_SUBMIT
        sub = self.cycle(True).run()
        self.assertEqual(self._qqq_posts(), [])
        self.assertTrue(any("no dry-run plan" in line for line in sub["log"]), sub["log"])

    def test_without_plan_dir_behaviour_is_unchanged(self):
        self.fa.prices["QQQ"] = PX_SUBMIT
        sub = self.cycle(True, plan_dir=None).run()
        self.assertEqual(len(self._qqq_posts()), 1)
        self.assertFalse(self.plans.exists())

    def test_script_defaults_to_state_plan_dir(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" / "alpaca_daily_cycle.py").read_text()
        self.assertIn('"--plan-dir", default=str(ROOT / "state" / "alpaca_plans")', src)
        self.assertIn("plan_dir=x.plan_dir", src)


if __name__ == "__main__":
    unittest.main()
