"""D-148: FOMC calendar parser, grouped/open-tail walk, Fed pool, GDELT features, live model questions
(register before label, settle, portfolio BSS), packet wiring and INJECT section."""
import json
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.historical_sim import brier_levers as BL, prepare_events as PE, inject_role_expertise as IRE  # noqa: E402
from agent.evaluation import model_questions as MQ  # noqa: E402
from agent.debate.day_packet import build_day_packet  # noqa: E402


def _day(i):
    from datetime import date
    return date.fromordinal(date(2001, 1, 1).toordinal() + i).isoformat()


HIST = """<h5>Jan/Feb 31-1 Meeting - 2017</h5><h5>March 14-15 Meeting - 2017</h5>
<h5>June 30-July 1 Meeting - 1998</h5><h5>October 4 (unscheduled) - 2017</h5>
<h5>April 11 Conference Call - 2017</h5><h5>March 17-18 (cancelled) Meeting - 2017</h5>"""
CUR = """<h4>2026 FOMC Meetings</h4><div class="fomc-meeting__month"><strong>October</strong></div>
<div class="fomc-meeting__date">27-28</div><div class="fomc-meeting__month"><strong>Apr/May</strong></div>
<div class="fomc-meeting__date">30-1</div><div class="fomc-meeting__month"><strong>August</strong></div>
<div class="fomc-meeting__date">22 (notation vote)</div>"""


class FomcCalendar(unittest.TestCase):
    def test_parse_historical(self):
        s, o = PE.parse_historical(HIST, 2017)
        dec = [r["decision"] for r in s]
        self.assertIn("2017-02-01", dec)
        self.assertIn("2017-03-15", dec)
        self.assertIn("2017-03-18", dec)  # scheduled then cancelled: still scheduled at the time
        self.assertEqual(sorted(r["decision"] for r in o), ["2017-04-11", "2017-10-04"])
        s98, _ = PE.parse_historical(HIST, 1998)
        self.assertEqual([r["decision"] for r in s98], ["1998-07-01"])

    def test_parse_current(self):
        s, o = PE.parse_current(CUR)
        self.assertEqual([r["decision"] for r in s], ["2026-10-28", "2026-05-01"])
        self.assertEqual(len(o), 1)

    def test_window(self):
        f = ["2026-10-28", "2026-12-09"]
        self.assertEqual(BL.fomc_in_window(f, "2026-10-30", 20, True), 0)
        self.assertEqual(BL.fomc_in_window(f, "2026-11-20", 20, True), 1)
        self.assertEqual(BL.fomc_in_window(f, "2026-10-28", 20, True), 1)
        self.assertEqual(BL.fomc_in_window(f, "2026-10-28", 5, False), 0)
        self.assertEqual(BL.add_weekdays("2026-10-30", 1), "2026-11-02")

    def test_fetch_refuses_other_hosts(self):
        with self.assertRaises(RuntimeError):
            PE.fetch("https://fred.stlouisfed.org/x")
        with self.assertRaises(RuntimeError):
            PE.fetch("http://data.gdeltproject.org/events/index.html")


class GroupedWalk(unittest.TestCase):
    def test_group_offset_learns_conditional_base_rate(self):
        rng = random.Random(1)
        rows = []
        for i in range(2000):
            g = i % 2
            rows.append({"made": _day(i), "settle": _day(i + 1), "x": [0.0], "g": g,
                         "y": 1 if rng.random() < (0.3 if g else 0.02) else 0})
        fc = BL.walk(rows, 1)
        tail = fc[-200:]
        self.assertTrue(all(abs(r["clim"] - 0.16) < 0.03 for r in tail))
        g1 = [r["cclim"] for r, q in zip(tail, rows[-200:]) if q["g"] == 1]
        g0 = [r["cclim"] for r, q in zip(tail, rows[-200:]) if q["g"] == 0]
        self.assertGreater(min(g1), 0.25)
        self.assertLess(max(g0), 0.05)
        self.assertGreater(BL.score_rows(fc, _day(0), None)["bss"], 0.1)

    def test_open_rows_never_learn_and_are_not_scored(self):
        rows = [{"made": _day(i), "settle": _day(i + 1), "x": [1.0], "y": 1} for i in range(100)]
        rows += [{"made": _day(100 + i), "settle": None, "x": [1.0], "y": None} for i in range(5)]
        fc = BL.walk(rows, 1)
        self.assertEqual(len(fc), 105)
        self.assertIsNone(fc[-1]["y"])
        self.assertEqual(BL.score_rows(fc, _day(0), None)["n"], 100)

    def test_gdelt_features_use_strictly_earlier_days(self):
        rows = [{"obs": _day(i), "events": 100.0, "goldstein_sum": 10.0, "conflict": 20.0 + (i % 7),
                 "material_conflict": 5.0, "us_events": 10.0, "us_goldstein_sum": 1.0, "us_conflict": 2.0}
                for i in range(400)]
        g = BL.GdeltFeat(rows)
        x1 = g.x(_day(350))
        rows2 = [dict(r) for r in rows]
        rows2[350]["conflict"] = 99.0  # same-day event must not move the made-day feature
        self.assertEqual(x1, BL.GdeltFeat(rows2).x(_day(350)))
        self.assertIsNone(g.x(_day(100)))


