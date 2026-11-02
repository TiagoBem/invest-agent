"""Point-in-time historical sim: leakage, release lag, brakes, accelerated weeks."""
import json
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from historical_sim.batch import run_batch  # noqa: E402
from historical_sim.clock import START, TARGET, iter_weeks, mode_for, single_stock_bar, week_count  # noqa: E402
from historical_sim.corpus import Corpus, GdeltBucket, Point, pub_from_dateadded, visible_gdelt, visible_points  # noqa: E402
from historical_sim.cycle import build_packet, fresh_book, run_week  # noqa: E402
from historical_sim.debate import DebateScheduler  # noqa: E402
from historical_sim.gdelt_parse import parse_line  # noqa: E402
from historical_sim.ledger import Ledger, agent_view  # noqa: E402
from historical_sim.prepare import RefusedSource, fetch_url  # noqa: E402
from agent.core.pit import LeakageError  # noqa: E402


def _pt(pub, obs, value, series="JKP:usa:mkt"):
    return Point(pub, obs, value, series)


def _month_end(y, m):
    if m == 12:
        return date(y + 1, 1, 1) - timedelta(days=1)
    return date(y, m + 1, 1) - timedelta(days=1)


def _mkt_months(start_y, start_m, n, rets):
    out = []
    y, m = start_y, start_m
    for i in range(n):
        obs = _month_end(y, m)
        pub = datetime(obs.year, obs.month, obs.day, tzinfo=timezone.utc) + timedelta(days=1)
        out.append(_pt(pub, obs.isoformat(), rets[i % len(rets)]))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


class CalendarAndGates(unittest.TestCase):
    def test_week_grid_reaches_target(self):
        weeks = list(iter_weeks())
        self.assertEqual(weeks[0], START)
        self.assertEqual(weeks[-1], TARGET)
        self.assertEqual(len(weeks), week_count())
        self.assertGreater(len(weeks), 2400)
        self.assertTrue(all((b - a).days == 7 for a, b in zip(weeks, weeks[1:])))

    def test_mode_switch_date(self):
        self.assertEqual(mode_for(date(1979, 1, 2)), "reduced")
        self.assertEqual(mode_for(date(2000, 1, 3)), "reduced")
        self.assertEqual(mode_for(date(2016, 12, 11)), "reduced")
        self.assertEqual(mode_for(date(2016, 12, 12)), "full")

    def test_single_stock_refused_before_iex(self):
        early = datetime(2000, 1, 3, 21, tzinfo=timezone.utc)
        with self.assertRaises(LeakageError):
            single_stock_bar(early, "AAPL")
        late = datetime(2016, 12, 12, 21, tzinfo=timezone.utc)
        self.assertIsNone(single_stock_bar(late, "AAPL"))

    def test_fred_and_yahoo_refused(self):
        for url in ("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10",
                    "https://query1.finance.yahoo.com/v8/finance/chart/SPY",
                    "https://stooq.com/q/d/l/?s=spy.us"):
            with self.assertRaises(RefusedSource):
                fetch_url(url)


class ReleaseLag(unittest.TestCase):
    def test_dateadded_not_event_date(self):
        pub = pub_from_dateadded("20130203")
        self.assertEqual(pub.date().isoformat(), "2013-02-04")
        self.assertNotEqual(pub.date().isoformat(), "1979-01-01")

    def test_parse_line_drops_missing_dateadded_and_does_not_use_sqldate_as_pub(self):
        cols = [b""] * 57
        cols[1] = b"19790101"
        cols[29] = b"4"
        cols[31] = b"3"
        cols[34] = b"1.5"
        cols[51] = b"US"
        cols[56] = b"20130203"
        rec = parse_line(b"\t".join(cols))
        self.assertEqual(rec["sql"], "1979-01-01")
        self.assertEqual(rec["pub"].date().isoformat(), "2013-02-04")
        cols[56] = b""
        self.assertIsNone(parse_line(b"\t".join(cols)))

    def test_1979_clock_cannot_see_2013_release(self):
        pub = pub_from_dateadded("20130203")
        g = GdeltBucket(pub, "2013-02-03", "1979-01-01", 10, 10, 1.0, 4, 6, 1)
        corpus = Corpus(gdelt=[g])
        early = datetime(1979, 1, 2, 21, tzinfo=timezone.utc)
        later = datetime(2013, 2, 3, 21, tzinfo=timezone.utc)  # still DATEADDED's own day
        opened = datetime(2013, 2, 4, 21, tzinfo=timezone.utc)
        self.assertEqual(visible_gdelt(corpus, early), [])
        self.assertEqual(visible_gdelt(corpus, later), [])
        self.assertEqual(len(visible_gdelt(corpus, opened)), 1)
        packet = build_packet(corpus, early, [])
        self.assertIn("gdelt_unpublished", packet["gaps"])
        self.assertIsNone(packet["gdelt_week_events"])
        opened_packet = build_packet(corpus, opened, [])
        self.assertEqual(opened_packet["gdelt_week_events"], 0)
        self.assertIn("gdelt_corpus_has_no_events_this_week", opened_packet["gaps"])


