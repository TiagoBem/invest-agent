"""D-126 intelligence: risk fingerprint, fan-in, schemas, Time Machine, resume guard. Offline."""
import json
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agent.broker import risk
from agent.broker.guard import order_fingerprint, pass_valid
from agent.broker.ledger import BrokerLedger
from agent.broker.timemachine import entry_bar_index, load_pool, run
from agent.collectors.news_tags import tag_filing, tag_rss
from agent.debate.contracts import (
    SchemaError,
    adv_context,
    lens_majority_material,
    parse_role_json,
    validate_critique,
    validate_jui,
    validate_rsk,
    validate_thesis,
)
from agent.debate.fan_in import assess, close_day
from agent.debate.orchestrate import round0_tasks
from agent.debate.printed import print_jui, print_rsk
from agent.debate.session_log import append_veredicto
from agent.learning.hist_sim_lessons import role_intelligence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _bars(n=25, seed=1):
    rng = random.Random(seed)
    sessions = []
    for _ in range(n):
        px = 100.0
        bars = []
        for _i in range(78):
            o = px
            c = max(1.0, o * (1 + rng.uniform(-0.004, 0.004)))
            h = max(o, c) * (1 + rng.uniform(0, 0.002))
            low = min(o, c) * (1 - rng.uniform(0, 0.002))
            bars.append({"o": o, "h": h, "l": low, "c": c})
            px = c
        sessions.append(bars)
    return sessions


def _thesis(**kw):
    doc = {
        "role": "QNT", "thesis_id": "T1", "symbol": "SPY", "direction": "long",
        "mechanism": "packet momentum", "evidence_ids": ["T:price:series:iex:SPY"],
        "horizon": "1 session", "pre_debate_p": 0.55, "baseline": 0.5,
        "refutation": "close back inside the range", "exit": "stop_limit", "abstain": False,
    }
    doc.update(kw)
    return doc


def _critique():
    return {
        "role": "ADV", "thesis_id": "T1", "fresh_context": True,
        "objection": "the series is one venue",
        "lenses": {
            "correct": {"material": True, "note": "mechanism may be wrong"},
            "current": {"material": False, "note": "still the latest print"},
            "source_real": {"material": True, "note": "IEX is not the consolidated close"},
        },
    }


def _rsk():
    doc = {"role": "RSK", "thesis_id": "T1", "veto": False, "qty": 3, "stop_price": 90,
           "max_loss_usd": 30.0, "daily_loss_used_usd": 30.0}
    doc["printed"] = print_rsk(doc)
    return doc


def _jui():
    doc = {"role": "JUI", "thesis_id": "T1", "scoreable": True, "pre_debate_p": 0.55,
           "post_debate_p": 0.55, "baseline": 0.5, "brier_metric": "brier",
           "lens_majority_material": True}
    doc["printed"] = print_jui(doc)
    return doc


def _day(path: Path, *, jui=True, approved=True):
    path.mkdir(parents=True, exist_ok=True)
    (path / "00_pacote.json").write_text(json.dumps({
        "trading_date": "2026-11-02",
        "drops": [{"id": "iex", "status": "ok"}, {"id": "calendar", "status": "explicit_gap"}],
    }), encoding="utf-8")
    (path / "10_tese_QNT.json").write_text(json.dumps(_thesis()), encoding="utf-8")
    (path / "10_tese_MAC.json").write_text(json.dumps(_thesis(role="MAC", thesis_id="T2")), encoding="utf-8")
    (path / "20_critica_ADV.json").write_text(json.dumps(_critique()), encoding="utf-8")
    (path / "21_risco_RSK.json").write_text(json.dumps(_rsk()), encoding="utf-8")
    if jui:
        (path / "22_pontuavel_JUI.json").write_text(json.dumps(_jui()), encoding="utf-8")
    (path / "90_veredicto.json").write_text(json.dumps({
        "trading_date": "2026-11-02",
        "decision": "approved" if approved else "hold",
        "tactical_orders": approved, "dissent": "",
    }), encoding="utf-8")
    if approved:
        (path / "orders_intent.json").write_text(json.dumps({
            "protocol": "ALPACA-PAPER-002", "verdict": "approved", "rsk_ok": True,
            "orders": [{"symbol": "SPY", "thesis_id": "T1", "stop_price": 90,
                        "pre_debate_p": 0.55, "post_debate_p": 0.55}],
        }), encoding="utf-8")