def _fake_corpus(n=900, seed=2):
    """Synthetic corpus with the keys load_corpus returns."""
    from datetime import date, timedelta
    rng = random.Random(seed)
    d0 = date(2020, 1, 1)
    days = []
    d = d0
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    lvl, fx, tgt = 2.0, 1.1, 2.0
    ust, eur, t2, t3, ft = [], [], [], [], []
    for i, day in enumerate(days):
        lvl += rng.gauss(0, 0.05)
        fx *= (1 + rng.gauss(0, 0.004))
        if i % 120 == 60:
            tgt += rng.choice((-0.25, 0.25))
        ust.append((day, lvl))
        eur.append((day, fx))
        t2.append((day, tgt + rng.gauss(0, 0.1)))
        t3.append((day, tgt + rng.gauss(0, 0.05)))
        ft.append((day, tgt))
    cpi = [{"obs": f"{2000 + m // 12}-{m % 12 + 1:02d}-01", "value": 100 + m * 0.2, "pub": f"{2000 + (m + 1) // 12}-{(m + 1) % 12 + 1:02d}-15"}
           for m in range(200)]
    fomc = sorted({days[i] for i in range(30, n, 30)})
    return {"ust10y": ust, "eurusd": eur, "ust2y": t2, "ust3m": t3, "fed_target_hi": ft, "cpi": cpi, "fomc": fomc}


