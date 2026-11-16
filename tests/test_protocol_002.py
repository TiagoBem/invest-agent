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

    def _held_tactical_with_stop(self, fa, stop_type="stop_limit", side_type=None):
        """ZZZ bought (tactical) and protected by a resting midday stop for the full qty (incident 2026-11-02, UUP)."""
        led = BrokerLedger(self.p / "broker.jsonl")
        led.append({"record_type": "open", "start_cash": 100000.0, "start_equity": 100000.0,
                    "protocol": {"path": PROTO, "sha256": _sha(PROTO), "protocol_id": "ALPACA-PAPER-002"}})
        led.append({"record_type": "intent", "cid": "ia-ut-zzz", "trading_date": "2026-10-21", "phase": "open",
                    "symbol": "ZZZ", "side": "buy", "qty": 10, "limit_price": 10, "tier": "tactical",
                    "asset_class": "us_equity", "thesis_id": "DAC-UT", "stop_price": 9.0})
        led.append({"record_type": "ack", "cid": "ia-ut-zzz", "broker_order_id": "oid-z", "status": "filled"})
        led.append({"record_type": "fill", "cid": "ia-ut-zzz", "broker_order_id": "oid-z", "symbol": "ZZZ",
                    "side": "buy", "qty": 10, "price": 10, "modelled_cost_usd": 0})
        led.append({"record_type": "order_end", "cid": "ia-ut-zzz", "status": "filled"})
        led.append({"record_type": "intent", "cid": "ia-ut-zzz-stop", "trading_date": "2026-10-21", "phase": "midday",
                    "symbol": "ZZZ", "side": "sell", "qty": 10, "limit_price": 8.95, "stop_price": 9.0, "tier": "tactical",
                    "asset_class": "us_equity", "thesis_id": "DAC-UT", "order_type": stop_type})
        led.append({"record_type": "ack", "cid": "ia-ut-zzz-stop", "broker_order_id": "oid-stop", "status": "accepted"})
        fa.cash = 99900.0
        fa.positions["ZZZ"] = {"qty": 10, "cls": "us_equity", "cost": 100}
        fa.orders["oid-stop"] = {"id": "oid-stop", "client_order_id": "ia-ut-zzz-stop", "symbol": "ZZZ", "side": "sell",
                                 "qty": "10", "limit_price": "8.95", "stop_price": "9", "type": stop_type,
                                 "time_in_force": "day", "status": "accepted", "filled_qty": "0", "filled_avg_price": None}
        return led

    def test_close_cancels_protective_stop_then_flattens(self):
        fa = FakeAlpaca()
        led = self._held_tactical_with_stop(fa)
        out = self.cycle(fa, submit=True, session_phase="close").run()
        self.assertFalse(out["killed"], (out["recon"], out["log"]))
        self.assertEqual(fa.orders["oid-stop"]["status"], "canceled")
        sells = [p for p in out["plan"] if p["symbol"] == "ZZZ" and p["side"] == "sell"]
        self.assertEqual(len(sells), 1, (out["blocked"], out["log"]))
        self.assertAlmostEqual(sells[0]["qty"], 10.0)
        self.assertEqual(sells[0]["pending_sell"], 0.0)
        self.assertTrue(sells[0]["session_close"])
        self.assertEqual(sells[0]["order_type"], "limit")
        calls = [(m, u.split("?")[0].rsplit("/v2/", 1)[1]) for m, u in fa.calls]
        i_cancel = calls.index(("DELETE", "orders/oid-stop"))
        i_sell = max(i for i, c in enumerate(calls) if c == ("POST", "orders"))
        self.assertLess(i_cancel, i_sell)
        self.assertTrue(any(r["symbol"] == "ZZZ" and r["side"] == "sell" for r in out["results"]))
        self.assertEqual(led.state()["orders"]["ia-ut-zzz-stop"]["status"], "canceled")
        self.assertEqual(out["close_stop_cancels"], [{"symbol": "ZZZ", "id": "oid-stop", "status": "canceled"}])

    def test_close_cancels_plain_stop_too(self):
        fa = FakeAlpaca()
        self._held_tactical_with_stop(fa, stop_type="stop")
        out = self.cycle(fa, submit=True, session_phase="close").run()
        self.assertEqual(fa.orders["oid-stop"]["status"], "canceled")
        self.assertTrue(any(p["symbol"] == "ZZZ" and p["side"] == "sell" and p["qty"] == 10 for p in out["plan"]))

    def test_close_dry_run_plans_flatten_without_cancelling(self):
        fa = FakeAlpaca()
        self._held_tactical_with_stop(fa)
        out = self.cycle(fa, session_phase="close").run()
        self.assertEqual(fa.orders["oid-stop"]["status"], "accepted")
        self.assertFalse(any(m == "DELETE" for m, _ in fa.calls))
        sells = [p for p in out["plan"] if p["symbol"] == "ZZZ" and p["side"] == "sell"]
        self.assertEqual(len(sells), 1, out["blocked"])
        self.assertAlmostEqual(sells[0]["qty"], 10.0)
        self.assertTrue(any("would cancel protective" in line for line in out["log"]))

    def test_close_unconfirmed_cancel_blocks_instead_of_overselling(self):
        fa = FakeAlpaca()
        fa.slow_cancel = True
        self._held_tactical_with_stop(fa)
        out = self.cycle(fa, submit=True, session_phase="close").run()
        self.assertFalse(any(p["symbol"] == "ZZZ" and p["side"] == "sell" for p in out["plan"]))
        self.assertTrue(any("cancel not confirmed" in b.get("reason", "") for b in out["blocked"]), out["blocked"])

    def test_midday_keeps_the_protective_stop(self):
        fa = FakeAlpaca()
        self._held_tactical_with_stop(fa)
        self.cycle(fa, submit=True, session_phase="midday").run()
        self.assertEqual(fa.orders["oid-stop"]["status"], "accepted")
        self.assertFalse(any(m == "DELETE" for m, _ in fa.calls))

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



    def test_tactical_stop_uses_live_ask_not_thin_daily_bar(self):
        """9 Nov UUP: stop 29.04 sat above thin IEX dailyBar 29.025 but below live ask 29.05.
        The cycle must pass the ask into risk as fresh_price so the stop is not voided."""
        self._intent(symbol="UUP", weight=0.00179, stop_price=29.04,
                     pre_debate_p=0.54, post_debate_p=0.5108,
                     change_reason="tool base; no second channel", new_evidence=[])
        fa = FakeAlpaca()
        fa.prices["UUP"] = 29.025
        fa.quotes = {"UUP": {"bp": 29.04, "ap": 29.05, "t": "2026-10-21T22:25:00Z"}}
        out = self.cycle(fa, session_phase="open").run()
        self.assertFalse(out["killed"], out["recon"])
        tac = [p for p in out["plan"] if p["symbol"] == "UUP" and p["side"] == "buy"]
        self.assertEqual(len(tac), 1, out["blocked"])
        self.assertAlmostEqual(tac[0]["stop_price"], 29.04, places=4)
        self.assertAlmostEqual(tac[0]["fresh_price"], 29.05, places=4)
        self.assertFalse(any(b.get("symbol") == "UUP" for b in out["blocked"]), out["blocked"])

    def test_tactical_stop_still_voids_when_live_ask_at_or_below_stop(self):
        """RSK entry gate: if the live ask has already fallen through the stop, do not buy."""
        self._intent(symbol="UUP", weight=0.00179, stop_price=29.04,
                     pre_debate_p=0.54, post_debate_p=0.5108,
                     change_reason="tool base; no second channel", new_evidence=[])
        fa = FakeAlpaca()
        fa.prices["UUP"] = 29.025
        fa.quotes = {"UUP": {"bp": 28.90, "ap": 28.92, "t": "2026-10-21T22:25:00Z"}}
        out = self.cycle(fa, session_phase="open").run()
        self.assertFalse(any(p["symbol"] == "UUP" and p["side"] == "buy" for p in out["plan"]))
        self.assertTrue(any(b.get("symbol") == "UUP" and "not below entry" in b.get("reason", "")
                            for b in out["blocked"]), out["blocked"])



if __name__ == "__main__":
    unittest.main()