class LeakageWeeks(unittest.TestCase):
    def _corpus(self):
        # 14 months so 1979-01-02 has 12 published months (through 1978-12) and January is still ahead.
        # Index 14 from 1977-11 is January 1979 (published 1979-02-01). Earlier months vary so vol is not zero.
        rets = [0.01, -0.02, 0.015, 0.005, -0.01, 0.02, 0.004, 0.012, -0.008, 0.009,
                0.003, -0.006, 0.011, -0.004, 0.123456, -0.02]
        mkt = _mkt_months(1977, 11, 16, rets)
        # plant: the 0.123456 must be January 1979, published 1979-02-01
        jan = [p for p in mkt if p.value == 0.123456][0]
        self.assertEqual(jan.obs, "1979-01-31")
        self.assertEqual(jan.pub.date().isoformat(), "1979-02-01")
        future = _pt(datetime(2026, 1, 1, tzinfo=timezone.utc), "2025-12-31", 9.99)
        return Corpus(mkt=mkt + [future])

    def test_packet_hides_future_return(self):
        corpus = self._corpus()
        as_of = datetime(1979, 1, 2, 21, tzinfo=timezone.utc)
        packet = build_packet(corpus, as_of, [])
        values = [p["value"] for p in packet["mkt_tail"]]
        self.assertNotIn(0.123456, values)
        self.assertNotIn(9.99, values)
        visible = visible_points(corpus.mkt, corpus._mkt_pubs, as_of)
        self.assertTrue(all(p.pub <= as_of for p in visible))

    def test_three_weeks_score_only_after_publication(self):
        corpus = self._corpus()
        book = fresh_book()
        experience = []
        prev = None
        records = []
        # 1979-01-02, +7, +7 ... through the week that contains 1979-02-01
        d = date(1979, 1, 2)
        for _ in range(6):
            as_of = datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc)
            rec = run_week(corpus, as_of, book, experience, prev)
            records.append(rec)
            book["as_of"] = as_of
            prev = as_of
            d += timedelta(days=7)
        early = json.dumps(records[0])
        self.assertNotIn("0.123456", early)
        self.assertEqual(records[0]["market"]["action"], "set")
        self.assertEqual(records[0]["market"]["earns"], "1979-01")
        reveal = [r for r in records if any(s.get("month") == "1979-01" for s in r["settled"])]
        self.assertTrue(reveal)
        self.assertGreaterEqual(reveal[0]["as_of"][:10], "1979-02-01")
        self.assertIn(0.123456, [s["ret"] for s in reveal[0]["settled"]])
        # clock will not go backward
        with self.assertRaises(LeakageError):
            run_week(corpus, prev, book, experience, prev)

    def test_batch_agent_view_and_speed(self):
        corpus = self._corpus()
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            t0 = time.monotonic()
            # 40 weeks from the real grid is enough to cross a settlement and stay fast
            progress = run_batch(corpus, td / "ledger.jsonl", td / "progress.json", max_weeks=40)
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 15.0)
            self.assertEqual(progress["weeks_completed"], 40)
            ledger = Ledger(td / "ledger.jsonl")
            self.assertTrue(ledger.verify().ok)
            entries = ledger.entries()
            early_asof = datetime(1979, 1, 2, 21, tzinfo=timezone.utc)
            view = agent_view(entries, early_asof)
            self.assertEqual(len(view), 1)
            blob = json.dumps(view)
            self.assertNotIn("0.123456", blob)
            self.assertEqual(entries[0]["record_type"], "run_open")
            self.assertIn("weight training", entries[0]["not"])


