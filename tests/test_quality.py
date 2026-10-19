import copy
import unittest

from agent import facts as F, quality as Q
from tests import fixture_data as FD


def status(checks, cid):
    return next(c for c in checks if c["check_id"] == cid)["status"]


class QualityChecks(unittest.TestCase):
    def setUp(self):
        self.cf = FD.build_companyfacts()

    def run_q(self, cf, splits=([{"date": "2023-06-01", "ratio": 2.0}])):
        e = F.extract_annual(cf, "TST", "2025-12-31")
        F.apply_split_adjustment(e["facts"], splits, "test")
        return Q.run_checks(e, "TST", "2025-12-31")

    def test_clean_fixture_has_no_failures(self):
        c = self.run_q(self.cf)
        self.assertEqual([x["check_id"] for x in c if x["status"] == "fail"], [])
        self.assertEqual(status(c, "identity.gross_profit=revenue-cost"), "pass")
        self.assertEqual(status(c, "identity.assets=liabilities_and_equity"), "pass")
        self.assertEqual(status(c, "identity.term_debt=current+noncurrent"), "pass")
        self.assertEqual(status(c, "identity.eps_x_diluted_shares~net_income"), "pass")
        self.assertEqual(status(c, "splits.consistent_with_sec_restatements"), "pass")
        self.assertEqual(status(c, "continuity.core_concepts"), "warn")   # capex 2021 missing

    def test_broken_identity_detected(self):
        cf = copy.deepcopy(self.cf)
        for r in cf["facts"]["us-gaap"]["GrossProfit"]["units"]["USD"]:
            if r["end"] == "2024-12-31":
                r["val"] = 60.0
        self.assertEqual(status(self.run_q(cf), "identity.gross_profit=revenue-cost"), "fail")

    def test_sign_check(self):
        cf = copy.deepcopy(self.cf)
        for r in cf["facts"]["us-gaap"]["PaymentsToAcquirePropertyPlantAndEquipment"]["units"]["USD"]:
            r["val"] = -abs(r["val"])
        self.assertEqual(status(self.run_q(cf), "signs"), "fail")

    def test_conflicting_values_in_same_filing(self):
        cf = copy.deepcopy(self.cf)
        rows = cf["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
        dup = dict(rows[0]); dup["val"] = 999.0
        rows.append(dup)
        self.assertEqual(status(self.run_q(cf), "duplicates.conflicting_values_same_filing"), "fail")

    def test_wrong_split_table_detected(self):
        c = self.run_q(self.cf, splits=[{"date": "2023-06-01", "ratio": 3.0}])
        self.assertEqual(status(c, "splits.consistent_with_sec_restatements"), "fail")

    def test_gap_in_fiscal_years(self):
        cf = copy.deepcopy(self.cf)
        for tag in ("SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax"):
            cf["facts"]["us-gaap"][tag]["units"]["USD"] = [r for r in cf["facts"]["us-gaap"][tag]["units"]["USD"] if r["end"] != "2022-12-31"]
        self.assertEqual(status(self.run_q(cf), "continuity.fiscal_years"), "fail")


if __name__ == "__main__":
    unittest.main()
