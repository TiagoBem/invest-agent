"""D-143: point-in-time counterfactual backtest inside the hist-sim daily passes."""
import hashlib
import json
import math
import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from historical_sim import advanced, backtest  # noqa: E402
from historical_sim.corpus import Corpus, Point  # noqa: E402
from test_hist_sim_pit_v2 import ROLES_OK, _daily, corpus as base_corpus  # noqa: E402


def corpus_fx_moves():
    c = base_corpus()
    fx = _daily("fx", date(2004, 1, 1), date(2005, 12, 30), lambda i: 1.2 + 0.002 * math.sin(i * 1.3), lag_hours=-10)
    return Corpus(ust=c.ust, fx=[Point(p.pub, p.obs, p.value, "FX:EURUSD") for p in fx], ext=c.ext)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Menu(unittest.TestCase):
    REC = {"pre": 0.45, "post": 0.56, "weight": 0.001, "dd": 0.0, "rule_post": 0.52, "rule_weight": 0.01,
           "raw": {"QNT": 0.6, "MAC": 0.5}, "host": {"host_QNT": 0.55, "host_MAC": "bad"}}

    def test_menu_uses_made_day_fields_only(self):
        s = backtest.strategies(self.REC)
        self.assertEqual(s["ACTUAL"], (0.56, 0.001))
        self.assertEqual(s["FLAT"], (0.5, 0.0))
        self.assertEqual(s["RULE_INRUN"], (0.52, 0.01))
        self.assertAlmostEqual(s["BASE_M0"][1], -0.025)  # rule RSK: (0.45-0.5)*0.5
        self.assertAlmostEqual(s["ACTUAL_HALF"][1], 0.0005)
        self.assertEqual(s["ACTUAL_CAP"][1], 0.03)
        self.assertIn("ROLE_QNT", s)
        self.assertIn("ROLE_host_QNT", s)
        self.assertNotIn("ROLE_host_MAC", s)  # non-numeric host p is dropped, not coerced
        self.assertNotIn("RULE_CONTROL", s)

    def test_old_pending_without_d143_fields(self):
        s = backtest.strategies({"pre": 0.5, "post": 0.5, "weight": 0.0})
        self.assertNotIn("RULE_INRUN", s)
        self.assertEqual(s["ACTUAL_CAP"][1], 0.0)

    def test_score_up_and_down(self):
        bt = backtest.score(backtest.strategies(self.REC), up=False, ret=-0.01)
        r = bt["strategies"]
        self.assertAlmostEqual(r["ACTUAL"]["brier"], 0.56 ** 2, places=6)
        self.assertAlmostEqual(r["ACTUAL"]["pnl"], 0.001 * -0.01)
        self.assertEqual(r["FLAT"]["pnl"], 0.0)
        self.assertIsNone(r["FLAT"]["hit"])
        self.assertEqual(bt["best_brier"], "BASE_M0")  # 0.45 is closest to the down outcome
        self.assertEqual(bt["best_pnl"], "BASE_M0")    # short 2.5% on a down move
        self.assertIn("FLAT", bt["beat_actual_pnl"])
        bt2 = backtest.score(backtest.strategies(self.REC), up=True, ret=None)
        self.assertIsNone(bt2["best_pnl"])
        self.assertEqual(bt2["beat_actual_pnl"], [])

    def test_verdict_needs_n_and_t(self):
        agg = {}
        for i in range(10):
            backtest.accumulate(agg, "x", backtest.score({"ACTUAL": (0.6, 0.01), "FLAT": (0.5, 0.0)}, False, -0.01 - i * 1e-4))
        self.assertEqual(backtest.summarize(agg)["x"]["FLAT"]["brier_verdict"], "not_demonstrated")  # n < 30
        for i in range(40):
            backtest.accumulate(agg, "x", backtest.score({"ACTUAL": (0.6, 0.01), "FLAT": (0.5, 0.0)},
                                                         i % 3 != 0, 0.01 if i % 3 else -0.01))
        sm = backtest.summarize(agg)
        self.assertEqual(sm["x"]["ACTUAL"]["brier_verdict"], "reference")
        self.assertIn(sm["x"]["FLAT"]["brier_verdict"], ("better", "worse", "not_demonstrated"))
        self.assertEqual(sm["ALL"]["FLAT"]["n"], 50)
        self.assertTrue(backtest.headline(sm)[0].startswith("ACTUAL n=50"))