class DebateCadence(unittest.TestCase):
    def test_switches_to_quarterly_after_twelve_slow_months(self):
        s = DebateScheduler()
        for i in range(12):
            self.assertEqual(s.due(date(1979, i % 12 + 1, 2) if False else date(1979 + i // 12, (i % 12) + 1, 2),
                                   None if i == 0 else date(1979, 1, 1), False), "monthly")
            s.observe(61.0, ok=True)
        self.assertEqual(s.cadence, "quarterly")
        self.assertEqual(s.switches[-1]["to"], "quarterly")
        # shock weeks get an extra slot; a non-quarter month does not
        self.assertEqual(s.due(date(1980, 2, 5), date(1980, 1, 29), True), "shock")
        self.assertIsNone(s.due(date(1980, 2, 5), date(1980, 1, 29), False))

    def test_no_provider_blocks_without_a_fake_transcript(self):
        s = DebateScheduler()
        s.observe(0.01, ok=False)
        self.assertEqual(s.cadence, "blocked_no_provider")
        self.assertIsNone(s.due(date(1979, 2, 6), date(1979, 1, 30), True))


def _debate_body(lesson, *, pre=0.55, post=0.52, evidence=None):
    return {
        "blind_p": pre,
        "challenger": "the packet only has published months; a missing feed is a gap",
        "judge_p": post,
        "m0_pre": pre,
        "m0_post": post,
        "change_reason": "challenger weighed the gaps" if pre != post else "",
        "new_evidence": list(evidence or []),
        "lesson": lesson,
    }


class AdvancedDaily(unittest.TestCase):
    def test_daily_grid_from_2000(self):
        from historical_sim.sessions import (first_session_on_or_after, is_nyse_session, iter_trading_days,
                                             trading_day_count)
        days = list(iter_trading_days(date(2000, 1, 3), TARGET))
        self.assertEqual(first_session_on_or_after(date(2000, 1, 1)), date(2000, 1, 3))
        self.assertEqual(days[0], date(2000, 1, 3))
        self.assertEqual(days[-1], TARGET)
        self.assertEqual(len(days), 6742)
        self.assertEqual(trading_day_count(date(2000, 1, 3), TARGET), 6742)
        self.assertTrue(all(is_nyse_session(d) and d.weekday() < 5 for d in days))
        closed = [date(2000, 1, 1), date(2000, 1, 2), date(2000, 1, 17), date(2001, 9, 11), date(2001, 9, 14),
                  date(2004, 6, 11), date(2007, 1, 2), date(2012, 10, 29), date(2018, 12, 5), date(2022, 6, 20),
                  date(2025, 1, 9), date(2026, 4, 3), date(2026, 7, 3)]
        self.assertTrue(all(d not in days for d in closed))
        # 2021-06-18 was a federal Juneteenth observance and an NYSE session.
        self.assertIn(date(2021, 6, 18), days)
        self.assertIn(date(2016, 12, 12), days)
        self.assertLess(abs(6742 * 10 / 3600 - 19), 1.0)
        self.assertLess(abs(6742 * 30 / 3600 - 56), 1.0)

    def _corpus(self):
        rets = [0.01, -0.02, 0.015, 0.005, -0.01, 0.02, 0.004, 0.012, -0.008, 0.009,
                0.003, -0.006, 0.011, -0.004, 0.123456, -0.02]
        mkt = _mkt_months(1977, 11, 16, rets)
        secret = _pt(datetime(2000, 1, 5, tzinfo=timezone.utc), "1999-12-31", 0.424242)
        future = _pt(datetime(2026, 1, 1, tzinfo=timezone.utc), "2025-12-31", 9.99)
        return Corpus(mkt=mkt + [secret, future])

    def _paths(self, td):
        td = Path(td)
        return td / "ledger_advanced.jsonl", td / "progress_advanced.json", td / "lessons.jsonl", td / "debate_queue"

    def test_force_advance_and_file_round_trip_and_lessons(self):
        from historical_sim.advanced_batch import apply_debate, run_advanced
        from historical_sim.debate_file import FileDebateProvider
        from historical_sim.lessons import lessons_for_paper
        import threading
        # Gate wiring: confidence rose with no new evidence, so the new weight is scaled and p stays at pre.
        gated = apply_debate({"action": "set", "weight": 0.03, "p_up": 0.55},
                             _debate_body("scale", pre=0.40, post=0.80))
        self.assertTrue(gated["anti_escalation"])
        self.assertAlmostEqual(gated["weight_scale"], 0.5)
        self.assertEqual(gated["p_override"], 0.40)
        with tempfile.TemporaryDirectory() as td:
            ledger_p, progress_p, lessons_p, queue = self._paths(td)
            # Provider-level round trip: the response arrives only after packet.json is on disk.
            prov = FileDebateProvider(queue, wait_seconds=2.0, poll=0.02)
            packet = {"as_of": "2000-01-03T21:00:00Z", "gaps": ["gdelt_unpublished"], "mkt_tail": [],
                      "experience_tail": []}

            def writer():
                day = queue / "2000-01-03"
                for _ in range(100):
                    if (day / "packet.json").exists():
                        break
                    time.sleep(0.02)
                (day / "response.json").write_text(json.dumps(_debate_body(
                    "Missing GDELT is a gap, not a quiet week.", evidence=["gdelt_unpublished"])), encoding="utf-8")

            th = threading.Thread(target=writer)
            th.start()
            out = prov.complete({"packet": packet, "m0_proposal": {"action": "abstain"}})
            th.join()
            self.assertEqual(out["output"]["blind_p"], 0.55)
            self.assertEqual(out["output"]["lesson"], "Missing GDELT is a gap, not a quiet week.")
            written = json.loads((queue / "2000-01-03" / "packet.json").read_text(encoding="utf-8"))
            self.assertEqual(written["packet"]["gaps"], ["gdelt_unpublished"])
            self.assertNotIn("9.99", json.dumps(written))
            # That queue dir is reused below; drop the probe day so the batch writes a fresh packet.
            (queue / "2000-01-03" / "response.json").unlink()

            def seed(days):
                for d in days:
                    folder = queue / d
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / "response.json").write_text(json.dumps(_debate_body(
                        f"lesson {d}", evidence=[])), encoding="utf-8")

            # Friday 2000-01-07 then Monday 2000-01-10. Responses are already there, so the wait returns at once.
            seed(["2000-01-07", "2000-01-10"])
            t0 = time.monotonic()
            progress = run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                                    provider=FileDebateProvider(queue, wait_seconds=30.0, poll=0.01),
                                    max_days=2, start=date(2000, 1, 7))
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 2.0)
            self.assertEqual((date(2000, 1, 10) - date(2000, 1, 7)).days, 3)
            self.assertEqual(progress["days_completed"], 2)
            self.assertEqual(progress["last_as_of"][:10], "2000-01-10")
            self.assertEqual(progress["days_debate_ok"], 2)
            self.assertEqual(progress["cadence"], "daily")
            ledger = Ledger(ledger_p)
            self.assertTrue(ledger.verify().ok)
            self.assertEqual([e["as_of"][:10] for e in ledger.days()], ["2000-01-07", "2000-01-10"])
            self.assertEqual(ledger.entries()[0]["record_type"], "run_open")
            self.assertEqual(ledger.entries()[0]["weekly_ledger"], "not modified")
            lessons = lessons_for_paper(path=lessons_p)
            self.assertEqual([e["lesson"] for e in lessons], ["lesson 2000-01-07", "lesson 2000-01-10"])
            early = lessons_for_paper(datetime(2000, 1, 7, 21, tzinfo=timezone.utc), lessons_p)
            self.assertEqual(len(early), 1)
            self.assertEqual(early[0]["as_of"][:10], "2000-01-07")
            # Resume appends the next session once and does not duplicate lessons.
            seed(["2000-01-11"])
            again = run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                                 provider=FileDebateProvider(queue, wait_seconds=30.0, poll=0.01),
                                 max_days=3, start=date(2000, 1, 7))
            self.assertEqual(again["days_completed"], 3)
            self.assertEqual(again["lessons_appended"], 3)
            self.assertEqual(len(lessons_for_paper(path=lessons_p)), 3)
            from agent.common import hashchain
            self.assertTrue(hashchain.verify(lessons_p).ok)

    def test_timeout_advances_and_packet_has_no_future(self):
        from historical_sim.advanced_batch import run_advanced
        from historical_sim.debate_file import FileDebateProvider
        corpus = self._corpus()
        with tempfile.TemporaryDirectory() as td:
            ledger_p, progress_p, lessons_p, queue = self._paths(td)
            t0 = time.monotonic()
            progress = run_advanced(corpus, ledger_p, progress_p, lessons_p,
                                    provider=FileDebateProvider(queue, wait_seconds=0.05, poll=0.01),
                                    max_days=2, start=date(2000, 1, 3))
            self.assertLess(time.monotonic() - t0, 2.0)
            self.assertEqual(progress["days_debate_timeout"], 2)
            self.assertEqual(progress["phase"], "partial")
            days = Ledger(ledger_p).days()
            self.assertEqual([e["as_of"][:10] for e in days], ["2000-01-03", "2000-01-04"])
            self.assertTrue(all(e["debate_status"] == "debate_timeout" for e in days))
            blob = json.dumps(days) + (lessons_p.read_text(encoding="utf-8"))
            self.assertNotIn("0.424242", blob)
            self.assertNotIn("9.99", blob)
            self.assertIn("debate_timeout", lessons_p.read_text(encoding="utf-8"))
            for day in ("2000-01-03", "2000-01-04"):
                body = json.loads((queue / day / "packet.json").read_text(encoding="utf-8"))
                text = json.dumps(body)
                self.assertNotIn("0.424242", text)
                self.assertNotIn("9.99", text)
                self.assertIn("gdelt_unpublished", body["packet"]["gaps"])
                self.assertIsNone(body["packet"]["iex"])
                self.assertNotIn("iex_bars_not_loaded", body["packet"]["gaps"])
                self.assertTrue(all(p["pub"] <= body["as_of"] for p in body["packet"]["mkt_tail"]))
        with tempfile.TemporaryDirectory() as td:
            ledger_p, progress_p, lessons_p, queue = self._paths(td)
            run_advanced(corpus, ledger_p, progress_p, lessons_p,
                         provider=FileDebateProvider(queue, wait_seconds=0.05, poll=0.01),
                         max_days=1, start=date(2016, 12, 12), target=date(2016, 12, 12))
            full = json.loads((queue / "2016-12-12" / "packet.json").read_text(encoding="utf-8"))
            self.assertEqual(full["packet"]["mode"], "full")
            self.assertIn("iex_bars_not_loaded", full["packet"]["gaps"])
            self.assertIsNone(full["packet"]["iex"])
            self.assertNotIn("9.99", json.dumps(full))

    def test_malformed_response_falls_back_without_stopping(self):
        from historical_sim.advanced_batch import run_advanced
        from historical_sim.debate_file import FileDebateProvider
        with tempfile.TemporaryDirectory() as td:
            ledger_p, progress_p, lessons_p, queue = self._paths(td)
            folder = queue / "2000-01-03"
            folder.mkdir(parents=True)
            (folder / "response.json").write_text(json.dumps({"blind_p": 0.4, "lesson": "2008-09-15 was already known"}),
                                                  encoding="utf-8")
            progress = run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                                    provider=FileDebateProvider(queue, wait_seconds=1.0, poll=0.01),
                                    max_days=1, start=date(2000, 1, 3))
            self.assertEqual(progress["days_completed"], 1)
            self.assertEqual(progress["days_debate_malformed"], 1)
            day = Ledger(ledger_p).days()[0]
            self.assertEqual(day["debate_status"], "debate_malformed")
            self.assertIsNone(day["debate"]["challenger"])
            self.assertIn("M0 only", lessons_p.read_text(encoding="utf-8"))

    def test_weekly_baseline_names_are_refused(self):
        from historical_sim.advanced_batch import run_advanced
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            with self.assertRaises(RuntimeError):
                run_advanced(Corpus(), td / "ledger.jsonl", td / "progress_advanced.json", td / "lessons.jsonl",
                             max_days=1)
            with self.assertRaises(RuntimeError):
                run_advanced(Corpus(), td / "ledger_advanced.jsonl", td / "progress.json", td / "lessons.jsonl",
                             max_days=1)

    def test_cli_advanced_flags_do_not_touch_weekly_files(self):
        from historical_sim.cli import main
        weekly_ledger = ROOT / "studies" / "historical_sim" / "ledger.jsonl"
        weekly_progress = ROOT / "studies" / "historical_sim" / "progress.json"
        before = (weekly_ledger.read_bytes(), weekly_progress.read_bytes())
        with tempfile.TemporaryDirectory() as td:
            code = main(["--mode", "advanced", "--from", "2000-01-03", "--step", "daily",
                         "--max-days", "1", "--studies-dir", td, "--wait-seconds", "0.05"])
            self.assertEqual(code, 0)
            progress = json.loads((Path(td) / "progress_advanced.json").read_text(encoding="utf-8"))
            self.assertEqual(progress["days_completed"], 1)
            self.assertEqual(progress["days_debate_timeout"], 1)
            self.assertEqual(progress["start_date"], "2000-01-03")
            self.assertEqual(progress["tree"], "advanced_lived")
            self.assertTrue(progress["rule_tree_untouched"])
            self.assertFalse(progress["retry_timeouts"])
            self.assertFalse((Path(td) / "ledger.jsonl").exists())
            self.assertFalse((Path(td) / "progress.json").exists())
        self.assertEqual(before, (weekly_ledger.read_bytes(), weekly_progress.read_bytes()))

    @unittest.skipUnless((ROOT / "studies" / "historical_sim" / "advanced" / "lessons.jsonl").exists(),
                         "rule_dac_v1 lessons.jsonl not in this tree (e.g. an export without the studies outputs)")
    def test_lived_tree_does_not_open_rule_or_weekly_files(self):
        from historical_sim.advanced_batch import run_advanced
        from historical_sim.clock import LIVED_DIR_NAME, lived_studies_dir
        rule = ROOT / "studies" / "historical_sim" / "advanced"
        weekly = ROOT / "studies" / "historical_sim"
        watched = [
            rule / "lessons.jsonl",
            rule / "decisions.jsonl",
            rule / "progress_advanced.json",
            rule / "state.json",
            weekly / "ledger.jsonl",
            weekly / "progress.json",
        ]
        before = [p.read_bytes() for p in watched]
        self.assertEqual(lived_studies_dir().name, LIVED_DIR_NAME)
        self.assertNotEqual(lived_studies_dir().resolve(), rule.resolve())
        with self.assertRaises(RuntimeError):
            run_advanced(Corpus(), rule / "ledger_advanced.jsonl", rule / "progress_advanced.json",
                         rule / "lessons.jsonl", max_days=1)
        with self.assertRaises(RuntimeError):
            run_advanced(Corpus(), weekly / "ledger.jsonl", weekly / "progress_advanced.json",
                         weekly / "lessons.jsonl", max_days=1)
        with self.assertRaises(RuntimeError):
            run_advanced(Corpus(), weekly / "ledger_advanced.jsonl", weekly / "progress.json",
                         rule / "lessons.jsonl", max_days=1)
        self.assertEqual(before, [p.read_bytes() for p in watched])

    @unittest.skipUnless((ROOT / "studies" / "historical_sim" / "advanced" / "lessons.jsonl").exists(),
                         "rule_dac_v1 lessons.jsonl not in this tree (e.g. an export without the studies outputs)")
    def test_lesson_dual_read_prefers_lived_then_rule(self):
        from historical_sim.lessons import append_lesson, lessons_for_paper, read_lessons
        from historical_sim import read_lessons as reader
        self.assertFalse(hasattr(reader, "OUT"))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            rule = td / "rule.jsonl"
            lived = td / "lived.jsonl"
            rule.write_text(
                "\n".join([
                    json.dumps({"record_type": "day", "day": "2000-01-03", "as_of": "2000-01-03T21:00:00Z",
                                "lesson": "rule day", "brain": "rule_dac_v1",
                                "gaps": ["gdelt_not_loaded_locally"]}),
                    json.dumps({"record_type": "day", "day": "2000-01-04", "as_of": "2000-01-04T21:00:00Z",
                                "lesson": "rule only", "brain": "rule_dac_v1"}),
                    json.dumps({"record_type": "consolidated", "day": "2000-02-01", "month": "2000-01",
                                "lesson": "month rollup", "brain": "orchestrator_stats"}),
                ]) + "\n",
                encoding="utf-8",
            )
            append_lesson(lived, {"as_of": "2000-01-03T21:00:00Z", "available_at": "2000-01-03T21:00:00Z",
                                  "lesson": "lived day", "debate_status": "ok"})
            rows = lessons_for_paper(root="auto", rule_path=rule, lived_path=lived)
            days = {r["as_of"][:10]: r for r in rows if r.get("record_type") != "consolidated"}
            self.assertEqual(days["2000-01-03"]["lesson"], "lived day")
            self.assertEqual(days["2000-01-03"]["source_root"], "advanced_lived")
            self.assertEqual(days["2000-01-04"]["lesson"], "rule only")
            self.assertEqual(days["2000-01-04"]["source_root"], "advanced")
            cons = [r for r in rows if r.get("record_type") == "consolidated"]
            self.assertEqual(len(cons), 1)
            self.assertEqual(cons[0]["source_root"], "advanced")
            self.assertEqual(cons[0]["lesson"], "month rollup")
            early = lessons_for_paper(datetime(2000, 1, 3, 21, tzinfo=timezone.utc),
                                      root="auto", rule_path=rule, lived_path=lived)
            self.assertEqual([r["as_of"][:10] for r in early], ["2000-01-03"])
            rule_only = lessons_for_paper(root="advanced", rule_path=rule, lived_path=lived)
            self.assertIn("rule day", [r["lesson"] for r in rule_only])
            self.assertTrue(all(r["source_root"] == "advanced" for r in rule_only))
            lived_only = lessons_for_paper(root="advanced_lived", rule_path=rule, lived_path=lived)
            self.assertEqual([r["lesson"] for r in lived_only], ["lived day"])
            append_lesson(lived, {"as_of": "2000-01-03T21:00:00Z", "available_at": "2000-01-03T21:00:00Z",
                                  "lesson": "lived retry", "debate_status": "ok"}, supersede=True)
            self.assertEqual(len(read_lessons(lived)), 2)
            merged = lessons_for_paper(root="auto", rule_path=rule, lived_path=lived)
            winner = [r for r in merged if r.get("as_of", "").startswith("2000-01-03")][0]
            self.assertEqual(winner["lesson"], "lived retry")
        rule_file = ROOT / "studies" / "historical_sim" / "advanced" / "lessons.jsonl"
        before = rule_file.read_bytes()
        sample = reader.tail(1, "day", "advanced")
        self.assertEqual(sample[0]["source_root"], "advanced")
        self.assertEqual(sample[0]["record_type"], "day")
        self.assertEqual(rule_file.read_bytes(), before)

    def test_retry_timeouts_reopens_only_retryable_days(self):
        from historical_sim.advanced_batch import _reopen, run_advanced
        from historical_sim.debate_file import FileDebateProvider
        from historical_sim.lessons import lessons_for_paper
        from agent.common import hashchain
        self.assertFalse(_reopen({"debate_status": "ok"}, True))
        self.assertFalse(_reopen({"debate_status": "m0_gate_rejected"}, True))
        self.assertFalse(_reopen({"debate_status": "debate_timeout"}, False))
        self.assertTrue(_reopen({"debate_status": "debate_timeout"}, True))
        self.assertTrue(_reopen({"debate_status": "debate_malformed"}, True))
        self.assertTrue(_reopen({"debate_status": "debate_unavailable"}, True))
        self.assertFalse(_reopen(None, True))

        class Counting:
            def __init__(self):
                self.calls = []

            def complete(self, req):
                self.calls.append(req["packet"]["as_of"][:10])
                return {"output": _debate_body(f"lived {req['packet']['as_of'][:10]}")}

        with tempfile.TemporaryDirectory() as td:
            ledger_p, progress_p, lessons_p, queue = self._paths(td)
            run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                         provider=FileDebateProvider(queue, wait_seconds=0.05, poll=0.01),
                         max_days=1, start=date(2000, 1, 3))
            self.assertEqual(Ledger(ledger_p).days()[0]["debate_status"], "debate_timeout")
            folder = queue / "2000-01-04"
            folder.mkdir(parents=True)
            (folder / "response.json").write_text(json.dumps(_debate_body("day two")), encoding="utf-8")
            (queue / "2000-01-03" / "response.json").write_text(
                json.dumps(_debate_body("late response must wait for the flag")), encoding="utf-8")
            held = run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                                provider=FileDebateProvider(queue, wait_seconds=2.0, poll=0.01),
                                max_days=2, start=date(2000, 1, 3))
            self.assertEqual(held["days_debate_timeout"], 1)
            self.assertEqual(held["days_debate_ok"], 1)
            self.assertFalse(held["retry_timeouts"])
            frozen = ledger_p.read_bytes()
            counter = Counting()
            opened = run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                                  provider=counter, max_days=2, start=date(2000, 1, 3),
                                  retry_timeouts=True)
            self.assertEqual(counter.calls, ["2000-01-03"])
            self.assertTrue(opened["retry_timeouts"])
            self.assertEqual(opened["days_completed"], 2)
            self.assertEqual(opened["days_debate_ok"], 2)
            self.assertEqual(opened["days_debate_timeout"], 0)
            self.assertTrue(ledger_p.read_bytes().startswith(frozen))
            days = Ledger(ledger_p).days()
            self.assertEqual([e["as_of"][:10] for e in days], ["2000-01-03", "2000-01-04", "2000-01-03"])
            self.assertEqual(days[-1]["debate_status"], "ok")
            merged = lessons_for_paper(root="advanced_lived", lived_path=lessons_p)
            by_day = {r["as_of"][:10]: r["lesson"] for r in merged}
            self.assertEqual(by_day["2000-01-03"], "lived 2000-01-03")
            self.assertEqual(by_day["2000-01-04"], "day two")
            self.assertTrue(hashchain.verify(lessons_p).ok)
            again = Counting()
            run_advanced(self._corpus(), ledger_p, progress_p, lessons_p,
                         provider=again, max_days=2, start=date(2000, 1, 3), retry_timeouts=True)
            self.assertEqual(again.calls, [])
            self.assertEqual(len(Ledger(ledger_p).days()), 3)


