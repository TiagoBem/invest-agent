import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from agent.evaluation import bot_board as B
from agent.evaluation.settlement import QUALITY, TwoFeedSettler, crosscheck_ftd


def bar(d, o, h, l, c):
    return {"t": f"{d}T05:00:00Z", "o": o, "h": h, "l": l, "c": c}


class FakeData:
    def __init__(self, bars):
        self.bars = bars  # {symbol: [bar...]}

    def stock_bars(self, symbols, start, end=None, **kw):
        return {s: [b for b in self.bars.get(s, []) if start <= b["t"][:10] < end] for s in symbols}


def settler(sip, iex, today="2026-11-22"):
    return TwoFeedSettler(data_factory=lambda feed: FakeData(sip if feed == "sip" else iex),
                          today=date.fromisoformat(today))


F = {"fid": "live:t:X:thesis_r0_blind", "date": "2026-11-10", "symbol": "IEF", "direction": "long"}


class TwoFeed(unittest.TestCase):
    def test_agreeing_feeds_settle_derived_only(self):
        s = settler({"IEF": [bar("2026-11-10", 100, 101, 99, 99.8)]}, {"IEF": [bar("2026-11-10", 100, 101, 99, 99.82)]})
        r = s.thesis(F)
        self.assertFalse(r["up"])
        self.assertEqual(r["quality"], QUALITY)
        self.assertNotIn("99.8", r["source"])  # no Alpaca price persisted
        self.assertIn("bp", r["source"])

    def test_disagreeing_direction_stays_open(self):
        s = settler({"IEF": [bar("2026-11-10", 100, 101, 99, 100.05)]}, {"IEF": [bar("2026-11-10", 100, 101, 99, 99.95)]})
        self.assertIsNone(s.thesis(F))

    def test_stale_bar_stays_open(self):
        s = settler({"IEF": [bar("2026-11-09", 100, 101, 99, 99)]}, {"IEF": [bar("2026-11-10", 100, 101, 99, 99)]})
        self.assertIsNone(s.thesis(F))

    def test_feed_gap_stays_open(self):
        s = settler({"IEF": [bar("2026-11-10", 100, 101, 99, 99)]}, {"IEF": [bar("2026-11-10", 100, 101, 99, 98)]})
        self.assertIsNone(s.thesis(F))

    def test_session_not_closed(self):
        s = settler({"IEF": [bar("2026-11-10", 100, 101, 99, 99)]}, {"IEF": [bar("2026-11-10", 100, 101, 99, 99)]},
                    today="2026-11-10")
        self.assertIsNone(s.thesis(F))

    def test_multi_day_horizon_waits_then_uses_last_session(self):
        f = dict(F, target_horizon="2026-11-12 21:00 UTC (IEX close)")
        b = [bar("2026-11-10", 100, 101, 99, 99), bar("2026-11-11", 99, 100, 98, 99.5),
             bar("2026-11-12", 99.5, 102, 99, 101)]
        self.assertIsNone(settler({"IEF": b}, {"IEF": b}, today="2026-11-12").thesis(f))
        r = settler({"IEF": b}, {"IEF": b}).thesis(f)
        self.assertTrue(r["up"])

    def test_levels_walk_and_neither_by_horizon(self):
        f = dict(F, target_price=103.0, invalidation=97.0, target_horizon="2026-11-11")
        b = [bar("2026-11-10", 100, 101, 99, 100), bar("2026-11-11", 100, 101.5, 98, 100)]
        r = settler({"IEF": b}, {"IEF": b}).levels(f, B.levels_outcome)
        self.assertEqual((r["y"], r["result"]), (0, "neither_by_horizon"))
        b2 = [bar("2026-11-10", 100, 101, 99, 100), bar("2026-11-11", 100, 103.5, 99, 103)]
        r = settler({"IEF": b2}, {"IEF": b2}).levels(f, B.levels_outcome)
        self.assertEqual(r["y"], 1)

    def test_bot_board_uses_fallback_and_board_excludes_disputed(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            B.append(base, [{"kind": "forecast", "fid": "live:t:X:thesis_r0_blind", "context": "live", "bot": "QNT",
                             "family": "thesis_r0_blind", "p": 0.6, "ref_p": 0.5, "date": "2026-11-10", "ref_kind": "baseline",
                             "symbol": "IEF", "direction": "long", "ref_price": 100.0}])
            s = settler({"IEF": [bar("2026-11-10", 100, 101, 99, 99)]}, {"IEF": [bar("2026-11-10", 100, 101, 99, 99.01)]})
            with mock.patch.object(B, "iex_bar", return_value=None):
                rows = B.settle(base, fallback=s)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["y"], 0)
            self.assertEqual(rows[0]["settle_quality"], QUALITY)
            self.assertEqual(set(rows[0]["derived"]), {"ret_bps_sip", "ret_bps_iex", "feed_gap_bps", "ref"})
            B.append(base, rows)
            self.assertEqual(B.board(base)["contexts"]["live"]["QNT"]["thesis_r0_blind"]["n"], 1)
            # SEC FTD close of 2026-11-10 (on the next settlement date) above the reference -> dispute
            x = crosscheck_ftd(base, closes={"2026-11-12": {"IEF": 100.5}})
            self.assertEqual(x[0]["result"], "dispute")
            B.append(base, x)
            self.assertEqual(B.board(base)["contexts"]["live"]["QNT"]["thesis_r0_blind"]["n"], 0)

    def test_without_fallback_nothing_settles(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            B.append(base, [{"kind": "forecast", "fid": "f1", "context": "live", "bot": "QNT",
                             "family": "thesis_pre", "p": 0.6, "ref_p": 0.5, "date": "2026-11-10",
                             "symbol": "IEF", "direction": "long"}])
            with mock.patch.object(B, "iex_bar", return_value=None):
                self.assertEqual(B.settle(base), [])

    def test_feedback_file_compact(self):
        from agent.evaluation.feedback import build
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            B.append(base, [{"kind": "forecast", "fid": "f1", "context": "live", "bot": "QNT",
                             "family": "thesis_pre", "p": 0.6, "ref_p": 0.5, "date": "2026-11-10", "symbol": "IEF",
                             "ref_kind": "baseline"},
                            {"kind": "settle", "fid": "f1", "context": "live", "bot": "QNT", "family": "thesis_pre",
                             "y": 1, "brier": 0.16, "brier_ref": 0.25}])
            fb = build(base, B.board(base))
            self.assertEqual(fb["schema"], "bot_feedback/1")
            self.assertEqual(fb["bots"]["QNT"]["cells"][0]["n"], 1)
            self.assertLess(len(json.dumps(fb["bots"]["QNT"])), 4000)


if __name__ == "__main__":
    unittest.main()
