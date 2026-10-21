import unittest

from agent.studies import auctions as A, restatements as RS


def r(d, btc, term="2-Year"):
    return {"auction_date": d, "original_security_term": term, "bid_to_cover_ratio": str(btc), "inflation_index_security": "No",
            "floating_rate": "No", "reopening": "No"}


class T(unittest.TestCase):
    def test_trailing_mean_uses_only_earlier(self):
        rows = [r(f"2010-{m:02d}-01", 3.0) for m in range(1, 9)] + [r("2010-09-01", 2.0), r("2010-10-01", 3.5)]
        e = A.events(rows)
        self.assertEqual([x["weak"] for x in e], [True, False])

    def test_tips_excluded(self):
        rows = [dict(r(f"2010-{m:02d}-01", 3.0), inflation_index_security="Yes") for m in range(1, 11)]
        self.assertEqual(A.events(rows), [])

    def test_outcome_and_cluster(self):
        curve = {"2Yr": {f"2010-01-{d:02d}": 0.01 + d * 1e-4 for d in range(1, 29)}}
        self.assertAlmostEqual(A.outcome({"date": "2010-01-05", "tenor": "2Yr"}, curve), 5e-4)
        evs = [{"date": f"2010-{m:02d}-01", "weak": m % 2 == 0, "dy": (1e-3 if m % 2 == 0 else 0) + m * 1e-6} for m in range(1, 13)]
        b, t, G = A.cluster_diff(evs)
        self.assertGreater(b, 9e-4); self.assertEqual(G, 12)

    def test_rst_amended_before_origin_only(self):
        m3 = {}
        for c in range(100):
            for Y in range(2012, 2016):
                m3[(c, f"{Y}-03-01")] = (Y, 0.0, 0.5 if c < 50 else 0.1, "", None)
        am = {c: ["2011-01-01"] for c in range(50)} | {c: ["2030-01-01"] for c in range(50, 100)}
        out = RS.test(m3, am, years=range(2012, 2016))
        self.assertAlmostEqual(out["mean_diff"], 0.4)


if __name__ == "__main__":
    unittest.main()
