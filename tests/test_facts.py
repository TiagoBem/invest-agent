import unittest

from agent import facts as F
from tests import fixture_data as FD


class FactExtraction(unittest.TestCase):
    def setUp(self):
        self.cf = FD.build_companyfacts()

    def ex(self, as_of="2025-12-31"):
        return F.extract_annual(self.cf, "TST", as_of)

    def test_fiscal_years_and_quarter_excluded(self):
        e = self.ex()
        self.assertEqual(e["fiscal_year_ends"], ["2021-12-31", "2022-12-31", "2023-12-31", "2024-12-31"])
        self.assertEqual(F.get(e["facts"], "TST", "revenue", "2024-12-31")["value"], 133.1)  # not the 35.0 quarter

    def test_tag_priority_and_conflict_recorded(self):
        e = self.ex()
        r21 = F.get(e["facts"], "TST", "revenue", "2021-12-31")
        r22 = F.get(e["facts"], "TST", "revenue", "2022-12-31")
        self.assertEqual(r21["tag"], "SalesRevenueNet")
        self.assertEqual(r22["tag"], "RevenueFromContractWithCustomerExcludingAssessedTax")
        self.assertEqual(r22["value"], 110.0)
        self.assertTrue(any(c["concept"] == "revenue" and c["period_end"] == "2022-12-31" for c in e["tag_conflicts"]))

    def test_comparatives_deduplicated(self):
        e = self.ex()
        ids = list(e["facts"])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(F.get(e["facts"], "TST", "revenue", "2022-12-31")["n_filings"], 2)

    def test_missing_is_explicit_not_filled(self):
        e = self.ex()
        self.assertIsNone(F.get(e["facts"], "TST", "capex", "2021-12-31"))
        self.assertIn({"concept": "capex", "period_end": "2021-12-31"},
                      [{k: m[k] for k in ("concept", "period_end")} for m in e["missing"]])

    def test_point_in_time_selection(self):
        before = self.ex("2024-12-31")   # K24 (restating FY2023) not yet filed
        after = self.ex("2025-12-31")
        self.assertEqual(before["fiscal_year_ends"][-1], "2023-12-31")
        self.assertEqual(F.get(before["facts"], "TST", "net_income", "2023-12-31")["value"], 18.15)
        a = F.get(after["facts"], "TST", "net_income", "2023-12-31")
        self.assertEqual(a["value"], 18.0)
        self.assertEqual(a["original_value"], 18.15)
        self.assertTrue(a["revised"])
        self.assertEqual(a["filed"], "2025-02-15")
        self.assertEqual(a["original_filed"], "2024-02-15")
        self.assertTrue(all(f["filed"] <= "2024-12-31" for f in before["facts"].values()))

    def test_split_adjustment(self):
        e = self.ex()
        F.apply_split_adjustment(e["facts"], [{"date": "2023-06-01", "ratio": 2.0}], "test")
        eps21 = F.get(e["facts"], "TST", "eps_diluted", "2021-12-31")   # filed pre-split
        self.assertEqual(eps21["split_factor"], 2.0)
        self.assertAlmostEqual(F.value(eps21), 0.75)
        eps22 = F.get(e["facts"], "TST", "eps_diluted", "2022-12-31")   # restated post-split in K23
        self.assertEqual(eps22["split_factor"], 1.0)
        self.assertAlmostEqual(F.value(eps22), 0.825)
        sh21 = F.get(e["facts"], "TST", "shares_outstanding", "2021-12-31")
        self.assertAlmostEqual(F.value(sh21), 20.0)

    def test_unknown_splits_marked(self):
        e = self.ex()
        F.apply_split_adjustment(e["facts"], None, "none")
        self.assertEqual(F.get(e["facts"], "TST", "eps_diluted", "2021-12-31")["split_status"], "unknown")

    def test_latest_instants_same_period(self):
        li = F.extract_latest_instants(self.cf, "TST", "2025-12-31", ["cash", "lt_debt_total", "short_term_borrowings"])
        self.assertEqual(li["period_end"], "2024-12-31")
        self.assertIn("short_term_borrowings", li["missing"])

    def test_no_data_raises(self):
        with self.assertRaises(F.ExtractionError):
            F.extract_annual({"facts": {}}, "X", "2025-01-01")


if __name__ == "__main__":
    unittest.main()
