import unittest

from agent.studies import fundamental_v2 as V


class T(unittest.TestCase):
    def test_intervals_use_only_past_outcomes(self):
        F = []
        for Y in range(2009, 2016):
            for i in range(400):
                F.append({"Y": Y, "cik": i, "origin": f"{Y}-03-01", "of": f"{Y + 1}-03-01", "y": (0.5 if Y == 2014 else 0.0) + (i % 10) / 100,
                          "m3": 0.0, "v2": 0.0, "q3": (-0.01, 0.01), "flag": i < 40, "nt": False, "size": float(i), "beta_nt": None})
        I = V.intervals(F)
        y2014 = [f for f in I if f["Y"] == 2014]
        self.assertTrue(y2014)
        self.assertLess(max(f["hi_c"] for f in y2014), 0.2)      # the 2014 shock cannot leak into 2014 intervals
        c = V.calib(I)
        self.assertGreater(c["cov_cond"], c["cov_base"])


if __name__ == "__main__":
    unittest.main()
