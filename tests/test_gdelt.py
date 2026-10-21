import json
import unittest

from agent.adapters import AdapterError, gdelt as G
from agent.core import contracts as C

BODY = json.dumps({"articles": [
    {"url": "https://a.example/x", "url_mobile": "", "title": "Central bank holds rates", "seendate": "20261020T101500Z",
     "socialimage": "https://a.example/i.jpg", "domain": "a.example", "language": "English", "sourcecountry": "United States"},
    {"url": "https://b.example/y", "title": "Banco central mantém taxas", "seendate": "20261020T091500Z",
     "domain": "b.example", "language": "Portuguese", "sourcecountry": "Portugal"},
    {"url": "", "title": "no url", "seendate": "20261020T091500Z"}]}).encode()


class Gdelt(unittest.TestCase):
    def test_parse_keeps_metadata_only(self):
        rows = G.parse_artlist(BODY)
        self.assertEqual(len(rows), 2)
        self.assertEqual(set(rows[0]), set(G.KEEP))
        self.assertNotIn("socialimage", rows[0])
        self.assertEqual(rows[0]["seendate"], "2026-10-20T10:15:00+00:00")

    def test_non_json_is_error_and_empty_is_empty(self):
        with self.assertRaises(AdapterError):
            G.parse_artlist(b"Your query was too short")
        self.assertEqual(G.parse_artlist(b""), [])
        self.assertEqual(G.parse_artlist(b"{}"), [])

    def test_coverage_and_evidence_labelled(self):
        rows = G.parse_artlist(BODY)
        cov = G.coverage(rows)
        self.assertEqual((cov["articles"], cov["distinct_domains"], cov["distinct_countries"]), (2, 2, 2))
        ev = G.to_evidence("ecb", "ECB rates", rows, "S:x", "2026-10-20T11:00:00+00:00")
        self.assertTrue(ev["evidence_id"].startswith("E:news:"))
        self.assertIn("METADATA ONLY", ev["content"]["label"])
        self.assertNotIn("text", json.dumps(ev["content"]["items"]).lower().replace("context", ""))

    def test_rate_gate_spacing(self):
        t = [0.0]; slept = []
        g = G.RateGate(5, clock=lambda: t[0], sleep=lambda s: (slept.append(s), t.__setitem__(0, t[0] + s)))
        g.wait(); t[0] += 1; g.wait()
        self.assertEqual(slept, [4.0])

    def test_url_and_contract(self):
        u = G.artlist_url("ECB interest rates", maxrecords=10)
        self.assertIn("mode=ArtList", u); self.assertIn("format=json", u)
        with self.assertRaises(ValueError):
            G.artlist_url("x", maxrecords=500)
        c = C.get("gdelt")
        self.assertTrue(c.allowed_storage and c.allowed_ai_use)
