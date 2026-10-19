import unittest

from agent import sources as S
from tests import fixture_data as FD


class Sources(unittest.TestCase):
    def test_yahoo_parse(self):
        y = S.parse_yahoo_chart(FD.as_bytes(FD.build_yahoo_chart(30.0)))
        self.assertEqual(y["regular_market_price"], 30.0)
        self.assertEqual(y["regular_market_date"], "2025-06-02")
        self.assertEqual(y["splits"], [{"date": "2023-06-01", "ratio": 2.0, "label": "2:1"}])
        self.assertEqual(S.close_on_or_before(y["closes"], "2024-03-01"), ("2024-02-15", 14.0))
        self.assertIsNone(S.close_on_or_before(y["closes"], "2020-01-01"))

    def test_yahoo_garbage(self):
        with self.assertRaises(S.ParseError):
            S.parse_yahoo_chart(b"<html>challenge</html>")
        with self.assertRaises(S.ParseError):
            S.parse_yahoo_chart(b'{"chart":{"result":null,"error":{"code":"x"}}}')

    def test_split_factor(self):
        sp = [{"date": "2014-06-09", "ratio": 7.0}, {"date": "2020-08-31", "ratio": 4.0}]
        self.assertEqual(S.split_factor_after(sp, "2013-10-30"), 28.0)
        self.assertEqual(S.split_factor_after(sp, "2018-11-05"), 4.0)
        self.assertEqual(S.split_factor_after(sp, "2020-10-30"), 1.0)

    def test_fred(self):
        r = S.parse_fred_latest(FD.FRED_CSV)
        self.assertEqual((r["observation_date"], r["value_percent"]), ("2025-05-29", 4.0))
        with self.assertRaises(S.ParseError):
            S.parse_fred_latest(b"observation_date,DGS10\n2025-05-30,\n")

    def test_cik(self):
        self.assertEqual(S.cik10(320193), "0000320193")
        self.assertEqual(S.sec_companyfacts_url("0000320193"), "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json")


if __name__ == "__main__":
    unittest.main()
