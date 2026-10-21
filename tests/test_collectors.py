"""Web collection subsystem (agent.collectors) - synthetic tests, no network."""
import datetime as dt
import gzip
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent.collectors import policy as P
from agent.collectors import robots as R
from agent.collectors.base import Collector, RobotsRefused
from agent.collectors.calendars import BLSReleaseCalendar
from agent.collectors.fingerprint import json_fp
from agent.collectors.http import FetchError, HttpClient, RateLimiter, retry_after_seconds
from agent.collectors.ics import parse_events, to_time
from agent.collectors.provenance import Record
from agent.collectors.rss import FedPressRSS, IRRSS, RSSCollector, parse_feed
from agent.collectors.sec_8k import (SEC8KEarnings, accepted_to_utc, earnings_calendar, fiscal_period,
                                     guidance_sentences, parse_index)
from agent.collectors.store import VintageStore

NOW = "2026-10-21T00:00:00+00:00"


class FakeTransport:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url, headers):
        self.calls.append((url, dict(headers)))
        r = self.routes.get(url)
        if r is None:
            return 404, {}, b"not found"
        if isinstance(r, list):
            return r.pop(0) if len(r) > 1 else r[0]
        return r


def client(routes, **kw):
    t = FakeTransport(routes)
    sleeps = []
    c = HttpClient(transport=t, limiter=RateLimiter(clock=lambda: 0.0, sleep=lambda s: None),
                   sleep=sleeps.append, **kw)
    c.sleeps = sleeps
    return c, t


RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>FRB: Press</title>
<item><title>Fed holds rates</title><link>https://www.federalreserve.gov/a.htm</link><guid>g1</guid>
<pubDate>Wed, 29 Jul 2026 18:00:00 GMT</pubDate><category>Monetary Policy</category></item>
<item><title>Bank approval</title><link>https://www.federalreserve.gov/b.htm</link><guid>g2</guid>
<pubDate>Tue, 28 Jul 2026 14:30:00 -0400</pubDate></item></channel></rss>"""
ROBOTS_OK = (200, {"content-type": "text/plain"}, b"User-agent: *\nDisallow: /private/\n")


class Policy(unittest.TestCase):
    def test_gate(self):
        p = P.POLICIES["fed_press_rss"]
        P.gate(p, "https://www.federalreserve.gov/feeds/press_all.xml", "rss")
        for url, m in (("https://evil.example/x", "rss"), ("http://www.federalreserve.gov/x", "rss"),
                       ("https://www.federalreserve.gov/x", "html")):
            with self.assertRaises(P.PolicyRefused):
                P.gate(p, url, m)
        for sid in ("ir_rss_generic", "third_party_earnings_calendars"):
            with self.assertRaises(P.PolicyRefused):
                P.gate(P.POLICIES[sid], "https://x.example/feed", "rss")

    def test_unclear_policy_refuses_before_network(self):
        c, t = client({})
        with tempfile.TemporaryDirectory() as d:
            col = IRRSS(client=c, store=VintageStore(Path(d)))
            with self.assertRaises(P.PolicyRefused):
                col.run(feeds=["https://investors.example.com/rss"])
        self.assertEqual(t.calls, [])

    def test_all_policies_cite_terms(self):
        for p in P.POLICIES.values():
            self.assertTrue(p.licence and p.terms_urls and p.terms_checked_on, p.source_id)
            if p.status == "permitted":
                self.assertTrue(p.allowed_hosts and p.allowed_methods and p.evidence, p.source_id)


class Robots(unittest.TestCase):
    def test_rfc9309_matching(self):
        r = R.parse("User-agent: other\nDisallow: /\n\nUser-agent: *\nDisallow: /*_content.en.html$\n"
                    "Disallow: /search\nAllow: /search/public\nDisallow: /a\nAllow: /a\n")
        self.assertFalse(r.allowed("/press/x_content.en.html"))
        self.assertTrue(r.allowed("/press/x_content.en.html?q=1"))       # $ anchors
        self.assertFalse(r.allowed("/search?q=x"))
        self.assertTrue(r.allowed("/search/public/1"))                   # longest match wins
        self.assertTrue(r.allowed("/a"))                                 # allow wins ties
        self.assertTrue(r.allowed("/other"))
        own = R.parse("User-agent: invest-agent\nDisallow: /\nUser-agent: *\nAllow: /\n")
        self.assertFalse(own.allowed("/x"))                              # specific group beats *

    def test_availability_rules(self):
        cases = {404: True, 410: True, 403: False, 401: False, 500: False, 503: False}
        for status, expect in cases.items():
            class Resp: pass
            resp = Resp(); resp.status, resp.headers, resp.body = status, {}, b""
            g = R.RobotsGate(lambda u, resp=resp: resp)
            self.assertEqual(g.check("https://h.example/x")[0], expect, status)
        class Html: status, headers, body = 200, {"content-type": "text/html"}, b"<html>sorry</html>"
        self.assertFalse(R.RobotsGate(lambda u: Html).check("https://h.example/x")[0])
        def boom(u): raise FetchError("down")
        self.assertFalse(R.RobotsGate(boom).check("https://h.example/x")[0])

    def test_robots_disallow_blocks_collection(self):
        c, t = client({"https://www.federalreserve.gov/robots.txt": (200, {}, b"User-agent: *\nDisallow: /feeds/\n")})
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RobotsRefused):
                FedPressRSS(client=c, store=VintageStore(Path(d))).run()
        self.assertEqual([u for u, _ in t.calls], ["https://www.federalreserve.gov/robots.txt"])


class Http(unittest.TestCase):
    def test_retry_backoff_and_retry_after(self):
        c, t = client({"https://a.example/x": [(503, {}, b""), (429, {"retry-after": "7"}, b""), (200, {}, b"ok")]})
        r = c.get("https://a.example/x", {})
        self.assertEqual((r.status, r.body, r.attempts), (200, b"ok", 3))
        self.assertEqual(len(c.sleeps), 2)
        self.assertTrue(1.0 <= c.sleeps[0] <= 2.0)                       # jittered 2s * U(0.5,1)
        self.assertEqual(c.sleeps[1], 7.0)                               # Retry-After honoured

    def test_retry_after_cap_and_exhaustion(self):
        c, _ = client({"https://a.example/x": (429, {"retry-after": "3600"}, b"")})
        with self.assertRaises(FetchError):
            c.get("https://a.example/x", {})
        c, t = client({"https://a.example/y": (500, {}, b"")}, attempts=3)
        with self.assertRaises(FetchError):
            c.get("https://a.example/y", {})
        self.assertEqual(len(t.calls), 3)
        self.assertEqual(retry_after_seconds("Wed, 21 Oct 2026 00:00:10 GMT",
                                             now=dt.datetime(2026, 10, 21, tzinfo=dt.timezone.utc).timestamp()), 10.0)

    def test_rate_limiter(self):
        clock = [100.0]; slept = []
        rl = RateLimiter(clock=lambda: clock[0], sleep=lambda s: (slept.append(s), clock.__setitem__(0, clock[0] + s)))
        rl.wait("h", 2.0); clock[0] += 0.5; rl.wait("h", 2.0); rl.wait("other", 2.0)
        self.assertEqual(slept, [1.5])

    def test_gzip_redirect_and_conditional_cache(self):
        from agent.collectors.http import DiskCache
        routes = {"https://a.example/old": (301, {"location": "/new"}, b""),
                  "https://a.example/new": [(200, {"content-encoding": "gzip", "etag": '"e1"'}, gzip.compress(b"hello")),
                                            (304, {}, b"")]}
        c, t = client(routes)
        with tempfile.TemporaryDirectory() as d:
            cache = DiskCache(Path(d))
            r1 = c.get("https://a.example/new", {}, cache=cache)
            r2 = c.get("https://a.example/new", {}, cache=cache)
            self.assertEqual((r1.body, r2.body, r2.from_cache), (b"hello", b"hello", True))
            self.assertEqual(t.calls[-1][1].get("If-None-Match"), '"e1"')
        seen = []
        r = c.get("https://a.example/old", {}, host_check=seen.append)
        self.assertEqual((r.url, seen), ("https://a.example/new", ["https://a.example/new"]))

    def test_redirect_to_disallowed_host_refused(self):
        routes = {"https://www.federalreserve.gov/robots.txt": (404, {}, b""),
                  "https://www.federalreserve.gov/feeds/press_all.xml": (302, {"location": "https://cdn.example/x"}, b"")}
        c, _ = client(routes)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(P.PolicyRefused):
                FedPressRSS(client=c, store=VintageStore(Path(d))).run()

    def test_session_reuse(self):
        from agent.collectors import http as H
        made = []

        class Conn:
            def __init__(self, *a, **k): made.append(a)
            def request(self, *a, **k): pass
            def getresponse(self):
                class Rsp:
                    status = 200
                    def read(self, n): return b"x"
                    def getheaders(self): return [("Content-Type", "text/plain")]
                return Rsp()
            def close(self): pass
        with mock.patch.object(H.http.client, "HTTPSConnection", Conn):
            tr = H.PooledTransport()
            for _ in range(3):
                tr("https://a.example/p", {})
            tr("https://b.example/p", {})
        self.assertEqual(tr.connections_opened, 2)


class StoreAndProvenance(unittest.TestCase):
    def rec(self, key, payload):
        return Record("s", key, payload, "https://x.example/", NOW, None, None, "test", "lic", "h", 200, "fp", "T/1",
                      "2026-10-21").to_dict()

    def test_duplicates_revisions_append_only(self):
        with tempfile.TemporaryDirectory() as d:
            st = VintageStore(Path(d))
            s1 = st.append("s", [self.rec("a", {"v": 1}), self.rec("b", {"v": 2}), self.rec("a", {"v": 1})], {})
            self.assertEqual((s1["new"], s1["duplicates_skipped"]), (2, 1))
            first = (Path(d) / "s/records.jsonl").read_text()
            s2 = st.append("s", [self.rec("a", {"v": 1.5}), self.rec("b", {"v": 2})], {})
            self.assertEqual((s2["new"], s2["revised"], s2["duplicates_skipped"]), (0, 1, 1))
            text = (Path(d) / "s/records.jsonl").read_text()
            self.assertTrue(text.startswith(first))                      # append-only
            a = [r for r in st.records("s") if r["record_key"] == "a"]
            self.assertEqual([r["vintage"] for r in a], [1, 2])
            self.assertEqual(a[1]["supersedes"], a[0]["content_hash"])
            self.assertTrue(any(e["type"] == "revision" for e in st.events("s")))
            self.assertEqual(st.rebuild_state("s")["latest"], st.state("s")["latest"])

    def test_snapshot_disappearance_and_format_change(self):
        with tempfile.TemporaryDirectory() as d:
            st = VintageStore(Path(d))
            st.append("c", [self.rec("x", {}), self.rec("y", {})], {}, snapshot_scope="cal", now=NOW)
            s = st.append("c", [self.rec("x", {})], {}, snapshot_scope="cal", now=NOW)
            self.assertEqual(s["disappeared"], 1)
            self.assertIsNone(st.check_fingerprint("c", "ep", *json_fp({"a": 1, "b": [1]}), NOW))
            self.assertIsNone(st.check_fingerprint("c", "ep", *json_fp({"a": 2, "b": [3, 4]}), NOW))   # values only
            ev = st.check_fingerprint("c", "ep", *json_fp({"a": "1", "c": 1}), NOW)
            self.assertEqual(ev["type"], "format_change")
            self.assertIn("$.c:int", ev["added"]); self.assertIn("$.a:int", ev["removed"])

    def test_provenance_required(self):
        with self.assertRaises(ValueError):
            Record("s", "k", {}, "", NOW, None, None, "m", "lic", "", 200, "", "T/1", "d").to_dict()
        r = Record("s", "k", {"z": 1, "a": 2}, "https://x/", NOW, None, None, "m", "lic", "", 200, "", "T/1", "d")
        self.assertEqual(r.content_hash, Record("s", "k", {"a": 2, "z": 1}, "u", NOW, None, None, "m", "l", "", 0, "",
                                                "T", "d").content_hash)


class Feeds(unittest.TestCase):
    def run_fed(self, body, d):
        routes = {"https://www.federalreserve.gov/robots.txt": (404, {}, b""),
                  "https://www.federalreserve.gov/feeds/press_all.xml": (200, {}, body)}
        c, t = client(routes)
        return FedPressRSS(client=c, store=VintageStore(Path(d)), now=lambda: NOW).run(), t

    def test_rss_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            s, t = self.run_fed(RSS, d)
            self.assertEqual((s["new"], s["rejected"]), (2, 0))
            recs = VintageStore(Path(d)).records("fed_press_rss")
            self.assertEqual(recs[1]["published_at"], "2026-07-28T18:30:00+00:00")    # -0400 -> UTC
            self.assertEqual(set(recs[0]["payload"]) - set(RSSCollector.METADATA_FIELDS), set())
            for k in ("source_url", "collected_at_utc", "extraction_method", "licence", "content_hash", "raw_sha256"):
                self.assertTrue(recs[0][k], k)
            self.assertNotIn("invest-agent/0.2 personal research", t.calls[0][1]["User-Agent"])  # no contact for Fed
            bad = RSS.replace(b"Wed, 29 Jul 2026 18:00:00 GMT", b"sometime soon")
            s2, _ = self.run_fed(bad, d)
            self.assertEqual(s2["rejected"], 1)

    def test_atom_and_garbage(self):
        atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><title>IR</title><entry><title>Q3 results</title>
        <link rel="alternate" href="https://ir.example/q3"/><id>tag:1</id><updated>2026-10-20T20:05:00Z</updated></entry></feed>"""
        title, items = parse_feed(atom)
        self.assertEqual((title, items[0]["link"], items[0]["guid"]), ("IR", "https://ir.example/q3", "tag:1"))
        from agent.collectors.base import ValidationFailed
        with self.assertRaises(ValidationFailed):
            parse_feed(b"<html><body>maintenance</body></html>")

    def test_metadata_only_enforced(self):
        class Leaky(FedPressRSS):
            def collect(self, **kw):
                rec = super().collect(**kw)
                rec[0].payload["body"] = "full article text"
                return rec
        routes = {"https://www.federalreserve.gov/robots.txt": (404, {}, b""),
                  "https://www.federalreserve.gov/feeds/press_all.xml": (200, {}, RSS)}
        c, _ = client(routes)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(P.PolicyRefused):
                Leaky(client=c, store=VintageStore(Path(d))).run()

    def test_no_disk_cache_without_storage_permission(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(FedPressRSS(store=VintageStore(Path(d)), cache_dir=d).cache)     # metadata_only
            self.assertIsNotNone(BLSReleaseCalendar(store=VintageStore(Path(d)), cache_dir=d).cache)


ICS = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:u1\r\nDTSTART;TZID=US-Eastern:20250103T083000\r\n"
       "SUMMARY:The Employment\r\n  Situation\r\nCATEGORIES:IMPORTANT\\, BLS\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nUID:u2\r\n"
       "DTSTART;TZID=US-Eastern:20250710T083000\r\nSUMMARY:CPI\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nUID:u3\r\n"
       "DTSTART;TZID=Mars/Olympus:20250710T083000\r\nSUMMARY:Bad tz\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


class Calendars(unittest.TestCase):
    def test_eurostat_real_sample_fixture(self):
        from agent.collectors.calendars import EurostatReleaseCalendar
        body = (Path(__file__).parent / "fixtures/eurostat_calendar_sample.ics").read_bytes()
        url = EurostatReleaseCalendar.URL
        c, _ = client({"https://ec.europa.eu/robots.txt": ROBOTS_OK, url: (200, {}, body)})
        with tempfile.TemporaryDirectory() as d:
            s = EurostatReleaseCalendar(client=c, store=VintageStore(Path(d)), now=lambda: NOW).run()
            self.assertEqual((s["new"], s["rejected"]), (3, 0))
            p = VintageStore(Path(d)).records("eurostat_release_calendar")[2]["payload"]
            self.assertEqual((p["summary"], p["start"], p["start_kind"], p["theme"]),
                             ("Industrial producer prices, domestic market", "2025-01-08", "date", "industry"))
        c2, t2 = client({"https://ec.europa.eu/robots.txt": (307, {"location": "https://sorry.ec.europa.eu/"}, b""),
                         "https://sorry.ec.europa.eu/": (200, {"content-type": "text/html"}, b"<html>sorry</html>")})
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RobotsRefused):                      # the 2026-10-21 live situation
                EurostatReleaseCalendar(client=c2, store=VintageStore(Path(d))).run()
            self.assertNotIn(url, [u for u, _ in t2.calls])

    def test_ics_parsing(self):
        ev = parse_events(ICS)
        self.assertEqual(ev[0]["SUMMARY"]["value"], "The Employment Situation")       # unfolded
        self.assertEqual(to_time(ev[0]["DTSTART"]), ("2025-01-03T13:30:00+00:00", "datetime_tz"))   # EST
        self.assertEqual(to_time(ev[1]["DTSTART"])[0], "2025-07-10T12:30:00+00:00")                  # EDT
        self.assertEqual(to_time({"value": "20260107", "params": {"VALUE": "DATE"}}), ("2026-01-07", "date"))
        self.assertEqual(to_time(ev[2]["DTSTART"])[1], "unknown_tz:Mars/Olympus")

    def test_bls_snapshot_revision_and_disappearance(self):
        url = "https://www.bls.gov/schedule/news_release/bls.ics"
        routes = {"https://www.bls.gov/robots.txt": ROBOTS_OK, url: (200, {}, ICS.encode())}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"}):
            st = VintageStore(Path(d))
            c, t = client(routes)
            s1 = BLSReleaseCalendar(client=c, store=st, now=lambda: NOW).run()
            self.assertEqual((s1["new"], s1["rejected"]), (2, 1))                       # bad tz rejected
            self.assertIn("unittest@mail.org", t.calls[-1][1]["User-Agent"])            # declared contact UA
            moved = ICS.replace("20250710T083000\r\nSUMMARY:CPI", "20250711T083000\r\nSUMMARY:CPI").replace(
                "BEGIN:VEVENT\r\nUID:u1\r\nDTSTART;TZID=US-Eastern:20250103T083000\r\nSUMMARY:The Employment\r\n  Situation\r\n"
                "CATEGORIES:IMPORTANT\\, BLS\r\nEND:VEVENT\r\n", "")
            c2, _ = client({"https://www.bls.gov/robots.txt": ROBOTS_OK, url: (200, {}, moved.encode())})
            s2 = BLSReleaseCalendar(client=c2, store=st, now=lambda: NOW).run()
            self.assertEqual((s2["revised"], s2["disappeared"]), (1, 1))
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": ""}), tempfile.TemporaryDirectory() as d:
            c3, t3 = client(routes)
            with self.assertRaises(P.PolicyRefused):
                BLSReleaseCalendar(client=c3, store=VintageStore(Path(d))).run()
            self.assertEqual(t3.calls, [])                                               # fail closed, no request


