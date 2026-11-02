"""Post DAC r3 dual abstain (28 Oct 2026): licence-cleared policy-path proxy (H.15), EX-99.1 model surprise from the
issuer's own filings (SRW / SRW-drift SUE, stated YoY, cadence window) and the BLS revision baseline. No network."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from agent.daily import earnings_baseline as EB
from agent.daily import macro_extras as X
from agent.daily.bundle import _apply_free
from agent.debate.day_packet import build_day_packet

CUT = "2026-10-28T12:00:00+00:00"
ACC = "0000000001-26-000010"
ACCEPTED = "2026-10-27T20:30:00+00:00"


def _q(y, q):
    ends = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
    starts = {1: (1, 1), 2: (4, 1), 3: (7, 1), 4: (10, 1)}
    return date(y, *starts[q]), date(y, *ends[q])


def companyfacts(rev_by_q, eps_by_q=None, q4_annual_only=(), late_current=None):
    """rev_by_q: {(y,q): value}. Each quarter filed 35 d after its end. Q4 of years in q4_annual_only is only in the
    10-K as an FY figure. late_current: (y,q,value) filed AFTER the 8-K acceptance (must be ignored)."""
    def rows(vals):
        out = []
        for (y, q), v in sorted(vals.items()):
            st, en = _q(y, q)
            filed = (en + timedelta(days=35)).isoformat()
            if q == 4 and y in q4_annual_only:
                tot = sum(vals[(y, k)] for k in (1, 2, 3)) + v
                out.append({"start": f"{y}-01-01", "end": en.isoformat(), "val": tot, "filed": filed, "form": "10-K",
                            "fy": y, "fp": "FY"})
            else:
                out.append({"start": st.isoformat(), "end": en.isoformat(), "val": v, "filed": filed,
                            "form": "10-Q", "fy": y, "fp": f"Q{q}"})
        return out
    rr = rows(rev_by_q)
    if late_current:
        y, q, v = late_current
        st, en = _q(y, q)
        rr.append({"start": st.isoformat(), "end": en.isoformat(), "val": v, "filed": "2026-10-28", "form": "10-Q"})
    g = {"Revenues": {"units": {"USD": rr}}}
    if eps_by_q:
        g["EarningsPerShareDiluted"] = {"units": {"USD/shares": rows(eps_by_q)}}
    return {"facts": {"us-gaap": g}}


# revenue grows 10/quarter-year: Q(t) - Q(t-4) = 40 every quarter except one shock, from 2024Q1 to 2026Q2
REV = {}
v = 1000.0
for y in (2024, 2025, 2026):
    for q in (1, 2, 3, 4):
        if (y, q) > (2026, 2):
            break
        REV[(y, q)] = v
        v += 10.0
REV[(2025, 2)] += 8.0      # make the seasonal differences non-constant (stdev > 0)


class Baseline(unittest.TestCase):
    def test_discrete_quarters_point_in_time_and_q4_subtraction(self):
        cf = companyfacts(REV, q4_annual_only=(2024,), late_current=(2026, 3, 999999.0))
        qs = EB.discrete_quarters(cf["facts"]["us-gaap"]["Revenues"]["units"]["USD"], date(2026, 10, 27))
        ends = [q["end"] for q in qs]
        self.assertNotIn("2026-09-30", ends)                      # 10-Q filed after the release: excluded
        q4 = next(q for q in qs if q["end"] == "2024-12-31")
        self.assertEqual(q4["derived"], "q4_by_subtraction")
        self.assertAlmostEqual(q4["value"], REV[(2024, 4)])

    def test_srw_drift_sue_math(self):
        cf = companyfacts(REV)
        actual = 1150.0
        outs, gaps = EB.fact_baseline(ACC, {"metric": "revenue", "value_usd": actual, "scope": "headline"},
                                      "Revenue increased 10.0% to $1,150.0 million", ACCEPTED, cf, None, "ZZZ", "Q3 FY2026")
        o = {x["output_id"].split(f"{ACC}:")[1]: x for x in outs}
        t4 = REV[(2025, 3)]
        self.assertEqual(o["revenue:est:srw"]["value"], t4)
        self.assertTrue(o["revenue:est:srw"]["meta"]["is_estimate"])
        self.assertAlmostEqual(o["revenue:surprise:srw"]["value"], (actual - t4) / t4, places=6)
        # seasonal diffs available before the release: ends 2025-03..2026-06 -> 6 diffs
        diffs = []
        for (y, q) in [(2025, 1), (2025, 2), (2025, 3), (2025, 4), (2026, 1), (2026, 2)]:
            diffs.append(REV[(y, q)] - REV[(y - 1, q)])
        import statistics as S
        e2 = t4 + S.mean(diffs)
        self.assertAlmostEqual(o["revenue:est:srw_drift"]["value"], e2, places=4)
        self.assertAlmostEqual(o["revenue:sue:srw_drift"]["value"], round((actual - e2) / S.stdev(diffs), 4), places=4)
        self.assertEqual(o["revenue:yoy_stated"]["value"], 10.0)
        self.assertFalse(o["revenue:yoy_stated"]["meta"]["is_estimate"])
        self.assertIn("stated_yoy_check", o["revenue:est:srw"]["meta"])

    def test_gaps_not_numbers_when_history_or_scope_missing(self):
        outs, gaps = EB.fact_baseline(ACC, {"metric": "revenue", "value_usd": 5.0, "scope": "sub_line"}, None, ACCEPTED,
                                      companyfacts(REV), None, "ZZZ", "Q3 FY2026")
        self.assertEqual(outs, [])
        self.assertTrue(any("sub-line" in g for g in gaps))
        outs, gaps = EB.fact_baseline(ACC, {"metric": "diluted_eps", "value_usd": 1.0, "adjusted": True}, None, ACCEPTED,
                                      companyfacts(REV), None, "ZZZ", "Q3 FY2026")
        self.assertEqual(outs, [])
        outs, gaps = EB.fact_baseline(ACC, {"metric": "revenue", "value_usd": 1.0, "scope": "headline"}, None, ACCEPTED,
                                      None, None, "ZZZ", "Q3 FY2026")
        self.assertEqual(outs, [])
        self.assertTrue(any("not estimated" in g for g in gaps))

    def test_scope_mismatch_ratio_blocks_surprise(self):
        outs, gaps = EB.fact_baseline(ACC, {"metric": "revenue", "value_usd": 50000.0, "scope": "headline"}, None,
                                      ACCEPTED, companyfacts(REV), None, "ZZZ", "Q3 FY2026")
        self.assertFalse(any(":surprise:" in o["output_id"] for o in outs))
        self.assertTrue(any("sanity band" in g for g in gaps))

    def test_prior_ex99_vintage_fallback(self):
        rows = [{"payload": {"tickers": ["ZZZ"], "fiscal_period": "Q3 FY2025", "accession": "0000000001-25-000010",
                             "numeric_facts": [{"metric": "revenue", "value_usd": 900.0, "scope": "headline"}]}}]
        prior = EB._prior_ex99(rows, "ZZZ", "Q3 FY2026", "revenue")
        outs, _ = EB.fact_baseline(ACC, {"metric": "revenue", "value_usd": 990.0, "scope": "headline"}, None, ACCEPTED,
                                   None, prior, "ZZZ", "Q3 FY2026")
        est = next(o for o in outs if o["output_id"].endswith(":est:srw"))
        self.assertEqual(est["value"], 900.0)
        self.assertEqual(est["meta"]["basis"], "prior_ex99_vintage")

    def test_stated_yoy(self):
        self.assertEqual(EB.stated_yoy("Revenue increased 10.6% to $690.9 million"), 10.6)
        self.assertEqual(EB.stated_yoy("Net income of $33.3 million, a decline of 1.8%"), -1.8)
        self.assertEqual(EB.stated_yoy("Revenue of $1.2 billion, a 4% decrease"), -4.0)
        self.assertIsNone(EB.stated_yoy("Revenue was $5 billion"))
        self.assertIsNone(EB.stated_yoy("Operating margin up 3.1% in constant currency"))

    def test_next_window_and_block(self):
        rel = ["2026-01-28T21:00:00+00:00", "2026-04-28T21:00:00+00:00", "2026-07-28T21:00:00+00:00", ACCEPTED]
        nw = EB.next_window(rel, date(2026, 10, 28))
        self.assertTrue(nw["is_estimate"])
        self.assertEqual(nw["status"], "upcoming")
        ev = [{"evidence_id": f"E:sec:8k:ex99:{ACC}", "content": {
            "accession": ACC, "cik": 1, "tickers": ["ZZZ"], "accepted_utc": ACCEPTED, "fiscal_period": "Q3 FY2026",
            "fact_sentences": ["Revenue increased 10.0% to $1,150.0 million"],
            "numeric_facts": [{"metric": "revenue", "value_usd": 1150.0, "sentence_idx": 0, "scope": "headline",
                               "match": "Revenue increased 10.0% to $1,150.0 million"}]}}]
        rows = [{"payload": {"form": "8-K", "cik": 1, "accepted_utc": t}} for t in rel]
        blk, outs, gaps = EB.baseline_block(ev, rows, CUT, facts_loader=lambda c: (companyfacts(REV), "S:cf:1"))
        keys = {o["output_id"] for o in outs}
        self.assertIn(f"T:sec:8k:ex99:{ACC}:revenue:sue:srw_drift", keys)
        self.assertIn("T:sec:8k:next_window:1", keys)
        self.assertEqual(blk["rows"][0]["companyfacts_snapshot"], "S:cf:1")


def _h15(days, effr, m3, m6, y1, y2=None, y10=None):
    def ser(slug, vals):
        return {"output_id": f"T:rates:fed_h15:series:{slug}", "value": [{"session": d, "value": v} for d, v in zip(days, vals)]}
    outs = [ser("RIFSPFF", effr), ser("RIFLGFCM03", m3), ser("RIFLGFCM06", m6), ser("RIFLGFCY01", y1)]
    if y2:
        outs.append(ser("RIFLGFCY02", y2))
    if y10:
        outs.append(ser("RIFLGFCY10", y10))
    return outs


DAYS = ["2026-10-19", "2026-10-20", "2026-10-21", "2026-10-22", "2026-10-23", "2026-10-26"]


class PolicyPath(unittest.TestCase):
    def test_proxy_math_and_labels(self):
        fo = _h15(DAYS, [3.88] * 6, [4.20] * 5 + [4.22], [4.35] * 6, [4.47] * 6, [4.70] * 5 + [4.68], [5.0] * 5 + [5.01])
        blk, outs, gaps = X.policy_path_proxy(fo, CUT)
        self.assertEqual(gaps, [])
        o = {x["output_id"]: x for x in outs}
        self.assertEqual(o["T:fed:implied:h15:spread:3m_effr:2026-10-26"]["value"], 34.0)
        f = o["T:fed:implied:h15:fwd:3m6m:2026-10-26"]
        self.assertAlmostEqual(f["value"], (4.35 * 6 - 4.22 * 3) / 3, places=4)
        self.assertFalse(f["meta"]["is_probability"])
        self.assertTrue(f["meta"]["proxy"])
        self.assertEqual(o["T:fed:implied:h15:chg1d:3m_effr:2026-10-26"]["value"], 2.0)
        self.assertEqual(o["T:fed:implied:h15:chg1d:2s10s:2026-10-26"]["value"], 3.0)   # 10y +1, 2y -2
        self.assertIn("cme_fedwatch", blk["blocked_alternatives"])
        self.assertEqual(outs[0]["sources"], ["fed_ddp"])

    def test_missing_series_is_gap(self):
        blk, outs, gaps = X.policy_path_proxy([], CUT)
        self.assertEqual(outs, [])
        self.assertEqual(blk["status"], "unavailable")
        self.assertTrue(gaps)

    def test_packet_carries_policy_path_and_baseline_blocks(self):
        fo = _h15(DAYS, [3.88] * 6, [4.2] * 6, [4.3] * 6, [4.4] * 6)
        blk, outs, _ = X.policy_path_proxy(fo, CUT)
        fe = {"fed_policy_path": blk, "extra_outputs": outs, "ex99_baseline": {"schema": "ex99_baseline/1", "rows": []}}
        o2, ev, cat = _apply_free(fe, CUT)
        pkt = build_day_packet({"as_of": "2026-10-28", "free_evidence": fe}, {"tool_outputs": o2, "evidence": ev})
        self.assertTrue(pkt["evidence_keys"]["fed_policy_path"])
        self.assertEqual(pkt["fed_policy_path"]["status"], "ok")
        self.assertIsNotNone(pkt["ex99_baseline"])
        self.assertIn("fed_policy_path", cat)

    def test_no_blocked_vendor_urls_in_new_code(self):
        for p in ("agent/daily/earnings_baseline.py", "agent/daily/macro_extras.py"):
            src = (Path(__file__).resolve().parents[1] / p).read_text().lower()
            for bad in ("fred.stlouisfed", "cmegroup.com", "finance.yahoo", "query1.finance", "zacks.com",
                        "markets.newyorkfed.org", "atlantafed.org"):
                self.assertNotIn(bad, src, f"{bad} in {p}")


class BlsBaseline(unittest.TestCase):
    def _body(self, sep):
        data = [{"year": "2026", "period": f"M{m:02d}", "value": str(159000 + 20 * m + (sep if m == 9 else 0)), "footnotes": []}
                for m in range(1, 10)]
        data += [{"year": "2025", "period": f"M{m:02d}", "value": str(158700 + 20 * m + (5 if m % 2 else 0)), "footnotes": []}
                 for m in range(1, 13)]
        return json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [
            {"seriesID": "CES0000000001", "data": data}]}}).encode()

    def test_studies_seed_used_when_no_daily_vintage_and_z(self):
        seed = {"CES0000000001": [{"month": "2026-08", "value": 159150.0}, {"month": "2026-09", "value": 159180.0}]}
        with tempfile.TemporaryDirectory() as d:
            blk, outs, gaps = X.load_bls("2026-10-28", CUT, fetch=lambda y: (self._body(0), "v1"), vintage_dir=Path(d),
                                         studies_seed=lambda a: (seed, "studies:S:x@2026-10-20"))
            self.assertTrue((Path(d) / "2026-10-28.json").exists())
        self.assertEqual(blk["revision_baseline_kind"], "studies_seed")
        self.assertEqual(blk["revision_baseline_vintage"], "studies:S:x@2026-10-20")
        o = {x["output_id"]: x for x in outs}
        self.assertEqual(o["T:macro:bls:rev:CES0000000001:2026-08"]["value"], 10.0)     # 159160 - 159150
        z = o["T:macro:bls:surp:CES0000000001:2026-09"]
        self.assertTrue(z["meta"]["is_estimate"])
        self.assertEqual(z["meta"]["n"], 12)

    def test_daily_vintage_preferred_over_seed(self):
        with tempfile.TemporaryDirectory() as d:
            X.load_bls("2026-10-27", CUT, fetch=lambda y: (self._body(0), "v1"), vintage_dir=Path(d), studies_seed=None)
            blk, outs, _ = X.load_bls("2026-10-28", CUT, fetch=lambda y: (self._body(7), "v1"), vintage_dir=Path(d),
                                      studies_seed=lambda a: self.fail("seed must not be read"))
        self.assertEqual(blk["revision_baseline_kind"], "daily_vintage")
        self.assertEqual(blk["revision_baseline_vintage"], "2026-10-27")
        self.assertIn("T:macro:bls:rev:CES0000000001:2026-09", {o["output_id"] for o in outs})

    def test_real_studies_seed_is_readable(self):
        prev, name = X.studies_bls_baseline("2026-10-28")
        if prev is None:
            self.skipTest("studies BLS snapshot not on this box")
        self.assertIn("CES0000000001", prev)
        self.assertTrue(name.startswith("studies:"))
        p2, _ = X.studies_bls_baseline("2026-10-20")        # retrieved on 20 Oct: not strictly before -> not a baseline
        self.assertIsNone(p2)


if __name__ == "__main__":
    unittest.main()
