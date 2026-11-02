"""NY Fed Markets API reference rates (D-118): contract, adapter parse/cache, packet keys and honest labels. No network."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from agent.adapters import nyfed_markets as N
from agent.core import contracts as C
from agent.daily import free_evidence as FE
from agent.daily import macro_extras as X
from agent.daily.bundle import _apply_free
from agent.debate.day_packet import build_day_packet

CUT = "2026-10-28T15:00:00+00:00"
DAYS = ["2026-10-20", "2026-10-21", "2026-10-22", "2026-10-23", "2026-10-26", "2026-10-27"]


def body(days=DAYS, sofr=(3.90, 3.91, 3.91, 3.92, 3.93, 3.95), effr=3.88, rng=((3.75, 4.0),) * 6):
    rows = []
    for d, s, (lo, hi) in zip(days, sofr, rng):
        rows.append({"effectiveDate": d, "type": "SOFR", "percentRate": s, "percentPercentile1": s - 0.07,
                     "percentPercentile25": s - 0.01, "percentPercentile75": s + 0.05, "percentPercentile99": s + 0.09,
                     "volumeInBillions": 3100, "revisionIndicator": ""})
        rows.append({"effectiveDate": d, "type": "EFFR", "percentRate": effr, "percentPercentile1": 3.85,
                     "percentPercentile25": 3.87, "percentPercentile75": 3.89, "percentPercentile99": 3.94,
                     "targetRateFrom": lo, "targetRateTo": hi, "volumeInBillions": 110, "revisionIndicator": ""})
    rows.append({"effectiveDate": "2026-10-28", "type": "SOFRAI", "average30day": 3.895, "average90day": 3.77,
                 "average180day": 3.71, "index": 1.2646, "revisionIndicator": ""})
    rows.append({"effectiveDate": "2026-10-27", "type": "XYZ", "percentRate": 1})
    return json.dumps({"refRates": rows}).encode()


def h15(days, m3, m6, y1, y2):
    def ser(slug, vals):
        return {"output_id": f"T:rates:fed_h15:series:{slug}", "value": [{"session": d, "value": v} for d, v in zip(days, vals)]}
    n = len(days)
    return [ser("RIFSPFF", [3.88] * n), ser("RIFLGFCM03", [m3] * n), ser("RIFLGFCM06", [m6] * n),
            ser("RIFLGFCY01", [y1] * n), ser("RIFLGFCY02", [y2] * n)]


class Contract(unittest.TestCase):
    def test_registered_with_ai_use_and_notice(self):
        c = C.get("nyfed_markets")
        self.assertIs(c.allowed_ai_use, True)
        self.assertIs(c.allowed_storage, True)
        self.assertIn("Terms of Use posted at newyorkfed.org", c.attribution)
        self.assertIn("D-118", c.notes)
        self.assertEqual(C.require("nyfed_markets", "ai_use")["decision"], "allowed")
        self.assertEqual(C.source_id_for_key("nyfed_markets:rates_all"), "nyfed_markets")

    def test_replay_before_authorisation_sees_old_terms(self):
        before = C.view("nyfed_markets", "2026-10-28T12:00:00+00:00")
        self.assertIsNone(before.allowed_ai_use)
        with self.assertRaises(C.LicenceError):
            C.require("nyfed_markets", "ai_use", at="2026-10-28T12:00:00+00:00")

    def test_blocked_sources_stay_blocked(self):
        with self.assertRaises(C.LicenceError):
            C.require("fred", "ai_use")


class Adapter(unittest.TestCase):
    def test_parse_and_availability(self):
        p = N.parse(body())
        self.assertEqual(set(p), {"SOFR", "EFFR", "SOFRAI"})
        last = p["EFFR"][-1]
        self.assertEqual((last["target_from"], last["target_to"]), (3.75, 4.0))
        self.assertEqual(N.available_at("SOFR", "2026-10-23"), "2026-10-26T09:30:00-04:00")   # Fri -> Mon
        self.assertEqual(N.available_at("SOFRAI", "2026-10-28"), "2026-10-28T08:30:00-04:00")

    def test_fetch_caches_and_manifests_without_network(self):
        calls = []
        with tempfile.TemporaryDirectory() as d:
            get = lambda url: calls.append(url) or body()
            p1 = N.fetch(today=date(2026, 10, 28), get=get, cache=Path(d))
            p2 = N.fetch(today=date(2026, 10, 28), get=get, cache=Path(d))
            self.assertEqual(p1, p2)
            self.assertEqual(len(calls), 1)
            self.assertIn("/api/rates/all/search.json?startDate=", calls[0])
            m = [json.loads(x) for x in (Path(d) / "manifest.jsonl").read_text().splitlines()]
            self.assertEqual(m[0]["licence"], "D-118")
            self.assertEqual(N.latest_cached(Path(d)), p1)

    def test_bad_response_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                N.fetch(today=date(2026, 10, 28), get=lambda u: b'{"error": 1}', cache=Path(d))


class Packet(unittest.TestCase):
    def _rows(self, cut=CUT):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "rates_all_2026-10-28.json").write_bytes(body())
            return FE.load_nyfed(cut, cache=Path(d))

    def test_rows_respect_cutoff(self):
        rows, gaps = self._rows("2026-10-28T12:00:00+00:00")       # 08:00 ET: 27 Oct rates not yet published
        self.assertEqual(gaps, [])
        ids = [r["output_id"] for r in rows]
        self.assertIn("T:rates:nyfed:sofr:2026-10-26", ids)
        self.assertNotIn("T:rates:nyfed:sofr:2026-10-27", ids)
        self.assertNotIn("T:rates:nyfed:sofr_avg30:2026-10-28", ids)  # SOFRAI 28 Oct at 08:30 ET
        rows, _ = self._rows()
        self.assertIn("T:rates:nyfed:sofr:2026-10-27", [r["output_id"] for r in rows])

    def test_missing_cache_is_a_gap(self):
        with tempfile.TemporaryDirectory() as d:
            rows, gaps = FE.load_nyfed(CUT, cache=Path(d))
        self.assertEqual(rows, [])
        self.assertTrue(gaps and gaps[0].startswith("nyfed:"))

    def test_anchor_block_values_and_labels(self):
        rows, _ = self._rows()
        fo = h15(DAYS, 4.24, 4.37, 4.49, 4.70)
        blk, outs, gaps = X.nyfed_policy_anchor(rows, fo, CUT)
        self.assertEqual(blk["status"], "ok")
        self.assertEqual(gaps, [])
        o = {x["output_id"]: x for x in outs}
        self.assertAlmostEqual(o["T:rates:nyfed:spread:sofr_effr:2026-10-27"]["value"], 7.0)
        self.assertAlmostEqual(o["T:rates:nyfed:target_range:2026-10-27"]["value"], 3.875)
        self.assertAlmostEqual(o["T:rates:nyfed:effr_minus_floor:2026-10-27"]["value"], 13.0)
        self.assertAlmostEqual(o["T:rates:nyfed:chg5d:sofr:2026-10-27"]["value"], 5.0)
        self.assertAlmostEqual(o["T:fed:implied:nyfed_h15:spread:3m_sofr:2026-10-27"]["value"], 29.0)
        fwd = o["T:fed:implied:nyfed_h15:fwd_minus_mid:3m6m:2026-10-27"]
        self.assertAlmostEqual(fwd["value"], round(((4.37 * 6 - 4.24 * 3) / 3 - 3.875) * 100, 1))
        for x in outs:
            self.assertIs(x["meta"]["is_probability"], False)
            self.assertTrue(x["meta"]["proxy"])
            self.assertIn("nyfed_markets", x["sources"])
        self.assertIs(blk["is_probability"], False)

    def test_range_change_detected(self):
        rng = ((3.5, 3.75),) * 3 + ((3.75, 4.0),) * 3
        rows = FE.nyfed_rows(N.parse(body(rng=rng)), CUT)
        blk, _, _ = X.nyfed_policy_anchor(rows, [], CUT)
        ch = blk["target_range"]["last_change_in_window"]
        self.assertEqual(ch["effective_date"], "2026-10-23")
        self.assertEqual(ch["change_bp"], 25.0)

    def test_unavailable_without_rates(self):
        blk, outs, gaps = X.nyfed_policy_anchor([], [], CUT)
        self.assertEqual(blk["status"], "unavailable")
        self.assertEqual(outs, [])
        self.assertTrue(gaps)

    def test_packet_carries_nyfed_keys_and_source_status(self):
        rows, _ = self._rows()
        fo = h15(DAYS, 4.24, 4.37, 4.49, 4.70)
        blk, outs, _ = X.nyfed_policy_anchor(rows, fo, CUT)
        fe = {"nyfed_outputs": rows, "nyfed_rates": blk, "extra_outputs": outs,
              "fed_policy_path": {"status": "ok", "nyfed_anchor_keys": [k for k in blk["keys"] if k.startswith("T:fed:")]}}
        o2, ev, cat = _apply_free(fe, CUT)
        pkt = build_day_packet({"as_of": "2026-10-28", "free_evidence": fe}, {"tool_outputs": o2, "evidence": ev})
        self.assertIn("T:rates:nyfed:sofr:2026-10-27", pkt["evidence_keys"]["nyfed"])
        self.assertTrue(any(k.startswith("T:fed:implied:nyfed_h15:") for k in pkt["evidence_keys"]["fed_policy_path"]))
        self.assertEqual(pkt["nyfed_rates"]["status"], "ok")
        self.assertIn("nyfed_rates", cat)
        self.assertIn("NOT probabilities", cat["nyfed_rates"])

    def test_collect_live_with_injected_fed_does_not_read_real_cache(self):
        called = []
        fe = FE.collect_live(Path(tempfile.mkdtemp()), "2026-10-28", lambda *a, **k: None, CUT, extras=False,
                             holdings={"positions": []}, creds=None, universe=[], ticker_by_cik={},
                             fed_loader=lambda c: ([], []), nyfed_loader=lambda c: called.append(c) or ([], ["nyfed: x"]))
        self.assertEqual(called, [CUT])
        self.assertIn("nyfed: x", fe["gaps"])


if __name__ == "__main__":
    unittest.main()