SUB = {"cik": "320193", "name": "Apple Inc.", "tickers": ["AAPL"], "filings": {"recent": {
    "accessionNumber": ["0000320193-26-000018", "0000320193-26-000017", "0000320193-25-000077"],
    "filingDate": ["2026-07-30", "2026-07-15", "2025-10-30"], "reportDate": ["2026-07-30", "2026-07-15", "2025-10-30"],
    "acceptanceDateTime": ["2026-07-31T00:30:28.000Z", "2026-07-15T20:00:00.000Z", "2025-10-31T00:30:35.000Z"],
    "form": ["8-K", "8-K", "8-K"], "items": ["2.02,9.01", "5.07", "2.02,9.01"],
    "primaryDocument": ["aapl-20260730.htm", "x.htm", "aapl-20251030.htm"]}}}


def index_html(accepted):
    return (f'<div class="infoHead">Accepted</div>\n<div class="info">{accepted}</div>'
            '<div class="infoHead">Period of Report</div><div class="info">2026-07-30</div>'
            '<table class="tableFile" summary="Document Format Files"><tr><th scope="col">Seq</th><th>Description</th>'
            '<th>Document</th><th scope="col">Type</th><th>Size</th></tr>'
            '<tr><td>1</td><td>8-K</td><td><a href="/Archives/edgar/data/320193/000032019326000018/aapl.htm">aapl.htm</a></td><td>8-K</td><td>1</td></tr>'
            '<tr><td>2</td><td>EX-99.1</td><td><a href="/Archives/edgar/data/320193/000032019326000018/ex991.htm">ex991.htm</a></td><td>EX-99.1</td><td>2</td></tr>'
            '</table>').encode()