class RiskIntelligence(unittest.TestCase):
    def ctx(self, **kw):
        c = {"equity": 100000, "cash_free": 100000, "gross_committed": 0, "held_qty": 0,
             "pending_sell_qty": 0, "orders_today": 0, "turnover_today": 0, "allow_list": {"SPY", "AAA", "BBB"},
             "dd": 0.0, "killed": None, "bought_today": set()}
        c.update(kw)
        return c

    def test_fingerprint_is_today_and_exact_fields(self):
        order = {"symbol": "SPY", "side": "buy", "qty": 1, "limit_price": 10}
        fp = order_fingerprint(order)
        self.assertNotEqual(fp, order_fingerprint({**order, "qty": 2}))
        rec = {"verdict": "PASS", "trading_date": "2026-11-02", "fingerprint": fp}
        self.assertTrue(pass_valid(rec, order, "2026-11-02"))
        self.assertFalse(pass_valid(rec, order, "2026-11-03"))
        self.assertFalse(pass_valid(rec, {**order, "qty": 2}, "2026-11-02"))
        self.assertFalse(pass_valid({**rec, "verdict": "BLOCK"}, order, "2026-11-02"))

    def test_stale_price_is_refused_and_fresh_uses_the_higher_entry(self):
        now = datetime(2026, 11, 2, 15, 0, tzinfo=timezone.utc)
        stale = {"symbol": "SPY", "side": "buy", "qty": 1, "limit_price": 100, "ref_price": 100,
                 "tier": "exploratory", "tier_weight_after": 0.01, "type": "limit",
                 "fresh_price": 110, "fresh_price_at": (now - timedelta(minutes=20)).isoformat(),
                 "plan_entry": 100, "stop_price": 90}
        self.assertTrue(any("stale price" in v for v in risk.check_order(stale, self.ctx(), now=now)))
        fresh = {**stale, "fresh_price_at": (now - timedelta(minutes=5)).isoformat()}
        assessed = risk.assess_order(fresh, self.ctx(), now=now)
        self.assertEqual(assessed["entry_note"], "higher of plan entry and fresh price")
        self.assertAlmostEqual(assessed["max_loss_usd"], 20.0)
        self.assertEqual(assessed["violations"], [])

    def test_exit_is_not_blocked_by_the_daily_cap(self):
        warnings = []
        ctx = self.ctx(orders_today=30, turnover_today=60000, held_qty=10, warnings=warnings)
        sell = {"symbol": "SPY", "side": "sell", "qty": 2, "limit_price": 770, "ref_price": 773.13,
                "tier": "exploratory", "tier_weight_after": 0.01, "type": "limit"}
        self.assertEqual(risk.check_order(sell, ctx), [])
        self.assertTrue(any("order cap" in w and "exit not blocked" in w for w in warnings))

    def test_batch_catches_combined_cash_and_keeps_stop_losses(self):
        a = {"symbol": "AAA", "side": "buy", "qty": 1, "limit_price": 600, "ref_price": 600,
             "tier": "exploratory", "tier_weight_after": 0.01, "type": "limit"}
        b = {**a, "symbol": "BBB"}
        batch = risk.check_batch([a, b], self.ctx(cash_free=1000))
        self.assertEqual(batch[0]["verdict"], "PASS")
        self.assertEqual(batch[1]["verdict"], "BLOCK")
        self.assertTrue(any("free cash" in v for v in batch[1]["violations"]))
        entry = {"symbol": "AAA", "side": "buy", "qty": 10, "limit_price": 100, "ref_price": 100,
                 "tier": "exploratory", "tier_weight_after": 0.01, "type": "limit",
                 "plan_entry": 100, "stop_price": 95}
        limits = risk.Limits(max_daily_loss_usd=60)
        booked = risk.check_batch([entry, {**entry, "symbol": "BBB"}], self.ctx(), limits)
        self.assertEqual(booked[0]["verdict"], "PASS")
        self.assertAlmostEqual(booked[0]["max_loss_usd"], 50.0)
        self.assertEqual(booked[1]["verdict"], "BLOCK")
        self.assertTrue(any("daily risk budget" in v for v in booked[1]["violations"]))

    def test_fill_fingerprint_and_cash_fee_do_not_double_book(self):
        with tempfile.TemporaryDirectory() as td:
            led = BrokerLedger(Path(td) / "b.jsonl")
            led.append({"record_type": "open", "start_cash": 100.0, "start_equity": 100.0})
            led.append({"record_type": "intent", "cid": "c1", "trading_date": "2026-11-02", "symbol": "SPY",
                        "side": "buy", "qty": 1, "limit_price": 10})
            fill = {"cid": "c1", "symbol": "SPY", "side": "buy", "qty": 1, "price": 10, "modelled_cost_usd": 0}
            self.assertIsNotNone(led.append_fill(fill))
            self.assertIsNone(led.append_fill(fill))
            self.assertAlmostEqual(led.state()["positions"]["SPY"]["qty"], 1)
            led.append({"record_type": "cash_fee", "kind": "estimate", "cid": "fee1", "symbol": "ETH/USD",
                        "amount_usd": -1.0, "fill_date": "2026-11-02"})
            led.append({"record_type": "cash_fee", "kind": "estimate", "cid": "fee1", "symbol": "ETH/USD",
                        "amount_usd": -1.0, "fill_date": "2026-11-02"})
            cash_after_estimate = led.state()["cash"]
            self.assertAlmostEqual(cash_after_estimate, 100 - 10 - 1)
            led.append({"record_type": "cash_fee", "kind": "activity", "activity_id": "a1",
                        "amount_usd": -1.25, "settles": ["fee1"]})
            led.append({"record_type": "cash_fee", "kind": "activity", "activity_id": "a1",
                        "amount_usd": -1.25, "settles": ["fee1"]})
            self.assertAlmostEqual(led.state()["cash"], 100 - 10 - 1.25)


