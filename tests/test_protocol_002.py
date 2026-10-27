"""ALPACA-PAPER-002 limits, tactical gate, phases, and protocol hash. Fully offline."""
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from agent.broker import risk
from agent.broker.cycle import Cycle
from agent.broker.ledger import BrokerLedger
from agent.broker.market_data import AlpacaData
from agent.broker.alpaca_paper import AlpacaPaper
from agent.broker.protocols import limits_for
from tests.test_broker_alpaca import CREDS, ROOT, FakeAlpaca, make_paper_ledger

PROTO = "docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md"
HASH_001 = "cc00149818b9595017b8578d20b102af7f36446d0daff4116eb9ee9c2b724e8f"


def _sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


class Protocol002(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name)
        self.pl = make_paper_ledger(self.p)
        self.debate = self.p / "debate"
        self.debate.mkdir()
        self.kill = self.p / "KILL"

    def tearDown(self):
        self.d.cleanup()

    def cycle(self, fa, submit=False, session_phase="auto"):
        fa.prices.setdefault("FFF", 10.0)
        b = AlpacaPaper(CREDS, transport=fa)
        return Cycle(broker=b, data=AlpacaData(CREDS, transport=fa), ledger=BrokerLedger(self.p / "broker.jsonl"),
                     paper_ledger=self.pl, submit=submit, kill_file=self.kill, summary_dir=self.p / "sum",
                     sleep=lambda s: None, basket_n=3, protocol="002", session_phase=session_phase,
                     debate_dir=self.debate, now=lambda: datetime(2026, 10, 21, 22, 30, tzinfo=timezone.utc))

    def _intent(self, **kw):
        order = {
            "symbol": "FFF", "side": "buy", "weight": 0.04, "stop_price": 9.0, "thesis_id": "DAC-UT",
            "day_trade": True, "exit": "stop_limit", "pre_debate_p": 0.40, "post_debate_p": 0.80,
            "change_reason": "debate felt stronger", "new_evidence": [],
        }
        order.update(kw)
        (self.debate / "orders_intent.json").write_text(json.dumps({
            "protocol": "ALPACA-PAPER-002", "trading_date": "2026-10-22", "verdict": "approved",
            "rsk_ok": True, "orders": [order]}))

    def test_001_protocol_file_hash_is_unchanged(self):
        self.assertEqual(_sha("docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md"), HASH_001)

    def test_dry_run_tranches_core_and_writes_nothing(self):
        fa = FakeAlpaca()
        out = self.cycle(fa).run()
        self.assertFalse(out["killed"], out["recon"])
        self.assertFalse((self.p / "broker.jsonl").exists())
        self.assertFalse(any(m == "POST" for m, _ in fa.calls))
        spy = [p for p in out["plan"] if p["symbol"] == "SPY" and p["side"] == "buy"]
        self.assertEqual(len(spy), 1)
        self.assertTrue(spy[0]["tranche"])
        self.assertLessEqual(spy[0]["qty"] * spy[0]["limit_price"], 100000 * 0.10 + 1e-6)
        self.assertTrue(any(p["symbol"] == "QQQ" and p["side"] == "buy" for p in out["plan"]))
        self.assertTrue(any(p["tier"] == "dev_supported" for p in out["plan"]))
        self.assertFalse(any(p["tier"] == "tactical" for p in out["plan"]))
        self.assertEqual(out["session"]["phase"], "pre_open")

    def test_open_record_stores_002_hash(self):
        fa = FakeAlpaca()
        out = self.cycle(fa, submit=True).run()
        self.assertFalse(out["killed"], out["recon"])
        es = BrokerLedger(self.p / "broker.jsonl").entries()
        self.assertEqual(es[0]["record_type"], "open")
        self.assertEqual(es[0]["protocol"]["sha256"], _sha(PROTO))
        self.assertEqual(es[0]["protocol"]["path"], PROTO)
        self.assertFalse(any(e["record_type"] == "protocol" for e in es))

    def test_adopting_002_appends_protocol_record_without_rewriting_open(self):
        led = BrokerLedger(self.p / "broker.jsonl")
        led.append({"record_type": "open", "start_cash": 100000.0, "start_equity": 100000.0,
                    "protocol": {"path": "docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md", "sha256": HASH_001}})
        fa = FakeAlpaca()
        out = self.cycle(fa, submit=True).run()
        self.assertFalse(out["killed"], out["recon"])
        es = BrokerLedger(self.p / "broker.jsonl").entries()
        self.assertEqual(es[0]["protocol"]["sha256"], HASH_001)
        proto = next(e for e in es if e["record_type"] == "protocol")
        self.assertEqual(proto["sha256"], _sha(PROTO))
        self.assertLess(proto["index"], next(e["index"] for e in es if e["record_type"] == "intent"))

    def test_anti_escalation_scales_the_bet(self):
        self._intent()
        fa = FakeAlpaca()
        out = self.cycle(fa, session_phase="open").run()
        self.assertFalse(out["killed"], out["recon"])
        tac = [p for p in out["plan"] if p["symbol"] == "FFF" and p["side"] == "buy"]
        self.assertEqual(len(tac), 1, out["blocked"])
        self.assertTrue(tac[0]["anti_escalation"])
        self.assertAlmostEqual(tac[0]["weight_target"], 0.02, places=6)
        self.assertAlmostEqual(tac[0]["sizing_p"], 0.40)

    def test_midday_and_close_are_exit_only(self):
        self._intent()
        fa = FakeAlpaca()
        for phase in ("midday", "close"):
            out = self.cycle(fa, session_phase=phase).run()
            self.assertFalse(any(p["side"] == "buy" for p in out["plan"]), phase)
            self.assertTrue(any("exit-only" in b.get("reason", "") for b in out["blocked"]), out["blocked"])

    def test_risk_cap_drops_the_bet(self):
        # 5% notional with a 20% stop is 1% of equity at risk, above the 0.5% cap.
        self._intent(weight=0.05, pre_debate_p=0.50, post_debate_p=0.50, change_reason="", stop_price=8.0)
        fa = FakeAlpaca()
        out = self.cycle(fa, session_phase="open").run()
        self.assertFalse(any(p["symbol"] == "FFF" and p["side"] == "buy" for p in out["plan"]))
        self.assertTrue(any("risk per bet" in b.get("reason", "") for b in out["blocked"]), out["blocked"])

    def test_close_flattens_a_held_tactical_name(self):
        led = BrokerLedger(self.p / "broker.jsonl")
        led.append({"record_type": "open", "start_cash": 100000.0, "start_equity": 100000.0,
                    "protocol": {"path": PROTO, "sha256": _sha(PROTO), "protocol_id": "ALPACA-PAPER-002"}})
        led.append({"record_type": "intent", "cid": "ia-ut-zzz", "trading_date": "2026-10-21", "phase": "open",
                    "symbol": "ZZZ", "side": "buy", "qty": 10, "limit_price": 10, "tier": "tactical",
                    "asset_class": "us_equity", "thesis_id": "DAC-UT"})
        led.append({"record_type": "ack", "cid": "ia-ut-zzz", "broker_order_id": "oid-z", "status": "filled"})
        led.append({"record_type": "fill", "cid": "ia-ut-zzz", "broker_order_id": "oid-z", "symbol": "ZZZ",
                    "side": "buy", "qty": 10, "price": 10, "modelled_cost_usd": 0})
        led.append({"record_type": "order_end", "cid": "ia-ut-zzz", "status": "filled"})
        fa = FakeAlpaca()
        fa.cash = 99900.0
        fa.positions["ZZZ"] = {"qty": 10, "cls": "us_equity", "cost": 100}
        out = self.cycle(fa, session_phase="close").run()
        self.assertFalse(out["killed"], out["recon"])
        sells = [p for p in out["plan"] if p["symbol"] == "ZZZ" and p["side"] == "sell"]
        self.assertEqual(len(sells), 1, out["blocked"])
        self.assertTrue(sells[0]["session_close"])
        self.assertFalse(any(p["side"] == "buy" for p in out["plan"]))

    def test_day_and_loss_brakes_are_002_only(self):
        L = limits_for("002")
        o = {"symbol": "SPY", "side": "buy", "qty": 1, "limit_price": 100, "ref_price": 100, "type": "limit",
             "tier": "exploratory", "tier_weight_after": 0.01}
        ctx = {"equity": 100000, "cash_free": 100000, "gross_committed": 0, "held_qty": 0, "pending_sell_qty": 0,
               "orders_today": 0, "turnover_today": 0, "allow_list": {"SPY"}, "dd": 0.0, "killed": None,
               "bought_today": set(), "exploratory_after": 0.01, "day_dd": -0.04, "week_dd": 0.0, "loss_streak": 0,
               "tactical_after": 0.0, "core_after": 0.0}
        self.assertTrue(any("day brake" in v for v in risk.check_order(o, ctx, L)))
        self.assertFalse(any("day brake" in v for v in risk.check_order(o, ctx, risk.LIMITS)))
        ctx["day_dd"] = 0.0
        ctx["loss_streak"] = 5
        self.assertTrue(any("postmortem" in v for v in risk.check_order(o, ctx, L)))
        self.assertFalse(any("postmortem" in v for v in risk.check_order(o, ctx, risk.LIMITS)))


if __name__ == "__main__":
    unittest.main()
