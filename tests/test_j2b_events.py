import unittest

from agent.hypotheses import engine_v2 as E2, strategies as S
from agent.hypotheses.catalogue_events import EVENTS
from agent.hypotheses.runner_v3 import bench_of


class J2bEventsTests(unittest.TestCase):
    def test_lowcost_bench_excludes_costly_themes(self):
        sig, p = bench_of("ew_lowcost:usa")
        self.assertEqual(sig, "jkp_static")
        self.assertEqual(len(p["assets"]), 11)
        self.assertFalse(any("short_term_reversal" in a or "seasonality" in a for a in p["assets"]))

    def test_vol_managed_pit_and_cap(self):
        n = 200
        ms = [f"{1990 + i // 12}-{i % 12 + 1:02d}" for i in range(n)]
        r = [0.01 if i % 2 else -0.01 for i in range(n)]
        for i in range(150, n):
            r[i] = 1e-6 * (i % 2)
        p = {"months": ms, "ret": {"x": r}, "decision_time": [f"{m}-28T21:00:00Z" for m in ms],
             "avail": {"ret": [f"{ms[min(i + 1, n - 1)]}-01T00:00:00Z" for i in range(n)], "sig": [f"{m}-01T00:00:00Z" for m in ms]}}
        w = S.jkp_vol_managed(E2.AuditedView(p, 199), {"asset": "x"})
        self.assertEqual(w, {"x": 2.0})                       # calm recent vol -> capped leverage
        w = S.jkp_vol_managed(E2.AuditedView(p, 140), {"asset": "x"})
        self.assertAlmostEqual(w["x"], 1.0, places=6)

    def test_events_are_blocked(self):
        self.assertTrue(all(e.status == "blocked" and e.blocked_by for e in EVENTS))


if __name__ == "__main__":
    unittest.main()


class InsiderParserTests(unittest.TestCase):
    def test_purchase_aggregation_and_no_names(self):
        import tempfile, zipfile
        from pathlib import Path
        from agent.studies import sec_events as SE
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "2020q1_form345.zip"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("SUBMISSION.tsv", "ACCESSION_NUMBER\tFILING_DATE\tDOCUMENT_TYPE\tISSUERCIK\tISSUERTRADINGSYMBOL\n"
                           "a1\t02-JAN-2020\t4\t0000000042\tabc\na2\t02-JAN-2020\t4\t0000000042\tabc\na3\t02-JAN-2020\t3\t0000000042\tabc\n")
                z.writestr("REPORTINGOWNER.tsv", "ACCESSION_NUMBER\tRPTOWNERNAME\tRPTOWNER_RELATIONSHIP\n"
                           "a1\tJANE ROE\tDirector\na2\tJOHN ROE\tOfficer,Director\n")
                z.writestr("NONDERIV_TRANS.tsv", "ACCESSION_NUMBER\tTRANS_DATE\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\tTRANS_ACQUIRED_DISP_CD\n"
                           "a1\t30-DEC-2019\tP\t100\t10\tA\na2\t31-DEC-2019\tP\t10\t10\tA\na2\t31-DEC-2019\tM\t5\t1\tA\na3\t31-DEC-2019\tP\t1\t1\tA\n")
            ev = SE.insider_quarter(p)
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertEqual((e["cik"], e["symbol"], e["n_buy_filings"], e["buy_usd"], e["available_utc"]), ("42", "ABC", 2, 1100.0, "2020-01-03T00:00:00Z"))
        self.assertTrue(e["officer_buy"] and e["director_buy"])
        self.assertNotIn("ROE", json.dumps(e))


import json  # noqa: E402