class FanInAndSchemas(unittest.TestCase):
    def test_free_text_is_rejected_and_adv_context_drops_transcripts(self):
        with self.assertRaises(SchemaError):
            parse_role_json("The thesis is long SPY because it feels right.")
        validate_thesis(_thesis())
        critique = validate_critique(_critique())
        self.assertTrue(lens_majority_material(critique))
        ctx = adv_context(_thesis(), {"price": 1, "qnt_chat": "hidden", "transcript": "no"})
        self.assertNotIn("qnt_chat", ctx["packet_facts"])
        self.assertNotIn("transcript", ctx["packet_facts"])
        self.assertEqual(ctx["packet_facts"]["price"], 1)
        bad = _jui()
        bad["printed"] = "about 0.55"
        with self.assertRaises(SchemaError):
            validate_jui(bad)
        with self.assertRaises(SchemaError):
            validate_thesis(_thesis(abstain=True, abstain_reason="no edge"))
        validate_thesis(_thesis(abstain=True, abstain_reason="hold_thesis:T0", direction="hold"))
        validate_rsk(_rsk())

    def test_degraded_when_jui_is_missing_and_complete_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            day = Path(td) / "2026-11-02"
            _day(day, jui=False)
            bad = close_day(day)
            self.assertEqual(bad["status"], "DEGRADED")
            self.assertTrue((day / "DEGRADED_REASON.txt").exists())
            self.assertIn("JUI", (day / "DEGRADED_REASON.txt").read_text())
            (day / "22_pontuavel_JUI.json").write_text(json.dumps(_jui()), encoding="utf-8")
            good = close_day(day)
            self.assertEqual(good["status"], "COMPLETE", good["reasons"])
            self.assertFalse((day / "DEGRADED_REASON.txt").exists())
            self.assertEqual(json.loads((day / "status.json").read_text())["status"], "COMPLETE")

    def test_veredicto_is_not_double_written(self):
        with tempfile.TemporaryDirectory() as td:
            day = Path(td)
            first = append_veredicto(day, "{\"decision\":\"hold\"}")
            second = append_veredicto(day, "{\"decision\":\"hold\"}")
            third = append_veredicto(day, "{\"decision\":\"approved\"}")
            self.assertEqual(first["status"], "appended")
            self.assertEqual(second["status"], "noop")
            self.assertEqual(third["status"], "conflict")
            lines = [ln for ln in (day / "ledger.jsonl").read_text().splitlines() if ln.strip()]
            self.assertEqual(len(lines), 1)

    def test_round0_tasks_do_not_wait_on_each_other(self):
        tasks = round0_tasks({"prices": [1, 2, 3], "calendar": {"fomc": "2026-11-02"}})
        self.assertEqual([t["role"] for t in tasks], ["QNT", "MAC"])
        self.assertEqual(tasks[0]["depends_on"], [])
        self.assertEqual(tasks[1]["depends_on"], [])
        self.assertEqual(tasks[0]["packet_facts"]["n_blocks"], 2)


