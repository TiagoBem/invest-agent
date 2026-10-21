import unittest

from agent.cot import equity as E


def row(code, as_of, long, short, oi):
    return {"code": code, "as_of": as_of, "oi": str(oi), "cat": {"noncomm": [long, short, 0.0]}}


class T(unittest.TestCase):
    def test_month_cut_excludes_last_day_release(self):
        self.assertEqual(E.month_cut("2023-03"), "2023-03-31T00:00:00Z")
        self.assertEqual(E.month_cut("2024-02"), "2024-02-29T00:00:00Z")

    def test_combine_multipliers(self):
        rows = [row("138741", "2005-01-04", 100, 50, 1000), row("13874A", "2005-01-04", 500, 0, 5000)]
        c = E.combine(rows, [("138741", 1.0), ("13874A", 0.2)], "legacy_fut")
        self.assertEqual(c[0]["cat"]["noncomm"][:2], [200.0, 50.0])
        self.assertEqual(c[0]["oi"], 2000.0)
        self.assertEqual(c[0]["avail"], "2005-01-07T20:30:00Z")

    def test_signal_row_pit(self):
        rows = E.combine([row("1", d, 1, 0, 10) for d in ("2005-01-18", "2005-01-25")], [("1", 1.0)], "legacy_fut")
        M = E.Monthly(rows, ("noncomm",))
        self.assertEqual(rows[M.signal_row("2005-01")]["as_of"], "2005-01-25")   # released Fri 28 Jan < 31 Jan
        rows2 = E.combine([row("1", d, 1, 0, 10) for d in ("2005-09-20", "2005-09-27")], [("1", 1.0)], "legacy_fut")
        M2 = E.Monthly(rows2, ("noncomm",))
        self.assertEqual(rows2[M2.signal_row("2005-09")]["as_of"], "2005-09-20")  # 27 Sep released Fri 30 Sep = last day -> excluded

    def test_tff_first_publication(self):
        c = E.combine([{"code": "1", "as_of": "2009-01-06", "oi": "10", "cat": {"lev_money": [1, 0, 0]}}], [("1", 1.0)], "tff_fut")
        self.assertGreaterEqual(c[0]["avail"], "2010-12-03")


if __name__ == "__main__":
    unittest.main()
