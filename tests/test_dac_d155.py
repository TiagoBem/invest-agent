import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from agent.debate import ownership as O
from agent.debate.coverage import coverage
from agent.evaluation import bot_board as B
from agent.ops import quota_reserve as Q

L = ZoneInfo("Europe/Lisbon")


def packet():
    return {"evidence_keys": {"T:rates:ust:2Yr:2026-11-06": 1, "T:odds:polymarket:fed:2026-12:hold": 1},
            "model_questions": {"questions": {
                "fed_cut_20d_pool": {"made": "2026-11-05", "p_use": 0.041, "evidence_id": "mq:fed_cut_20d_pool:2026-11-05",
                                     "verdict_vs_climatology": "better"},
                "fed_hike_20d_pool": {"made": "2026-11-05", "p_use": 0.13, "evidence_id": "mq:fed_hike_20d_pool:2026-11-05"},
                "ust10y_vol_5d": {"made": "2026-11-06", "p_use": 0.68, "evidence_id": "mq:ust10y_vol_5d:2026-11-06"}},
                "channels": {"questions": {"eurusd_dir_5d": {"rf": {"promoted": False, "evidence_id": "mqml:x"}}}}}}


class QuotaReserveTest(unittest.TestCase):
    def test_reserve_and_flag(self):
        base = Path(tempfile.mkdtemp())
        rep = Q.assess(base, 34.9, datetime(2026, 11, 9, 10, 30, tzinfo=L))
        self.assertEqual(rep["trading_days_left"], 5)
        self.assertEqual(rep["reserve_pct"], 75.0)
        self.assertTrue(rep["pause"])
        self.assertEqual(Q.write_flag(base, rep), "written")
        ok, why = Q.keyday_may_hold(base)
        self.assertFalse(ok)
        self.assertIn("deferred until reset", why)
        policy, pwhy = Q.keyday_policy(base)
        self.assertEqual(policy, "defer")
        self.assertIn("not released to the scripted host", pwhy)
        rep2 = Q.assess(base, 5.0, datetime(2026, 11, 13, 22, 0, tzinfo=L))  # Friday after the close
        self.assertEqual(rep2["trading_days_left"], 0)
        self.assertFalse(rep2["pause"])
        self.assertEqual(Q.write_flag(base, rep2), "removed")
        self.assertIsNone(Q.paused(base))

    def test_measured_cost(self):
        rows = [{"at": "2026-11-10T21:30:00+00:00", "usage_pct": 40, "live_only": True},
                {"at": "2026-11-11T21:30:00+00:00", "usage_pct": 47, "live_only": True},
                {"at": "2026-11-12T21:30:00+00:00", "usage_pct": 53, "live_only": True}]
        self.assertEqual(Q.measured_daily_cost(rows), 6.5)

    def test_holiday_not_counted(self):
        cfg = Q.load_config(Path(tempfile.mkdtemp()))
        now = datetime(2026, 11, 23, 8, 0, tzinfo=L)  # Thanksgiving week
        self.assertEqual(Q.trading_days_left(now, Q.next_reset(now, cfg), cfg), 4)


class OwnershipTest(unittest.TestCase):
    def test_owner_and_validation(self):
        self.assertEqual(O.owner_of("fed_cut_20d_pool"), "MAC")
        self.assertEqual(O.owner_of("ust10y_vol_5d"), "QNT")
        self.assertIsNone(O.owner_of("eurusd_dir_5d"))
        doc = {"role": "MAC", "forecasts": [
            {"question": "fed_cut_20d_pool", "made": "2026-11-05", "p": 0.05, "model_p_use": 0.041},
            {"question": "fed_hike_20d_pool", "made": "2026-11-05", "p": 0.13, "model_p_use": 0.13}]}
        O.validate_role_mq(doc, packet())
        doc["forecasts"][0]["p"] = 0.20
        with self.assertRaises(O.OwnershipError):
            O.validate_role_mq(doc, packet())
        doc["forecasts"][0].update(evidence_ids=["T:odds:polymarket:fed:2026-12:hold"], change_reason="market prices a cut")
        O.validate_role_mq(doc, packet())
        with self.assertRaises(O.OwnershipError):
            O.validate_role_mq({"role": "QNT", "forecasts": [
                {"question": "fed_cut_20d_pool", "made": "2026-11-05", "p": 0.04, "model_p_use": 0.041}]}, packet())

    def test_jui_flags_rates_to_usd(self):
        t = {"symbol": "UUP", "p": 0.54, "baseline": 0.5108, "mechanism": "hawkish Fed, 2y yields up -> USD",
             "evidence_ids": ["T:rates:ust:2Yr:2026-11-06", "T:odds:polymarket:fed:2026-12:hold"]}
        flags = O.jui_checks(t, packet())
        self.assertTrue(any(f.startswith("blocked_shape:rates_to_usd") for f in flags))
        t["p"] = 0.5108
        self.assertEqual(O.jui_checks(t, packet()), [])
        self.assertIn("mq:fed_cut_20d_pool:2026-11-05", O.qualified_second_channels(packet()))
        self.assertNotIn("mqml:x", O.qualified_second_channels(packet()))


