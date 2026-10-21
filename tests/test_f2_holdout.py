import unittest

from agent.studies import f2_holdout as H


def F(n, q_ratio):
    out = []
    for i in range(n):
        for k, (d, r) in enumerate(q_ratio):
            out.append({"cik": i, "origin": d, "y": 1.0, "f": {"SRW": 0.0, "OLS": 1.0 - r}, "lo": {"SRW": -1, "OLS": 0}, "hi": {"SRW": 1, "OLS": 2}})
    return out


class T(unittest.TestCase):
    def test_window(self):
        r = {"origin": "2024-10-01", "outcome_filed": "2026-09-30", "g1": 0.1}
        self.assertTrue(H.in_holdout(r))
        self.assertFalse(H.in_holdout(dict(r, origin="2024-09-30")))
        self.assertFalse(H.in_holdout(dict(r, outcome_filed="2026-10-01")))
        self.assertFalse(H.in_holdout(dict(r, g1=None)))

    def test_pass_rule(self):
        qs = [(d, 0.6) for d in ("2024-11-01", "2025-02-01", "2025-05-01", "2025-08-01", "2025-11-01", "2026-02-01", "2026-05-01")]
        s = H.summary(F(600, qs), "OLS"); ok, need = H.passes(s)
        self.assertTrue(ok); self.assertEqual(need, 6)
        bad = qs[:4] + [(d, 1.2) for d, _ in qs[4:]]
        self.assertFalse(H.passes(H.summary(F(600, bad), "OLS"))[0])

    def test_quarter(self):
        self.assertEqual(H.quarter("2025-12-31"), "2025Q4")


if __name__ == "__main__":
    unittest.main()