class Inline(unittest.TestCase):
    """The runner writes a backtest block on every newly scored outcome; earlier lines stay byte-identical."""

    def _run(self, td, host: bool):
        c = corpus_fx_moves()
        out = Path(td) / "lived"
        q = out / "host_queue"
        saved = advanced.OUT, advanced.load_corpus, advanced.ADV_START
        advanced.load_corpus = lambda: c
        stop = threading.Event()

        def responder():
            while not stop.is_set():
                for r in sorted((q / "requests").glob("*.json")) if (q / "requests").exists() else []:
                    resp = q / "responses" / r.name
                    if resp.exists():
                        continue
                    try:
                        req = json.loads(r.read_text())
                    except ValueError:
                        continue
                    tg = {s: {"m0_after": 0.6, "weight": 0.002, "evidence": req["packet"]["evidence_ids"][:1],
                              "roles": {"QNT": {"p": 0.61, "why": "t"}, "MAC": {"p": 0.4, "why": "t"}}}
                          for s in req["rule_draft"]["targets"]}
                    tmp = q / "responses" / f".{r.name}.tmp"
                    tmp.write_text(json.dumps({"output": {"targets": tg, "roles": ROLES_OK, "lesson": "ok"}}))
                    os.replace(tmp, resp)
                time.sleep(0.05)
        try:
            advanced.ADV_START = date(2005, 8, 1)
            advanced.run(date(2005, 8, 31), out_dir=out)
            before = (out / "lessons.jsonl").read_bytes()
            if host:
                t = threading.Thread(target=responder, daemon=True)
                t.start()
                advanced.run(date(2005, 9, 9), max_days=6, host_queue=str(q), host_wait=60, out_dir=out)
            else:
                advanced.run(date(2005, 9, 9), out_dir=out)
        finally:
            stop.set()
            advanced.OUT, advanced.load_corpus, advanced.ADV_START = saved
        return out, before

    def test_rule_brain_rule_inrun_equals_actual(self):
        with tempfile.TemporaryDirectory() as td:
            out, before = self._run(td, host=False)
            lines = [json.loads(l) for l in (out / "lessons.jsonl").read_text().splitlines() if l.strip()]
            scored = [s for r in lines if r.get("record_type") == "day" for s in r["settled"] if s["status"] == "scored"]
            self.assertTrue(scored)
            for s in scored:
                bt = s["backtest"]["strategies"]
                self.assertAlmostEqual(bt["ACTUAL"]["brier"], s["brier_post"], places=6)
                self.assertAlmostEqual(bt["BASE_M0"]["brier"], s["brier_pre"], places=6)
                self.assertAlmostEqual(bt["ACTUAL"]["pnl"], s["pnl_frac"], places=12)
                self.assertEqual(bt["RULE_INRUN"]["p"], bt["ACTUAL"]["p"])
            st = json.loads((out / "state.json").read_text())
            self.assertEqual(st["agg"]["backtest"]["ALL|ACTUAL"]["n"], len(scored))
            self.assertIn("backtest ", next(r["lesson"] for r in lines if r.get("record_type") == "day"
                                            and any(x["status"] == "scored" for x in r["settled"])))

    def test_host_days_keep_rule_draft_as_counterfactual(self):
        with tempfile.TemporaryDirectory() as td:
            out, before = self._run(td, host=True)
            after = (out / "lessons.jsonl").read_bytes()
            self.assertTrue(after.startswith(before))  # forward-only
            new = [json.loads(l) for l in after[len(before):].decode().splitlines() if l.strip()]
            host_scored = [s for r in new if r.get("record_type") == "day" for s in r["settled"]
                           if s["status"] == "scored" and s["brain"] == "host"]
            self.assertTrue(host_scored)
            for s in host_scored:
                bt = s["backtest"]["strategies"]
                self.assertEqual(bt["ACTUAL"]["p"], 0.6)
                self.assertEqual(bt["ACTUAL"]["w"], 0.002)
                self.assertNotEqual(bt["RULE_INRUN"]["p"], 0.6)
                self.assertEqual(bt["ROLE_host_QNT"]["p"], 0.61)
            prog = json.loads((out / "progress_advanced.json").read_text())
            self.assertIn("ACTUAL", prog["backtest"])
            reqs = [json.loads(p.read_text()) for p in (out / "host_queue" / "requests").glob("*.json")]
            with_bt = [r for r in reqs if "backtest_so_far" in r["packet"]]
            self.assertTrue(with_bt)
            for r in with_bt:
                blk = r["packet"]["backtest_so_far"]
                self.assertIn("bt:cumulative", r["packet"]["evidence_ids"])
                self.assertLess(blk["through"], r["packet"]["day"])  # only outcomes revealed before this as-of
                self.assertNotIn("ACTUAL", blk["vs_actual"])

    def test_offline_recompute_is_read_only_and_agrees(self):
        with tempfile.TemporaryDirectory() as td:
            out, _ = self._run(td, host=True)
            hashes = {n: sha(out / n) for n in ("lessons.jsonl", "decisions.jsonl", "state.json")}
            ctl = Path(td) / "ctl"
            ctl.mkdir()
            (ctl / "decisions.jsonl").write_text("".join(l + "\n" for l in (out / "decisions.jsonl").read_text().splitlines()))
            rc = backtest.main(["--root", str(out), "--control", str(ctl), "--no-corpus"])
            self.assertEqual(rc, 0)
            self.assertEqual(hashes, {n: sha(out / n) for n in hashes})
            doc = json.loads((out / "backtest" / "summary.json").read_text())
            self.assertGreater(doc["n_outcomes"], 0)
            self.assertIn("RULE_CONTROL", doc["summary"]["ALL"])
            rows = [json.loads(l) for l in (out / "backtest" / "counterfactual.jsonl").read_text().splitlines()]
            for r in rows:
                if r["brain"] == "host":
                    self.assertIn("RULE_INRUN", r["backtest"]["strategies"])  # read from the inline block
            self.assertTrue((out / "backtest" / "BACKTEST.md").read_text().startswith("# Hist-sim counterfactual"))