class PR3IntegrationGuards(unittest.TestCase):
    """D-134: both lived runners honour paused_quota and one directory has one writer."""

    def _paused(self, root: Path) -> bytes:
        status = root / "control" / "status.json"
        status.parent.mkdir(parents=True)
        status.write_text(json.dumps({"phase": "paused_quota", "days_done": 7}), encoding="utf-8")
        return status.read_bytes()

    def test_host_queue_runner_refuses_paused_quota_and_keeps_the_file(self):
        from historical_sim import advanced
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "lived"
            before = self._paused(root)
            saved = advanced.OUT
            try:
                with self.assertRaises(RuntimeError):
                    advanced.run(date(2000, 1, 5), max_days=1, out_dir=root)
            finally:
                advanced.OUT = saved
            self.assertEqual((root / "control" / "status.json").read_bytes(), before)
            self.assertFalse((root / "state.json").exists())
            self.assertFalse((root / "decisions.jsonl").exists())

    def test_single_writer_detection(self):
        from historical_sim.control import assert_single_writer, lived_writer
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertIsNone(lived_writer(root))
            assert_single_writer(root, "host_queue")
            assert_single_writer(root, "file_queue")
            (root / "state.json").write_text("{}", encoding="utf-8")
            self.assertEqual(lived_writer(root), "host_queue")
            assert_single_writer(root, "host_queue")
            with self.assertRaises(RuntimeError):
                assert_single_writer(root, "file_queue")
            (root / "ledger_advanced.jsonl").write_text("", encoding="utf-8")
            self.assertEqual(lived_writer(root), "mixed")
            with self.assertRaises(RuntimeError):
                assert_single_writer(root, "host_queue")
            with self.assertRaises(ValueError):
                assert_single_writer(root, "other")

    def test_file_queue_runner_refuses_a_host_queue_directory(self):
        from historical_sim.advanced_batch import run_advanced
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "state.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(RuntimeError) as cm:
                run_advanced(None, root / "ledger_advanced.jsonl", root / "progress_advanced.json",
                             root / "lessons.jsonl")
            self.assertIn("host_queue", str(cm.exception))
            self.assertFalse((root / "ledger_advanced.jsonl").exists())

    def test_reader_keeps_the_legacy_root_names(self):
        from historical_sim import read_lessons as reader
        self.assertEqual(reader.normalize_root("lived"), "advanced_lived")
        self.assertEqual(reader.normalize_root("rule"), "advanced")
        self.assertEqual(reader.normalize_root("auto"), "auto")
        for name in ("auto", "advanced", "advanced_lived", "lived", "rule"):
            self.assertIn(name, reader.ALL_ROOTS)


if __name__ == "__main__":
    unittest.main()
