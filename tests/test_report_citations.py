import unittest

from agent import citations, pipeline, report
from agent.cli import provenance_urls
from agent.snapshots import SnapshotStore
from tests.helpers import TempBase, build_fixture_bundle


class ReportCitations(unittest.TestCase):
    def test_fixture_report_passes_lint_and_provenance(self):
        with TempBase() as d:
            b = build_fixture_bundle(d)
            md, refs = report.render(b, "ANL:TST:fundamental:v1", "2025-06-01T12:00:00+01:00")
            self.assertEqual(citations.lint(md, refs), [])
            self.assertEqual(citations.urls_in(md) - provenance_urls(b, d), set())
            # every reference resolves to an object in the bundle
            for lab, e in refs.items():
                if e["kind"] == "fact":
                    self.assertIn(e["id"], b["facts"])
                elif e["kind"] == "metric":
                    self.assertIn(e["id"], b["metrics"])
                if e["snapshot_id"]:
                    SnapshotStore(d).get(e["snapshot_id"])   # raises if unknown
            for phrase in ("Not investment advice", "Confidence: low", "unvalidated_source", "Analyst inference"):
                self.assertIn(phrase, md)

    def test_lint_catches_uncited_number_and_unknown_ref(self):
        refs = {"[F1]": {}}
        self.assertEqual(citations.lint("Revenue 10.5 [F1] in FY2024 on 2024-12-31, 3y CAGR.", refs), [])
        self.assertTrue(citations.lint("Revenue 10.5 grew", refs))
        self.assertTrue(citations.lint("Revenue 10.5 and 11.0 [F1]", refs))     # first number uncited
        self.assertTrue(citations.lint("Revenue 10.5 [F9]", refs))              # unknown ref
        self.assertEqual(citations.lint("code `x = 42` and https://a.b/c?id=7", refs), [])

    def test_lint_flags_injected_number_in_real_report(self):
        with TempBase() as d:
            b = build_fixture_bundle(d)
            md, refs = report.render(b, "ANL:TST:fundamental:v1", "2025-06-01T12:00:00+01:00")
            bad = md.replace("## 12. Conclusion", "## 12. Conclusion\n\nRevenue will reach 999 next year.")
            self.assertTrue(any("999" in p for p in citations.lint(bad, refs)))

    def test_url_not_in_provenance_detected(self):
        with TempBase() as d:
            b = build_fixture_bundle(d)
            self.assertIn("https://evil.example/x", citations.urls_in("see https://evil.example/x") - provenance_urls(b, d))


class Reproducibility(unittest.TestCase):
    def test_same_snapshots_same_core_hash(self):
        with TempBase() as d:
            b1 = build_fixture_bundle(d)
            from tests.helpers import TEST_ASSUMPTIONS
            b2 = pipeline.analyze(d, "TST", "1", "2025-06-01", TEST_ASSUMPTIONS)
            self.assertEqual(pipeline.bundle_core_hash(b1), pipeline.bundle_core_hash(b2))

    def test_price_is_point_in_time(self):
        with TempBase() as d:
            b = build_fixture_bundle(d, as_of="2025-06-01", price=30.0)
            # regularMarketPrice (30) is dated 2025-06-02, after as_of -> last close on/before as_of is used
            self.assertEqual((b["price"]["price"], b["price"]["price_date"]), (20.0, "2025-02-14"))
            self.assertTrue(b["price"]["unvalidated_source"])
            self.assertEqual(b["price"]["cross_check_status"], "no_independent_source_available")


if __name__ == "__main__":
    unittest.main()