EX = ("<html><body><p>EX-99.1</p><p>ex991.htm</p><p>Apple reports third quarter results</p>"
      "<p>CUPERTINO - Apple announced financial results for its fiscal 2026 third quarter ended June 27, 2026.</p>"
      "<p>The company expects revenue growth of 10 to 12 percent in the September quarter.</p>"
      "<p>This press release contains forward-looking statements; the company expects nothing of 5% here.</p>"
      + "<p>" + "Filler sentence about products. " * 30 + "</p></body></html>").encode()


class SEC(unittest.TestCase):
    def test_helpers(self):
        acc, per, docs = parse_index(index_html("2026-07-30 16:30:28").decode())
        self.assertEqual((acc, per, docs[1]["type"]), ("2026-07-30 16:30:28", "2026-07-30", "EX-99.1"))
        self.assertEqual(accepted_to_utc("2026-07-30 16:30:28"), "2026-07-30T20:30:28+00:00")    # EDT
        self.assertEqual(accepted_to_utc("2026-01-29 16:30:33"), "2026-01-29T21:30:33+00:00")    # EST
        self.assertEqual(fiscal_period("results for its fiscal 2026 third quarter"), "FY2026")
        self.assertEqual(fiscal_period("Fourth Quarter Fiscal Year 2026 results"), "Q4 FY2026")
        self.assertEqual(fiscal_period("Q3 FY26 update"), "Q3 FY2026")
        g = guidance_sentences("Revenue rose. We expect revenue of $10 billion next quarter. Forward-looking statements "
                               "say we expect 5%.")
        self.assertEqual(g, ["We expect revenue of $10 billion next quarter."])

    def pipeline(self, d, accepted="2026-07-30 16:30:28"):
        b = "https://www.sec.gov/Archives/edgar/data/320193/"
        routes = {"https://data.sec.gov/robots.txt": (404, {}, b""),
                  "https://www.sec.gov/robots.txt": ROBOTS_OK,
                  "https://data.sec.gov/submissions/CIK0000320193.json": (200, {}, json.dumps(SUB).encode()),
                  b + "000032019326000018/0000320193-26-000018-index.htm": (200, {}, index_html(accepted)),
                  b + "000032019325000077/0000320193-25-000077-index.htm": (200, {}, index_html("2025-10-30 16:30:35")),
                  b + "000032019326000018/ex991.htm": (200, {}, EX)}
        c, t = client(routes)
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"}):
            s = SEC8KEarnings(client=c, store=VintageStore(Path(d)), now=lambda: NOW).run(ciks=[320193], since="2025-01-01")
        return s, t

    def test_pipeline_timestamps_guidance_and_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            s, t = self.pipeline(d)
            self.assertEqual((s["new"], s["rejected"]), (2, 0))
            r = {x["record_key"]: x for x in VintageStore(Path(d)).records("sec_edgar")}["0000320193-26-000018"]
            p = r["payload"]
            self.assertEqual(r["published_at"], "2026-07-30T20:30:28+00:00")
            self.assertEqual(p["submissions_json_offset_h"], 4.0)                  # JSON value is not UTC
            self.assertEqual(p["headline"], "Apple reports third quarter results")
            self.assertEqual(p["guidance_sentences"],
                             ["The company expects revenue growth of 10 to 12 percent in the September quarter."])
            self.assertTrue(p["ex99_url"].endswith("/ex991.htm"))
            self.assertTrue(all("unittest@mail.org" in h["User-Agent"] for _, h in t.calls))
            self.assertFalse(any("5.07" in json.dumps(x["payload"]) for x in VintageStore(Path(d)).records("sec_edgar")))

    def test_index_format_change_detected_and_record_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            self.pipeline(d)
            b = "https://www.sec.gov/Archives/edgar/data/320193/"
            broken = index_html("2026-07-30 16:30:28").replace(b'Accepted</div>', b'Accepted on</span>')
            routes = {"https://data.sec.gov/robots.txt": (404, {}, b""), "https://www.sec.gov/robots.txt": ROBOTS_OK,
                      "https://data.sec.gov/submissions/CIK0000320193.json": (200, {}, json.dumps(SUB).encode()),
                      b + "000032019326000018/0000320193-26-000018-index.htm": (200, {}, broken),
                      b + "000032019325000077/0000320193-25-000077-index.htm": (200, {}, index_html("2025-10-30 16:30:35")),
                      b + "000032019326000018/ex991.htm": (200, {}, EX)}
            c, _ = client(routes)
            with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"}):
                s = SEC8KEarnings(client=c, store=VintageStore(Path(d)), now=lambda: NOW).run(ciks=[320193])
            self.assertGreaterEqual(s["format_changes"], 1)
            self.assertEqual(s["rejected"], 1)
            self.assertIn("acceptance time not found", json.dumps(s["rejected_detail"]))

    def test_sec_fails_closed_without_contact(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": ""}):
            c, t = client({})
            with self.assertRaises(P.PolicyRefused):
                SEC8KEarnings(client=c, store=VintageStore(Path(d))).run(ciks=[320193])
            self.assertEqual(t.calls, [])

    def test_earnings_calendar(self):
        recs = [{"record_key": f"a{i}", "payload": {"form": "8-K", "cik": 1, "company": "X", "tickers": ["X"],
                                                    "accepted_utc": f"{d}T20:30:00+00:00"}}
                for i, d in enumerate(["2025-10-30", "2026-01-29", "2026-04-30", "2026-07-30"])]
        cal = earnings_calendar(recs, today=dt.date(2026, 10, 21))[1]
        self.assertEqual(len(cal["realised_utc"]), 4)
        self.assertTrue(cal["next"]["is_estimate"])
        self.assertEqual(cal["next"]["status"], "in_window")                     # 2026-10-19 .. 2026-11-08
        self.assertEqual(earnings_calendar(recs, today=dt.date(2026, 9, 1))[1]["next"]["status"], "upcoming")
        self.assertEqual(earnings_calendar(recs, today=dt.date(2027, 3, 1))[1]["next"]["status"], "overdue")


class OptIn(unittest.TestCase):
    def test_daily_path_does_not_import_collectors(self):
        root = Path(__file__).resolve().parents[1]
        for f in list((root / "agent/daily").rglob("*.py")) + [root / "scripts/daily_routine.sh"]:
            if f.exists():
                self.assertNotIn("collectors", f.read_text(), str(f))

    def test_default_store_outside_repo(self):
        from agent.collectors.store import default_base
        with mock.patch.dict(os.environ, {"INVEST_AGENT_COLLECT_DIR": ""}):
            self.assertFalse(str(default_base()).startswith(str(Path(__file__).resolve().parents[1])))


if __name__ == "__main__":
    unittest.main()