class TimeMachine(unittest.TestCase):
    def test_seed_is_deterministic_and_a_short_pool_degrades(self):
        self.assertEqual(entry_bar_index("10:15"), 8)
        sessions = _bars()
        a = run("SPY", 100, 99, 101, "10:15", sessions, seed=19, replays=200)
        b = run("SPY", 100, 99, 101, "10:15", sessions, seed=19, replays=200)
        self.assertTrue(a["ok"], a)
        self.assertEqual(a["seed"], 19)
        self.assertEqual(a["mc"], b["mc"])
        self.assertEqual(a["verdict_lines"], b["verdict_lines"])
        self.assertTrue(a["verdict_lines"])
        short = run("SPY", 100, 99, 101, "10:15", _bars(5), replays=50)
        self.assertTrue(short["degraded"])
        self.assertEqual(short["verdict_lines"], [])
        self.assertNotIn("target first", json.dumps(short))
        with self.assertRaises(ValueError):
            load_pool(source="yahoo chart")
        empty = load_pool(sessions=None)
        self.assertTrue(empty["degraded"])
        src = (ROOT / "agent/broker/timemachine.py").read_text()
        self.assertNotIn("write_text", src)
        self.assertNotIn("yahoo.com", src)

    def test_module_does_not_name_a_vendor_url(self):
        src = (ROOT / "agent/broker/timemachine.py").read_text().lower()
        self.assertNotIn("query1.finance.yahoo", src)
        self.assertNotIn("stooq.com", src)


class LivedAndDreaming(unittest.TestCase):
    def test_paused_quota_is_not_resumed_and_the_file_stays(self):
        from historical_sim.advanced_batch import run_advanced
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            status = root / "control" / "status.json"
            status.parent.mkdir()
            status.write_text(json.dumps({"phase": "paused_quota", "days_done": 3}), encoding="utf-8")
            before = status.read_bytes()
            with self.assertRaises(RuntimeError):
                run_advanced(None, root / "ledger_advanced.jsonl", root / "progress_advanced.json",
                             root / "lessons.jsonl")
            self.assertEqual(status.read_bytes(), before)
            self.assertFalse((root / "ledger_advanced.jsonl").exists())

    def test_every_role_inject_carries_the_same_rules(self):
        from historical_sim.expertise import write_injects
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "expertise"
            written = write_injects(out, [])
            self.assertEqual(written["roles"], ["QNT", "MAC", "ADV", "JUI", "RSK", "EXE"])
            for role in written["roles"]:
                text = (out / f"INJECT_{role}.md").read_text(encoding="utf-8")
                self.assertLessEqual(len(text.split()), 800)
                for phrase in ("DEGRADED", "fresh context", "Time Machine", "Tool-printed", "seed 19"):
                    self.assertIn(phrase, text, role)
                side = json.loads((out / f"{role}.json").read_text())
                self.assertIsNone(side["hit_rate"])
        brief = role_intelligence("ADV", root="advanced")
        self.assertIn("ADV", brief["rules"])
        self.assertIsNone(brief["hit_rate"])

    def test_dreaming_writes_a_proposal_and_refuses_other_paths(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("dac_dreaming", ROOT / "scripts" / "dac_dreaming.py")
        dreaming = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dreaming)
        write_proposal = dreaming.write_proposal
        with tempfile.TemporaryDirectory() as td:
            debate = Path(td) / "debate" / "2026-11-02"
            debate.mkdir(parents=True)
            (debate / "status.json").write_text(json.dumps({"status": "DEGRADED"}), encoding="utf-8")
            out = Path(td) / "docs" / "proposals"
            path = write_proposal(Path(td) / "debate", out, n=5)
            self.assertTrue(path.name.startswith("DREAM_"))
            body = path.read_text(encoding="utf-8")
            self.assertIn("proposal only", body)
            self.assertIn("paused_quota", body)
            with self.assertRaises(ValueError):
                write_proposal(Path(td) / "debate", Path(td) / "not-allowed")

    def test_news_tags_mark_item_202_and_titles(self):
        self.assertIn("item_2.02", tag_filing("2.02, 9.01", ""))
        self.assertIn("earnings", tag_filing("2.02", "results"))
        self.assertEqual(tag_rss("ACME reports quarterly results", []), ["earnings"])
        self.assertEqual(tag_filing("8.01", "dividend"), [])

    def test_lived_roles_reject_a_transcript(self):
        from historical_sim.debate_file import DebateMalformed, validate_response
        raw = {
            "blind_p": 0.55, "challenger": "gap", "judge_p": 0.5, "m0_pre": 0.5, "m0_post": 0.5,
            "change_reason": "", "new_evidence": [], "lesson": "none",
            "roles": {"QNT": {"p": 0.55, "why": "x", "qnt_chat": "secret"}},
        }
        with self.assertRaises(DebateMalformed):
            validate_response(raw, {"as_of": "2000-01-03T21:00:00Z"}, None, "2000-01-03T21:00:00Z")


if __name__ == "__main__":
    unittest.main()
