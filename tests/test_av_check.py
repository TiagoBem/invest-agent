"""av_check + key_leak_check with a FAKE key (never a real one); no network."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent.common.fetch import FetchResult

ROOT = Path(__file__).resolve().parents[1]
FAKE = "UNITTESTFAKEKEY123"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


AVC = load("av_check")
LEAK = load("key_leak_check")
OK = {"Meta Data": {"2. Symbol": "IBM"}, "Time Series (Daily)": {
    "2026-10-19": {"1. open": "1", "2. high": "2", "3. low": "0.5", "4. close": "123.4567", "5. volume": "10"}}}


def fetcher(body, status="ok", code=200):
    def f(url, **kw):
        return FetchResult(url, status, code, json.dumps(body).encode() if body is not None else None,
                           None if status == "ok" else f"boom {url}", 1, 5)
    return f


class AvCheck(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.dir = Path(self.d.name)
        self.env = mock.patch.dict(os.environ, {"ALPHAVANTAGE_API_KEY": FAKE, "INVEST_AGENT_ENV_FILE": str(self.dir / "none")})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.d.cleanup()

    def run_(self, f, q=None):
        self.n = getattr(self, "n", 0) + 1                  # fresh quota file per call: no 15 s spacing wait in tests
        return AVC.run("IBM", fetcher=f, quota_path=q or self.dir / f"q{self.n}.json", out_dir=self.dir)

    def test_ok_metadata_only(self):
        r = self.run_(fetcher(OK))
        self.assertEqual((r["status"], r["rows"], r["last_date"]), ("ok", 1, "2026-10-19"))
        txt = Path(r["written"]).read_text()
        self.assertNotIn(FAKE, txt)
        self.assertNotIn("123.4567", txt)                               # no prices persisted (distinctive value: epoch floats can contain "1.5")
        self.assertFalse(r["persisted_body"])

    def test_classification(self):
        cases = {"invalid_key": {"Error Message": "the parameter apikey is invalid or missing."},
                 "throttled": {"Information": "We have detected your API key as ... standard API rate limit is 25 requests per day."},
                 "premium_only": {"Information": "Thank you for using Alpha Vantage! This is a premium endpoint."},
                 "provider_error": {"Error Message": "Invalid API call."}}
        for want, body in cases.items():
            self.assertEqual(self.run_(fetcher(body))["status"], want, want)

    def test_errors_scrubbed(self):
        r = self.run_(fetcher(None, "http_error", 500))
        self.assertEqual(r["status"], "http_error")
        self.assertNotIn(FAKE, json.dumps(r, default=str))

        def boom(url, **kw):
            raise RuntimeError(f"failed {url} key={FAKE}")
        r = self.run_(boom)
        self.assertEqual(r["status"], "network_error")
        self.assertNotIn(FAKE, json.dumps(r, default=str))

    def test_quota_refusal_and_unset(self):
        q = self.dir / "q.json"
        from datetime import datetime, timezone
        q.write_text(json.dumps({"date": datetime.now(timezone.utc).date().isoformat(), "requests": 25}))
        self.assertEqual(self.run_(fetcher(OK), q)["status"], "quota_refused")
        with mock.patch.dict(os.environ, {"ALPHAVANTAGE_API_KEY": ""}):
            self.assertEqual(self.run_(fetcher(OK))["status"], "blocked_config")


class LeakCheck(unittest.TestCase):
    def test_paths_only(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text(f"x {FAKE} y")
            (Path(d) / "b.txt").write_text("clean")
            hits = LEAK.grep_paths(FAKE, [d])
            self.assertEqual([Path(h).name for h in hits], ["a.txt"])
            import secrets as _s                       # FAKE itself is committed in this file -> use a fresh value
            self.assertEqual(LEAK.git_history_count("NEVERCOMMITTED" + _s.token_hex(8), ROOT), 0)
