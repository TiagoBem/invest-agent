"""Eurostat (JSON-stat) and BIS (CSV) adapters + studies PIT loading — fixtures only, no network."""
import json
import tempfile
import unittest
from pathlib import Path

from agent.adapters import AdapterError, bis, eurostat
from agent.core.pit import LeakageError, PointInTimeStore
from agent.common.fetch import FetchResult
from agent.studies import macro_data as M

SID = "EUROSTAT:HICP:EA:TOTAL:RCH_A"


def jsonstat(values, periods=("2026-07", "2026-08", "2026-09"), updated="2026-10-16T23:00:00+0200", status=None, ncat=1):
    d = {"version": "2.0", "class": "dataset", "id": ["freq", "unit", "coicop18", "geo", "time"],
         "size": [1, ncat, 1, 1, len(periods)], "updated": updated,
         "dimension": {"time": {"category": {"index": {p: i for i, p in enumerate(periods)}}}},
         "value": {str(i): v for i, v in enumerate(values) if v is not None}}
    if status:
        d["status"] = status
    return json.dumps(d).encode()


BIS_CSV = ("FREQ,REF_AREA,UNIT_MEASURE,UNIT_MULT,TIME_FORMAT,COMPILATION,DECIMALS,SOURCE_REF,SUPP_INFO_BREAKS,TITLE,TIME_PERIOD,"
           "OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK\n"
           "D,XM,368,0,,x,4,ECB,,t,2026-09-15,2.25,A,F,\n"
           "D,XM,368,0,,x,4,ECB,,t,2026-09-16,2.5,A,F,\n"
           "D,XM,368,0,,x,4,ECB,,t,2026-09-17,,M,F,\n"
           "D,ZZ,368,0,,x,4,?,,t,2026-09-17,9.9,A,F,\n").encode()


class Eurostat(unittest.TestCase):
    def test_url_allowlist(self):
        u = eurostat.url(SID, "2025-01")
        self.assertIn("prc_hicp_minr", u)
        self.assertIn("coicop18=TOTAL", u)
        self.assertIn("unit=RCH_A", u)
        with self.assertRaises(AdapterError):
            eurostat.url("EUROSTAT:SOMETHING:ELSE")

    def test_parse_vintage_and_missing(self):
        obs = eurostat.parse(jsonstat([2.0, 2.1, None], status={"1": "p"}), SID, "S:x", "2026-10-20T20:00:00+00:00")
        self.assertEqual([o.value for o in obs], [2.0, 2.1, None])
        self.assertTrue(obs[2].missing_reason)
        self.assertEqual(obs[1].transformations, ("status:p",))
        self.assertEqual(obs[0].observation_time, "2026-07-01T00:00:00+02:00")       # period start, Brussels
        self.assertEqual(obs[0].publication_time, "2026-10-16T23:00:00+02:00")       # dataset 'updated' = vintage
        self.assertEqual(obs[0].source_id, "eurostat")

    def test_multi_series_response_refused(self):
        with self.assertRaises(AdapterError):
            eurostat.parse(jsonstat([1, 2, 3], ncat=2), SID)

    def test_error_and_garbage(self):
        with self.assertRaises(AdapterError):
            eurostat.parse(b'{"error":{"status":400,"label":"bad"}}', SID)
        with self.assertRaises(AdapterError):
            eurostat.parse(b"<html>", SID)

    def test_pit_vintages(self):
        v1 = eurostat.parse(jsonstat([2.0, 2.1], ("2026-07", "2026-08"), "2026-09-17T11:00:00+0200"), SID)
        v2 = eurostat.parse(jsonstat([2.0, 2.2, 2.4], updated="2026-10-16T23:00:00+0200"), SID)   # Aug revised
        st = PointInTimeStore(v1 + v2)
        self.assertEqual(st.view("2026-10-01T00:00:00+00:00").get(SID, "value", v1[1].observation_time).value, 2.1)
        self.assertEqual(st.view("2026-10-17T00:00:00+00:00").get(SID, "value", v1[1].observation_time).value, 2.2)
        with self.assertRaises(LeakageError):
            st.view("2026-10-01T00:00:00+00:00").get(SID, "value", v2[2].observation_time)


class Bis(unittest.TestCase):
    def test_parse(self):
        obs = bis.parse(BIS_CSV, "S:b", "2026-10-20T19:59:27+00:00")
        self.assertEqual([o.series_id for o in obs], ["BIS:CBPOL:D:XM"] * 3)          # ZZ not allowlisted -> dropped
        self.assertEqual(obs[1].value, 2.5)
        self.assertIsNone(obs[2].value)
        self.assertEqual(obs[0].publication_time, "2026-10-20T19:59:27+00:00")       # conservative: retrieval time
        self.assertEqual(bis.changes(obs, "BIS:CBPOL:D:XM"), [("2026-09-16", 2.25, 2.5)])
        self.assertEqual(bis.latest(obs, "BIS:CBPOL:D:XM").value, 2.5)

    def test_requires_retrieval_time_and_header(self):
        with self.assertRaises(AdapterError):
            bis.parse(BIS_CSV)
        with self.assertRaises(AdapterError):
            bis.parse(b"a,b\n1,2\n", retrieval_time="2026-10-20T00:00:00+00:00")
        bad = BIS_CSV.replace(b",368,", b",999,")
        with self.assertRaises(AdapterError):
            bis.parse(bad, retrieval_time="2026-10-20T00:00:00+00:00")

    def test_url_allowlist(self):
        self.assertIn("D.US+XM", bis.url(("US", "XM")))
        with self.assertRaises(AdapterError):
            bis.url(("ZZ",))


class StudiesStore(unittest.TestCase):
    def test_fetch_into_separate_base_and_load(self):
        def fake(url, headers=None, **kw):
            body = BIS_CSV if "bis.org" in url else jsonstat([6.3, 6.4, None])
            return FetchResult(url, "ok", 200, body, None, 1, 1)
        with tempfile.TemporaryDirectory() as d:
            ents = M.fetch(Path(d), fetcher=fake)
            self.assertTrue(all(e["status"] == "ok" for e in ents))
            self.assertTrue((Path(d) / "data/snapshots/manifest.jsonl").exists())
            L = M.load(Path(d))
            self.assertEqual(L["errors"], [])
            lv = M.latest_values(L, "2099-01-01T00:00:00+00:00")   # was 2026-10-21: clock-dependent, failed after 00:00 UTC 21 Oct
            self.assertEqual(lv["EUROSTAT:UNE:EA21:SA:PC_ACT"]["value"], 6.4)                # skips trailing missing
            self.assertEqual(lv["BIS:CBPOL:D:XM"]["value"], 2.5)
            self.assertNotIn("BIS:CBPOL:D:XM", M.latest_values(L, "2026-10-01T00:00:00+00:00"))  # not yet retrieved
