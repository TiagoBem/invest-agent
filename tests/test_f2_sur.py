import unittest

from agent.studies.fundamental_quarterly import QFirm, rows_for
from agent.studies import surprise as SU


def rec():
    q, a = [], []
    ends = [("2019-01-01", "2019-03-31"), ("2019-04-01", "2019-06-30"), ("2019-07-01", "2019-09-30"),
            ("2020-01-01", "2020-03-31"), ("2020-04-01", "2020-06-30"), ("2020-07-01", "2020-09-30"),
            ("2021-01-01", "2021-03-31"), ("2021-04-01", "2021-06-30")]
    filed = {"03-31": "05-10", "06-30": "08-10", "09-30": "11-10"}
    for i, (s, e) in enumerate(ends):
        q.append([s, e, 100e6 + i * 1e6, f"{e[:4]}-{filed[e[5:]]}", "10-Q"])
    a.append(["2019-01-01", "2019-12-31", 420e6, "2020-02-20", "10-K"])
    a.append(["2020-01-01", "2020-12-31", 440e6, "2021-02-20", "10-K"])
    return {"cik": 1, "facts": {"Revenues": {"q": q, "a": a}}}


class T(unittest.TestCase):
    def test_q4_derived_with_10k_date(self):
        f = QFirm(rec())
        v = f.v["Revenues"]["2019-12-31"]
        self.assertEqual(v, [("2020-02-20", 420e6 - (100e6 + 101e6 + 102e6))])
        self.assertIsNone(f.asof("Revenues", "2019-12-31", "2020-02-19"))

    def test_rows_pit(self):
        rows = rows_for(QFirm(rec()))
        self.assertTrue(rows)
        for r in rows:
            self.assertLess(r["origin"], r["outcome_filed"])
            self.assertGreater(r["end"], "2019-12-31")

    def test_sur1_positive_on_persistent_errors(self):
        m3 = {}
        for c in range(200):
            bias = (c % 7 - 3) / 10
            for y in range(2012, 2024):
                o = f"{y}-03-01"
                m3[(c, o)] = (y, bias + 0.01 * ((c * y) % 5), 0.0, f"{y + 1}-03-01", {"origin": o})
        self.assertGreater(SU.sur1(m3)["mean_ic"], 0.5)


if __name__ == "__main__":
    unittest.main()
