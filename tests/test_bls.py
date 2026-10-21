"""BLS adapter on a SYNTHETIC fixture shaped like the documented v1 response (no network)."""
import json
import unittest

from agent.adapters import AdapterError, bls
from agent.core import contracts as C

FIX = {"status": "REQUEST_SUCCEEDED", "responseTime": 10, "message": [], "Results": {"series": [
    {"seriesID": "CUUR0000SA0", "data": [
        {"year": "2025", "period": "M13", "periodName": "Annual", "value": "320.0", "footnotes": [{}]},
        {"year": "2025", "period": "M02", "periodName": "February", "value": "319.1", "footnotes": [{}]},
        {"year": "2025", "period": "M01", "periodName": "January", "value": "317.7", "footnotes": [{"code": "P", "text": "Preliminary."}]}]},
    {"seriesID": "CES0000000001", "data": [{"year": "2025", "period": "M01", "value": "-", "footnotes": [{}]}]},
    {"seriesID": "NOTALLOWED", "data": [{"year": "2025", "period": "M01", "value": "1"}]}]}}
RT = "2026-10-20T21:00:00+00:00"


class BLS(unittest.TestCase):
    def test_parse(self):
        obs = bls.parse(json.dumps(FIX).encode(), "snap", RT)
        cpi = [o for o in obs if o.series_id == "BLS:CUUR0000SA0"]
        self.assertEqual([o.value for o in cpi], [317.7, 319.1])             # M13 dropped, sorted
        self.assertIn("footnote:P", cpi[0].transformations)
        self.assertEqual(cpi[0].publication_time, RT)                          # vintage = retrieval
        ces = [o for o in obs if o.series_id == "BLS:CES0000000001"][0]
        self.assertIsNone(ces.value)
        self.assertIn("latest_vintage_only:revised_series", ces.transformations)
        self.assertFalse(any("NOTALLOWED" in o.series_id for o in obs))

    def test_errors_and_limits(self):
        with self.assertRaises(AdapterError):
            bls.parse(json.dumps({"status": "REQUEST_NOT_PROCESSED", "message": ["daily threshold"]}).encode(), "s", RT)
        with self.assertRaises(AdapterError):
            bls.parse(b"<html>", "s", RT)
        with self.assertRaises(AdapterError):
            bls.payload(start=2000, end=2015)
        with self.assertRaises(AdapterError):
            bls.payload(series=("XYZ",))
        with self.assertRaises(AdapterError):
            bls.parse(json.dumps(FIX).encode(), "s", None)

    def test_assumed_availability_and_contract(self):
        self.assertEqual(bls.assumed_available("CUUR0000SA0", "2025-11"), "2026-01-01T00:00:00+00:00")
        c = C.get("bls")
        self.assertTrue(c.allowed_storage and c.allowed_ai_use)
        self.assertEqual(C.source_id_for_key("bls:v1:2017-2026"), "bls")

    def test_merge_later_vintage_wins(self):
        a = bls.parse(json.dumps(FIX).encode(), "a", "2026-10-01T00:00:00+00:00")
        f2 = json.loads(json.dumps(FIX)); f2["Results"]["series"][0]["data"][1]["value"] = "319.2"
        b = bls.parse(json.dumps(f2).encode(), "b", RT)
        m = [o for o in bls.merge([a, b]) if o.series_id == "BLS:CUUR0000SA0"]
        self.assertEqual(m[-1].value, 319.2)