class CoverageFixTest(unittest.TestCase):
    def test_ecb_odds_count_and_empty_ex99_is_gap(self):
        pk = {"ecb_policy": {"x": 1}, "policy_odds_market": [1], "sec_ex99": [], "sec_ex99_outputs": [],
              "ex99_baseline": {"models": {}, "next_window_outputs": []}}
        cov = coverage(pk, {"MAC": {"evidence_ids": ["T:odds:polymarket:ecb:2026-12:hold"]}})
        self.assertNotIn("ecb_policy", cov["team_uncited"])
        self.assertNotIn("sec_ex99", cov["available"])


class BotBoardTest(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        day = self.base / "debate" / "2026-11-02"
        day.mkdir(parents=True)
        (day / "10_tese_MAC.json").write_text(json.dumps({"role": "MAC", "thesis_id": "MAC-1", "symbol": "UUP",
                                                          "direction": "long", "pre_debate_p": 0.54, "baseline": 0.51}))
        (day / "22_pontuavel_JUI_MAC-1.json").write_text(json.dumps({"thesis_id": "MAC-1", "post_debate_p": 0.51}))
        bp = self.base / "studies" / "paper"
        bp.mkdir(parents=True)
        rows = [{"record_type": "intent", "cid": "c1", "symbol": "UUP", "created_at_lisbon": "2026-11-02T14:53:03",
                 "pre_debate_p": 0.54},
                {"record_type": "fill", "cid": "c1", "symbol": "UUP", "side": "buy", "price": 28.93, "qty": 6,
                 "created_at_lisbon": "2026-11-02T14:53:12"},
                {"record_type": "intent", "cid": "c2", "symbol": "UUP", "created_at_lisbon": "2026-11-02T20:38:46",
                 "phase": "close"},
                {"record_type": "fill", "cid": "c2", "symbol": "UUP", "side": "sell", "price": 28.96, "qty": 6,
                 "created_at_lisbon": "2026-11-02T20:38:46"}]
        (bp / "broker_ALPACA-PAPER-001.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")

    def test_settles_from_broker_and_never_promotes_n1(self):
        out = B.refresh(self.base)
        self.assertEqual(out["settles_new"], 2)
        self.assertTrue(out["chain"]["ok"])
        brd = json.loads((self.base / "debate" / "placar.json").read_text())
        cell = brd["contexts"]["live"]["MAC"]["thesis_pre"]
        self.assertEqual(cell["n"], 1)
        self.assertFalse(cell["promotion_eligible"])
        again = B.refresh(self.base)
        self.assertEqual(again["forecasts_new"] + again["settles_new"], 0)

    def test_keyday_context_never_promotes(self):
        pairs = [(0.6, 0.5, 1)] * 40
        self.assertFalse(B._cell(pairs, "westworld_keyday")["promotion_eligible"])
        mixed = [(0.7, 0.5, 1), (0.3, 0.5, 0)] * 20
        self.assertTrue(B._cell(mixed, "live")["promotion_eligible"])

    def test_pool_equal_until_n30(self):
        brd = {"contexts": {"live": {"QNT": {"mq:x": {"n": 10, "bss_vs_ref": 0.2}},
                                     "MAC": {"mq:x": {"n": 40, "bss_vs_ref": 0.1}}}}}
        self.assertEqual(B.pool_weights(brd, "mq:x", ["MAC", "QNT"]), [1.0, 1.0])
        brd["contexts"]["live"]["QNT"]["mq:x"]["n"] = 30
        self.assertEqual(B.pool_weights(brd, "mq:x", ["MAC", "QNT"]), [0.1, 0.2])

    def test_hac_t_sign(self):
        self.assertLess(B.hac_t([-0.01, -0.02, -0.015, -0.01, -0.012] * 10), -2)


if __name__ == "__main__":
    unittest.main()
