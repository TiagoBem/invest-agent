import tempfile
import unittest
from datetime import date, timedelta

from agent.cot import calendar as CAL, indicators as IND, research as R


class CotCalendarTests(unittest.TestCase):
    def test_matches_published_2026_schedule(self):
        pub = ("01/23 01/30 02/06 02/13 02/20 02/27 03/06 03/13 03/20 03/27 04/03 04/10 04/17 04/24 05/01 05/08 05/15 05/22 05/29 "
               "06/05 06/12 06/22 06/26 07/06 07/10 07/17 07/24 07/31 08/07 08/14 08/21 08/28 09/04 09/11 09/18 09/25 10/02 10/09 "
               "10/16 10/23 10/30 11/06 11/16 11/20 11/30 12/04 12/11 12/18 12/28").split()
        tues = [date(2026, 1, 20) + timedelta(7 * k) for k in range(len(pub))]
        for t, p in zip(tues, pub):
            self.assertEqual(CAL.release_date(t), date(2026, int(p[:2]), int(p[3:])), t)

    def test_known_delays_override(self):
        self.assertEqual(CAL.release_date(date(2013, 10, 8)), date(2013, 11, 8))
        self.assertEqual(CAL.release_date(date(2019, 1, 15)), date(2019, 3, 8))
        self.assertEqual(CAL.release_date(date(2023, 2, 21)), date(2023, 3, 10))
        self.assertEqual(CAL.release_date(date(2025, 10, 21)), date(2025, 12, 2))
        self.assertEqual(CAL.available_utc("2024-06-04"), "2024-06-07T19:30:00Z")      # Friday 15:30 EDT

    def test_never_before_friday_1530_et(self):
        d = date(2001, 1, 2)
        while d < date(2026, 9, 1):
            rel = CAL.release_date(d)
            self.assertGreaterEqual(rel, d + timedelta(3))
            self.assertTrue(CAL.available_utc(d).endswith(("T19:30:00Z", "T20:30:00Z")))     # 15:30 EDT / EST
            d += timedelta(7)


def _rows(n, start=date(2000, 1, 4)):
    out = []
    for k in range(n):
        d = start + timedelta(7 * k)
        out.append({"as_of": d.isoformat(), "oi": 1000.0, "available_utc": CAL.available_utc(d) if d >= date(2000, 10, 1) else None,
                    "cat": {"noncomm": [500.0 + k, 400.0, 10.0], "comm": [300.0, 400.0 + k, None], "nonrept": [190.0, 190.0, None]}})
    return out


class CotPanelTests(unittest.TestCase):
    def setUp(self):
        rows = _rows(300)
        idx, d = {}, date(2000, 1, 3)
        for k in range(300 * 7):
            dd = d + timedelta(k)
            if dd.weekday() < 5:
                idx[dd.isoformat()] = 1 + 0.0001 * k
        self.P = R.Panel("X", "fx", rows, [], idx, end="2005-01-01")

    def test_execution_after_release_and_seal(self):
        for j in range(len(self.P.E)):
            k = self.P.K[j]
            self.assertGreater(self.P.E[j], CAL.release_date(date.fromisoformat(self.P.rows[k]["as_of"])).isoformat())
        self.assertLess(self.P.E[-1], "2005-01-08")
        self.assertLess(self.P.E[-2], "2005-01-01")

    def test_lookahead_refused(self):
        P = self.P
        P.K[10] = P.K[10] + 1                 # tamper: next week's report (released after the decision)
        with self.assertRaises(R.LookAhead):
            P.k(10)

    def test_indicators_trailing(self):
        x = [float(i) for i in range(10)] + [None, 3.0]
        p = IND.percentile(x, 5)
        self.assertEqual(p[4], 1.0)
        self.assertIsNone(p[10])
        z = IND.zscore([1.0, 2.0, 3.0, 4.0, 5.0], 5)
        self.assertAlmostEqual(z[-1], 2 / (2 ** 0.5), places=6)
        self.assertEqual(IND.net_oi(_rows(1)[0], "noncomm"), 0.1)


class CotStoreTests(unittest.TestCase):
    def test_append_only(self):
        from agent.cot import store
        with tempfile.TemporaryDirectory() as d:
            from pathlib import Path
            old = store.PARSED
            store.PARSED = Path(d)
            try:
                (Path(d) / "legacy_fut__v.jsonl.gz").write_text("x")
                with self.assertRaises(FileExistsError):
                    store.build("v")
            finally:
                store.PARSED = old

    def test_norm(self):
        from agent.cot.store import norm
        self.assertEqual(norm(' Total Reportable Positions-Long (All)'), "total_reportable_positions_long_all")
        self.assertEqual(norm("Swap__Positions_Short_All"), "swap_positions_short_all")


if __name__ == "__main__":
    unittest.main()


class CotFirstPublicationTests(unittest.TestCase):
    def test_tff_backcast_not_available_before_release(self):
        self.assertEqual(CAL.available_utc_report("tff_fut", "2008-03-04")[:10], "2010-12-03")
        self.assertEqual(CAL.available_utc_report("tff_fut", "2011-03-01")[:10], "2011-03-04")
        self.assertEqual(CAL.available_utc_report("disagg_fut", "2007-01-02")[:10], "2010-05-07")
        self.assertEqual(CAL.available_utc_report("legacy_fut", "2007-01-02")[:10], "2007-01-05")
