import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from agent.adapters import alpha_vantage as AV
from agent.common.fetch import FetchResult
from agent.core import contracts as C

FAKE_KEY = "TESTKEY123"  # gitleaks:allow (fake, test-only)


def body(days=("2026-10-16", "2026-10-19"), note=None):
    if note:
        return json.dumps({"Information": note}).encode()
    ts = {d: {"1. open": "10", "2. high": "11", "3. low": "9", "4. close": str(10 + i), "5. volume": "100"}
          for i, d in enumerate(days)}
    return json.dumps({"Meta Data": {"2. Symbol": "IBM", "3. Last Refreshed": days[-1], "5. Time Zone": "US/Eastern"},
                       "Time Series (Daily)": ts}).encode()


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0
        self.slept = []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


class AlphaVantage(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.clock = Clock()
        self.q = AV.Quota(self.d / "q.json", daily_limit=2, min_interval_s=15, clock=self.clock, sleep=self.clock.sleep)

    def test_fails_closed_without_key(self):
        calls = []
        with mock.patch.dict(os.environ, {AV.ENV_KEY: ""}):
            r = AV.fetch_daily("IBM", lambda u: calls.append(u), self.q)
            self.assertTrue(AV.key_status().startswith("blocked_config"))   # inside the patch: a real key may be in env
        self.assertEqual(r["status"], "blocked_config")
        self.assertEqual(calls, [])

    def test_key_never_in_returned_record_and_quota_enforced(self):
        seen = []
        def fetcher(u):
            seen.append(u)
            return FetchResult(u, "ok", 200, body(), None, 1, 5)
        with mock.patch.dict(os.environ, {AV.ENV_KEY: FAKE_KEY}):
            r1 = AV.fetch_daily("IBM", fetcher, self.q, today=date(2026, 10, 20))
            r2 = AV.fetch_daily("IBM", fetcher, self.q, today=date(2026, 10, 20))
            r3 = AV.fetch_daily("IBM", fetcher, self.q, today=date(2026, 10, 20))
        self.assertIn(FAKE_KEY, seen[0])                       # the provider gets the key …
        for r in (r1, r2, r3):
            self.assertNotIn(FAKE_KEY, json.dumps(r))          # … no record does
        self.assertNotIn(FAKE_KEY, (self.d / "q.json").read_text())
        self.assertEqual(self.clock.slept, [15])               # rate limiter spaced the second request
        self.assertEqual(r3["status"], "quota_refused")
        self.assertEqual(len(seen), 2)
        self.assertFalse(r1["validation"]["validated"])         # an API answer is never validation
        self.assertFalse(r1["staleness"]["stale"])

    def test_throttle_and_error_detected(self):
        self.assertEqual(AV.parse_daily(body(note="rate limit"))["status"], "throttled")
        self.assertEqual(AV.parse_daily(json.dumps({"Error Message": "Invalid API call"}).encode())["status"], "provider_error")
        self.assertEqual(AV.parse_daily(b"<html>")["status"], "parse_error")

    def test_error_text_redacted(self):
        with mock.patch.dict(os.environ, {AV.ENV_KEY: FAKE_KEY}):
            r = AV.fetch_daily("IBM", lambda u: FetchResult(u, "network_error", None, None, f"failed {u}", 1, 1), self.q)
        self.assertNotIn(FAKE_KEY, json.dumps(r))

    def test_staleness(self):
        rows = [{"date": "2026-10-12", "close": 1}]
        s = AV.staleness(rows, date(2026, 10, 20))
        self.assertTrue(s["stale"])
        self.assertEqual(s["business_days_lag"], 5)

    def test_cross_validation_requires_cleared_second_source(self):
        rows = [{"date": f"2026-10-{d:02d}", "close": 100.0} for d in range(5, 10)]
        other = {r["date"]: 100.2 for r in rows}
        self.assertFalse(AV.cross_validate(rows, None, None)["validated"])
        self.assertFalse(AV.cross_validate(rows, other, "yahoo_chart")["validated"])   # not licence-cleared
        self.assertTrue(AV.cross_validate(rows, other, "synthetic")["validated"])
        self.assertFalse(AV.cross_validate(rows, {k: 103 for k in other}, "synthetic")["validated"])

    def test_storage_refused_by_contract(self):
        c = C.get("alpha_vantage")
        self.assertIsNone(c.allowed_storage)
        self.assertIsNone(c.allowed_ai_use)
        with self.assertRaises(C.LicenceError):
            C.require("alpha_vantage", "storage")
