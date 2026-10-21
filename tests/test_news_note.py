"""GDELT metadata -> news roles standalone run (fixtures; separate base; daily paths untouched)."""
import json
import tempfile
import unittest
from pathlib import Path

from agent.agents.providers import HostSessionProvider
from agent.common.fetch import FetchResult
from agent.studies import news_note as N

ART = {"articles": [{"url": f"https://ex{i}.example.invalid/a", "title": f"Central bank <b>holds</b> | rates {i}",
                     "seendate": "20261020T120000Z", "domain": f"ex{i % 3}.example.invalid", "language": "English",
                     "sourcecountry": "Germany" if i % 2 else "France"} for i in range(4)]}


class Gate:
    def wait(self):
        pass


class NewsNote(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.base = Path(self.d.name)
        self.calls = []

        def fake(url, headers=None, **kw):
            self.calls.append(url)
            if len(self.calls) == 2:                                  # one 429 -> one retry after backoff
                return FetchResult(url, "http_error", 429, b"Please limit requests", "HTTP 429", 1, 1)
            return FetchResult(url, "ok", 200, json.dumps(ART).encode(), None, 1, 1)
        self.slept = []
        self.entries = N.fetch(self.base, fetcher=fake, gate=Gate(), sleep=self.slept.append)

    def tearDown(self):
        self.d.cleanup()

    def test_retry_and_bundle(self):
        self.assertEqual(len(self.calls), len(N.QUERIES) + 1)
        self.assertEqual(len(self.slept), 1)
        self.assertTrue(all(e["status"] == "ok" for e in self.entries))
        b = N.build_bundle(self.entries, self.base)
        news = [e for e in b["evidence"] if e["kind"] == "news"]
        self.assertEqual(len(news), len(N.QUERIES))
        self.assertTrue(all("METADATA, NOT READ CONTENT" in e["content"]["label"] for e in news))
        self.assertTrue(all("metadata, not read content" in o["label"] for o in b["tool_outputs"]))
        self.assertIn("E:missing:article_text", [e["evidence_id"] for e in b["evidence"]])

    def test_failed_query_reported(self):
        es = list(self.entries)
        es[0] = dict(es[0], status="http_error", http_status=429, path=None)
        b = N.build_bundle(es, self.base)
        gap = [e for e in b["evidence"] if e["evidence_id"] == "E:missing:gdelt_queries"]
        self.assertEqual(len(gap), 1)

    def test_end_to_end_host_session(self):
        b = N.build_bundle(self.entries, self.base)
        q = self.base / "news" / "q"
        r = N.run(b, self.base / "news", HostSessionProvider(q))
        self.assertEqual(r["status"], "awaiting_host_response")
        rid = r["pending_request_ids"][0]
        bad = json.dumps({"role": "news_verifier", "spec_version": "1.0.0", "status": "ok", "claims": [
            {"claim_id": "NWV-1", "claim_type": "observed_fact", "statement": "There were 4 articles listed today.",
             "value_refs": [], "source_refs": ["E:news:gdelt:ecb_rates"], "derived_from": [], "confidence": "high"}]})
        self.assertTrue(N.answer(q, rid, bad, "unittest"))                     # digits + observed_fact refused
        self.assertFalse((q / "responses" / f"{rid}.json").exists())
        good = json.dumps({"role": "news_verifier", "spec_version": "1.0.0", "status": "ok", "claims": [
            {"claim_id": "NWV-1", "claim_type": "source_reported_estimate", "statement": "GDELT listed articles for the ECB query.",
             "value_refs": ["T:news:ecb_rates:articles"], "source_refs": ["E:news:gdelt:ecb_rates"], "derived_from": [],
             "confidence": "high"}]})
        self.assertEqual(N.answer(q, rid, good, "unittest"), [])
        r = N.run(b, self.base / "news", HostSessionProvider(q))
        rid2 = r["pending_request_ids"][0]
        ab = json.dumps({"role": "geopolitical_analyst", "spec_version": "1.0.0", "status": "abstain", "claims": [],
                         "abstention_reason": "insufficient_evidence", "abstention_detail": "fixture"})
        self.assertEqual(N.answer(q, rid2, ab, "unittest"), [])
        r = N.run(b, self.base / "news", HostSessionProvider(q))
        self.assertEqual(r["status"], "complete")
        md = N.render(r, b)
        self.assertIn("METADATA, NOT READ CONTENT", md)
        self.assertNotIn("<b>", md)
        self.assertNotIn("| rates", md)                                       # pipes in titles neutralised
