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


if __name__ == "__main__":
    unittest.main()
