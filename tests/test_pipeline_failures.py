"""Failure handling: missing/failed sources produce explicit nulls, never values."""
import unittest

from agent import pipeline, sources as S
from agent.adapters import treasury as TSY
from agent.common.fetch import FetchResult
from agent.snapshots import SnapshotStore
from tests.helpers import FakeFetcher, TEST_ASSUMPTIONS, TempBase, fixture_mapping


class PipelineFailures(unittest.TestCase):
    def test_price_and_rates_unavailable(self):
        with TempBase() as d:
            m = fixture_mapping()
            m[S.yahoo_chart_url("TST")] = FetchResult("u", "http_error", 401, b'{"error":"x"}', "HTTP 401", 1, 1)
            m.pop(TSY.url(2025))
            ids = pipeline.fetch_inputs(d, "TST", "1", "2025-06-01", fetcher=FakeFetcher(m))
            self.assertTrue(ids["rates"].startswith("FAILED"))
            b = pipeline.analyze(d, "TST", "1", "2025-06-01", TEST_ASSUMPTIONS, ids)
            self.assertIsNone(b["price"])
            self.assertEqual(b["valuation"]["scenarios"], {})
            self.assertTrue(b["valuation"]["null_reasons"])
            items = {n["item"] for n in b["nulls"]}
            self.assertEqual(items, {"price", "risk_free"})
            st = SnapshotStore(d)
            self.assertTrue(st.verify().ok)
            failed = [e for e in st.entries() if e["status"] != "ok"]
            self.assertTrue(all(e["error"] for e in failed))

    def test_no_companyfacts_is_fatal(self):
        with TempBase() as d:
            m = fixture_mapping()
            m.pop(S.sec_companyfacts_url(1))
            pipeline.fetch_inputs(d, "TST", "1", "2025-06-01", fetcher=FakeFetcher(m))
            with self.assertRaises(RuntimeError):
                pipeline.analyze(d, "TST", "1", "2025-06-01", TEST_ASSUMPTIONS)

    def test_snapshot_tamper_detected_on_load(self):
        with TempBase() as d:
            pipeline.fetch_inputs(d, "TST", "1", "2025-06-01", fetcher=FakeFetcher(fixture_mapping()))
            st = SnapshotStore(d)
            e = st.latest_ok("sec_companyfacts:CIK0000000001")
            import gzip
            (d / e["path"]).write_bytes(gzip.compress(b'{"tampered": true}'))
            from agent.snapshots import SnapshotError
            with self.assertRaises(SnapshotError):
                st.load_bytes(e)


if __name__ == "__main__":
    unittest.main()