class LiveQuestions(unittest.TestCase):
    def setUp(self):
        self.c = _fake_corpus()
        self.last = self.c["ust10y"][-1][0]
        from datetime import date, timedelta
        self.as_of = (date.fromisoformat(self.last) + timedelta(days=1)).isoformat()
        self._ml_env = mock.patch.dict(os.environ, {"INVEST_AGENT_ML_CHANNELS": ""})
        self._ml_env.start()
        self.addCleanup(self._ml_env.stop)

    def test_open_tail_keeps_labelled_rows_identical(self):
        a = BL.question_forecasts(self.c)
        b = BL.question_forecasts(self.c, open_tail=True)
        for k in ("ust10y_vol_5d", "fed_cut_20d_pool", "ust10y_dir_5d"):
            la = [(r["made"], r["p"]) for r in a[k]]
            lb = [(r["made"], r["p"]) for r in b[k] if r["y"] is not None]
            self.assertEqual(la, lb, k)
            self.assertIsNone(b[k][-1]["y"])

    def test_block_register_settle_scoreboard(self):
        blk = MQ.live_block(self.as_of, corpus=self.c)
        # D-153 questions may join when their series exist; this test covers the D-148 six
        self.assertTrue(set(MQ.LIVE_QUESTIONS) <= set(blk["questions"]))
        self.assertTrue(set(blk["questions"]) - set(MQ.LIVE_QUESTIONS)
                        <= set(MQ.D153_QUESTIONS) | set(MQ.D181_QUESTIONS))
        blk = dict(blk, questions={k: v for k, v in blk["questions"].items() if k in MQ.LIVE_QUESTIONS})
        for q, v in blk["questions"].items():
            self.assertEqual(v["made"], self.last)
            self.assertTrue(v["evidence_id"].startswith(f"mq:{q}:"))
            if v["verdict_vs_climatology"] != "better":
                self.assertEqual(v["p_use"], v["pit_climatology"])
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            with mock.patch.object(MQ, "_now", return_value=self.last + "T21:00:00+00:00"):
                r1 = MQ.register(base, blk)
            r2 = MQ.register(base, blk)
            self.assertEqual(r1["registered"], 6)
            self.assertEqual(r2["registered"], 0)
            self.assertTrue((base / "debate" / self.as_of / "23_model_questions.json").exists())
            # labels unknown: nothing settles
            self.assertEqual(MQ.settle(base, corpus=self.c)["settled"], 0)
            # 25 more observations arrive: everything settles exactly once
            more = _fake_corpus(n=925)
            st = MQ.settle(base, corpus=more)
            self.assertEqual(st["settled"], 6)
            self.assertEqual(MQ.settle(base, corpus=more)["settled"], 0)
            sb = MQ.scoreboard(base)
            self.assertEqual(sb["settled"], 6)
            self.assertEqual(sb["portfolio"]["n_questions"], 6)
            self.assertIn("NOT a skill measure", sb["pooled_raw_brier_note"])
            # a forecast registered after its settle day is excluded from the score (pit_ok False)
            late = dict(blk, questions={k: dict(v, made=_fake_corpus(n=925)["ust10y"][-30][0]) for k, v in
                                        list(blk["questions"].items())[:1]})
            self.assertEqual(MQ.register(base, late)["registered"], 1)
            MQ.settle(base, corpus=more)
            self.assertEqual(MQ.scoreboard(base)["settled"], 6)
            for line in (base / "debate" / "model_questions" / "ledger.jsonl").read_text().splitlines():
                row = json.loads(line)
                body = {k: v for k, v in row.items() if k != "sha256"}
                self.assertEqual(row["sha256"], MQ._sha(body))

    def test_stale_corpus_is_a_gap(self):
        blk = MQ.live_block("2099-01-01", corpus=self.c)
        self.assertEqual(blk["status"], "unavailable")
        self.assertTrue(blk["gaps"])

    def test_portfolio_weights_each_question_once(self):
        per = {"a": {"n": 10000, "brier": 0.05, "brier_ref": 0.10}, "b": {"n": 10, "brier": 0.25, "brier_ref": 0.25}}
        p = MQ.portfolio(per)
        self.assertAlmostEqual(p["portfolio_bss"], 1 - 0.30 / 0.35, places=4)
        self.assertAlmostEqual(p["mean_bss_equal_weight"], 0.25, places=4)

    def test_offline_portfolio_direction_counts_as_climatology(self):
        doc = {"questions": {"ust10y_dir_5d": {"n": 100, "brier": 0.26, "brier_ref": 0.25, "verdict": "worse"},
                             "fed_cut_20d_pool": {"n": 100, "brier": 0.05, "brier_ref": 0.10, "verdict": "better"}}}
        p = MQ.offline_portfolio(doc)
        self.assertAlmostEqual(p["portfolio_bss"], 1 - 0.30 / 0.35, places=4)


class Wiring(unittest.TestCase):
    def test_packet_carries_model_questions(self):
        blk = {"id": "mq:live", "questions": {"fed_cut_20d_pool": {"evidence_id": "mq:fed_cut_20d_pool:2026-10-30"}}}
        pk = build_day_packet({"as_of": "2026-11-03", "free_evidence": {"model_questions": blk}}, {})
        self.assertEqual(pk["model_questions"], blk)
        self.assertEqual(pk["evidence_keys"]["model_questions"], ["mq:fed_cut_20d_pool:2026-10-30"])
        pk2 = build_day_packet({"as_of": "2026-11-03"}, {})
        self.assertIsNone(pk2["model_questions"])

    def test_pipeline_hook_is_box_only(self):
        from agent.daily import pipeline
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(pipeline._model_questions(Path("/nonexistent"), "2026-11-03"))
        with mock.patch.dict(os.environ, {"INVEST_AGENT_DAILY_BOX_ENV": "1", "INVEST_AGENT_MODEL_QUESTIONS": "0"}):
            self.assertIsNone(pipeline._model_questions(Path("/nonexistent"), "2026-11-03"))

    def test_inject_live_section(self):
        doc = {"portfolio": {"live_set_full_corpus": {"n_questions": 6, "portfolio_bss": 0.1}},
               "questions_full_corpus": {"fed_cut_20d_pool": {"n": 10, "bss": 0.39, "verdict": "better"}}}
        for role in ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE"):
            t = IRE.live_questions_section(role, doc)
            self.assertIn("mq:", t)
            self.assertIn("D-148", t)
        self.assertIn("fed_cut_20d_pool: BSS +0.390", IRE.live_questions_section("MAC", doc))


if __name__ == "__main__":
    unittest.main()
