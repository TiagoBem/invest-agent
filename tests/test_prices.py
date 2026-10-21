import json
import math
import unittest
from datetime import date, timedelta

from agent.prices import eodhd, event_pipeline as EP, total_return as TR, universe as U
from agent.prices.interface import Bar, Dividend, NotEntitled, Split


def bars(closes, start="2024-01-01"):
    d = date.fromisoformat(start)
    out = []
    for c in closes:
        while d.weekday() >= 5:
            d += timedelta(1)
        out.append(Bar(d.isoformat(), c, c, c, c, 1000))
        d += timedelta(1)
    return out


class FakeFetch:
    def __init__(self, payloads):
        self.payloads, self.urls = payloads, []

    def __call__(self, url, timeout=30):
        self.urls.append(url)
        for k, v in self.payloads.items():
            if k in url:
                return v
        return 404, b"Ticker Not Found."


class T(unittest.TestCase):
    def test_total_return_split_and_dividend(self):
        b = bars([100, 102, 25.5, 25.0])
        r, flags = TR.total_returns(b, [Split(b[2].date, 4.0)], [Dividend(b[3].date, 0.5)])
        self.assertAlmostEqual(r[0][1], 0.02)
        self.assertAlmostEqual(r[1][1], 0.0)               # 4-for-1 split, no economic return
        self.assertAlmostEqual(r[2][1], (25.0 + 0.5) / 25.5 - 1)
        self.assertEqual(flags, [])
        _, f2 = TR.total_returns(b)                       # missing split must be flagged
        self.assertTrue(any(x["issue"] == "jump without corporate action" for x in f2))

    def test_delisting(self):
        r, note = TR.apply_delisting([("2024-01-02", 0.0)], "2024-01-02", "2024-06-30")
        self.assertEqual(note["issue"], "delisted without delisting return")
        r, note = TR.apply_delisting([("2024-01-02", 0.0)], "2024-01-02", "2024-06-30", delist_fill=-0.3)
        self.assertEqual(r[-1][1], -0.3)

    def test_symbol_map_validity(self):
        m = U.SymbolMap([U.SymbolSpan(1, "FB.US", "2012-05-18", "2022-06-08", "t"), U.SymbolSpan(1, "META.US", "2022-06-09", "9999-12-31", "t")])
        self.assertEqual(m.symbol_at(1, "2020-01-01"), "FB.US")
        self.assertEqual(m.symbol_at(1, "2023-01-01"), "META.US")
        self.assertIsNone(m.symbol_at(1, "2010-01-01"))
        with self.assertRaises(ValueError):
            U.SymbolMap([U.SymbolSpan(2, "A.US", "2000-01-01", "2010-01-01", "t"), U.SymbolSpan(2, "B.US", "2005-01-01", "9999-12-31", "t")])

    def test_eodhd_contract_with_fake_http(self):
        eod = [{"date": "2024-01-02", "open": 1, "high": 1, "low": 1, "close": 1, "adjusted_close": 0.9, "volume": 5},
               {"date": "2024-01-03", "open": 1, "high": 1, "low": 1, "close": 1.1, "adjusted_close": 0.99, "volume": 5}]
        f = FakeFetch({"/eod/AAPL.US": (200, json.dumps(eod).encode()), "/splits/AAPL.US": (200, b'[{"date":"2020-08-31","split":"4.000000/1.000000"}]'),
                       "/div/AAPL.US": (200, b'[{"date":"2024-02-09","value":0.24,"currency":"USD"}]'),
                       "/eod/XXX.US": (403, b"Forbidden")})
        p = eodhd.EODHD(token="secret-token-123", fetch=f, min_interval_s=0)
        bs = p.daily_bars("AAPL.US", "2024-01-01", "2024-01-31")
        self.assertEqual(len(bs), 2)
        self.assertEqual(p.splits("AAPL.US")[0].ratio, 4.0)
        self.assertEqual(p.dividends("AAPL.US")[0].amount, 0.24)
        self.assertIn("fmt=json", f.urls[0]); self.assertIn("period=d", f.urls[0])
        with self.assertRaises(NotEntitled) as cm:
            p.daily_bars("XXX.US", "2024-01-01", "2024-01-31")
        self.assertNotIn("secret-token-123", str(cm.exception))
        with self.assertRaises(ValueError):
            p.daily_bars("AAPL.US", "2024/01/01", "2024-01-31")
        with self.assertRaises(ValueError):
            p.daily_bars("aapl", "2024-01-01", "2024-01-31")

    def test_demo_restrictions_and_no_token(self):
        import os
        from unittest import mock
        d = eodhd.EODHD(demo=True, fetch=FakeFetch({}), min_interval_s=0)
        with self.assertRaises(NotEntitled):
            d.daily_bars("NVDA.US", "2024-01-01", "2024-01-31")
        with self.assertRaises(NotEntitled):
            d.listings("US", delisted=True)
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(NotEntitled):
                eodhd.EODHD()

    def test_pipeline_end_to_end_with_synthetic_provider(self):
        class Prov:
            name, licence, calls = "synthetic", {"redistribution": False}, 0

            def daily_bars(self, sym, s, e):
                k = 1.002 if sym == "WIN.US" else 1.0
                return bars([100 * k ** i for i in range(80)], "2024-01-01")

            def splits(self, sym, s="1900-01-01"):
                return []

            def dividends(self, sym, s="1900-01-01"):
                return []
        m = U.SymbolMap([U.SymbolSpan(1, "WIN.US", "2000-01-01", "9999-12-31", "t")])
        evs = EP.events_insider_clusters([{"cik": "1", "filed": "2024-01-10", "available_utc": "2024-01-11T00:00:00Z", "officer_buy": True,
                                           "director_buy": False, "n_buy_filings": 2, "amend": False},
                                          {"cik": "2", "filed": "2024-01-10", "available_utc": "2024-01-11T00:00:00Z", "officer_buy": True,
                                           "director_buy": False, "n_buy_filings": 3, "amend": False}])
        out = EP.run(evs, Prov(), m, "MKT.US", "2024-01-01", "2024-06-30", h=21, cost=0.0)
        self.assertEqual(out["coverage"]["mapped"], 1)
        self.assertEqual(out["summary"]["n"], 1)
        self.assertAlmostEqual(out["summary"]["mean"], 21 * 0.002, places=6)
        self.assertFalse(out["licence"]["redistribution"])


if __name__ == "__main__":
    unittest.main()
