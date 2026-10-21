import unittest

from agent.studies import interval_flag as IF, nt_filings as NT


class T(unittest.TestCase):
    def test_interval_score(self):
        self.assertAlmostEqual(IF.iscore(0.0, -1, 1), 2.0)
        self.assertAlmostEqual(IF.iscore(2.0, -1, 1), 2.0 + 10 * 1.0)

    def test_flag_strictly_before(self):
        am = {1: ["2015-03-01"]}
        self.assertFalse(IF.flagged(am, 1, "2015-03-01"))
        self.assertTrue(IF.flagged(am, 1, "2015-03-02"))

    def test_group_quantiles_help_heteroskedastic(self):
        import random
        rng = random.Random(3)
        m3, am = {}, {}
        for c in range(1500):
            wide = c < 300
            if wide:
                am[c] = ["2000-01-01"]
            for Y in range(2009, 2016):
                e = rng.gauss(0, 1.0 if wide else 0.2)
                m3[(c, f"{Y}-03-01")] = (Y, e, 0.0, f"{Y + 1}-03-01", None)
        s = IF.score(IF.f1_cases(m3, am, years=range(2012, 2016)))
        self.assertLess(s["score_treat"], s["score_base"])
        self.assertGreater(s["cov_flag_treat"], s["cov_flag_base"])

    def test_nt_window(self):
        nt = {1: ["2014-06-01"]}
        self.assertTrue(NT.nt_before(nt, 1, "2015-03-01"))
        self.assertFalse(NT.nt_before(nt, 1, "2015-07-01"))
        self.assertFalse(NT.nt_before(nt, 1, "2014-06-01"))


if __name__ == "__main__":
    unittest.main()