class Peek(unittest.TestCase):
    def test_bt_lines(self):
        from historical_sim import host_peek
        agg = {}
        backtest.accumulate(agg, "x", backtest.score(backtest.strategies(Menu.REC), True, 0.01))
        line = host_peek.bt_line({}, {"agg": {"backtest": agg}, "last_day": "2005-11-01"})
        self.assertIn("state, not citable", line)
        self.assertIsNone(host_peek.bt_line({}, {"agg": {}}))
        with tempfile.TemporaryDirectory() as td:
            saved = host_peek.OUT
            host_peek.OUT = Path(td)
            try:
                (Path(td) / "backtest").mkdir()
                (Path(td) / "backtest" / "summary.json").write_text(json.dumps(
                    {"first_settle": "2000-01-04", "last_settle": "2005-11-08", "summary": backtest.summarize(agg)}))
                self.assertIsNone(host_peek.bt_hist_line("2005-11-08"))  # not strictly before the day: hidden
                self.assertIn("BT-HIST", host_peek.bt_hist_line("2005-11-09"))
            finally:
                host_peek.OUT = saved


class Inject(unittest.TestCase):
    def test_backtest_section_per_role(self):
        from historical_sim.inject_role_expertise import BACKTEST_USE, backtest_section
        agg = {}
        for i in range(5):
            backtest.accumulate(agg, "ust10y", backtest.score(backtest.strategies(Menu.REC), i % 2 == 0, 0.01))
        doc = {"n_outcomes": 5, "first_settle": "2005-11-01", "last_settle": "2005-11-07",
               "summary": backtest.summarize(agg)}
        for r in ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE"):
            txt = backtest_section(r, doc)
            self.assertIn("Counterfactual backtest (D-143", txt)
            self.assertIn(BACKTEST_USE[r], txt)
        self.assertIn("ACTUAL_CAP", backtest_section("RSK", doc))
        self.assertEqual(backtest_section("QNT", None), "")


if __name__ == "__main__":
    unittest.main()
