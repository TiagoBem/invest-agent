"""Treasury and ECB adapters on fixtures copied from real files fetched 2026-10-19
(small excerpts, sources CC0 / reproduction permitted with attribution)."""
import unittest
from pathlib import Path

from agent import pipeline
from agent.adapters import AdapterError, ecb_fx, treasury as TSY
from tests import fixture_data as FD
from tests.helpers import FakeFetcher, TEST_ASSUMPTIONS, TempBase, build_fixture_bundle, fixture_mapping

FIX = Path(__file__).parent / "fixtures"


class Treasury(unittest.TestCase):
    def test_parse_real_excerpt(self):
        o = TSY.parse((FIX / "treasury_sample.csv").read_bytes(), "S:x")
        ten = TSY.latest_on_or_before(o, "10 Yr", "2026-10-16")
        self.assertEqual((ten.value, ten.observation_time[:10]), (5.09, "2026-10-16"))
        self.assertEqual(TSY.latest_on_or_before(o, "10 Yr", "2026-10-15").value, 5.10)
        self.assertEqual(ten.unit, "percent_pa")
        self.assertEqual(ten.source_id, "us_treasury")
        self.assertGreater(ten.publication_time, ten.observation_time)
        self.assertEqual(len(o), 5 * 14)

    def test_blank_cells_are_missing_not_zero(self):
        o = TSY.parse(FD.TREASURY_CSV)
        blank = [x for x in o if x.value is None]
        self.assertEqual(len(blank), 2)
        self.assertTrue(all(x.missing_reason for x in blank))
        self.assertEqual(TSY.latest_on_or_before(o, "10 Yr", "2025-06-01").value, 4.00)

    def test_bad_inputs_raise(self):
        for b in (b"", b"foo,bar\n", FD.TREASURY_CSV.replace(b"4.00", b"x"), FD.TREASURY_CSV.replace(b"20 Yr", b"25 Yr")):
            with self.assertRaises(AdapterError):
                TSY.parse(b)


class ECB(unittest.TestCase):
    def test_parse_and_cross(self):
        o = ecb_fx.parse((FIX / "ecb_sample.xml").read_bytes())
        usd = [x for x in o if x.series_id == "FX:EURUSD" and x.observation_time.startswith("2026-10-19")][0]
        self.assertEqual(usd.value, 1.1225)
        self.assertEqual(usd.unit, "USD_per_EUR")
        self.assertTrue(usd.publication_time.endswith("+02:00"))   # CEST on 19 Oct 2026
        x = ecb_fx.cross_rate(o, "GBP", "USD", "2026-10-19")
        self.assertAlmostEqual(x["value"], 1.1225 / 0.84205)
        self.assertEqual(x["kind"], "derived_cross_rate")
        with self.assertRaises(AdapterError):
            ecb_fx.cross_rate(o, "CHF", "USD", "2026-10-19")

    def test_bad_xml(self):
        with self.assertRaises(AdapterError):
            ecb_fx.parse(b"<html>challenge</html>")
        with self.assertRaises(AdapterError):
            ecb_fx.parse((FIX / "ecb_sample.xml").read_bytes().replace(b"rate='1.1225'", b"rate='-1'"))


class PipelineRiskFree(unittest.TestCase):
    def test_pipeline_uses_treasury_point_in_time(self):
        with TempBase() as d:
            b = build_fixture_bundle(d)
            rf = b["valuation"]["inputs"]["risk_free"]
            self.assertEqual((rf["series"], rf["source_id"], rf["value_percent"], rf["observation_date"]),
                             ("UST:PAR:10Yr", "us_treasury", 4.00, "2025-05-29"))
            keys = {s["source_key"] for s in b["snapshots"].values() if s}
            self.assertIn("us_treasury_par_yield:2025", keys)
            self.assertFalse(any(k.startswith("fred") for k in keys))

    def test_no_fred_url_is_ever_requested(self):
        seen = []
        m = fixture_mapping()
        ff = FakeFetcher(m)

        def spy(url, **kw):
            seen.append(url)
            return ff(url, **kw)
        with TempBase() as d:
            pipeline.fetch_inputs(d, "TST", "1", "2025-06-01", fetcher=spy)
        self.assertFalse([u for u in seen if "stlouisfed" in u])


if __name__ == "__main__":
    unittest.main()
