import random
import unittest

from agent.studies import factor_timing as FT


def synth(n_f=30, months=None, edge=False, seed=1):
    rng = random.Random(seed)
    months = months or FT.months_between("2000-01", "2012-12")
    fac = {f"f{i}": {} for i in range(n_f)}
    mu = {f: rng.gauss(0, 0.002) for f in fac}
    for m in months:
        for f in fac:
            # persistent factor means => momentum has an edge when edge=True
            fac[f][m] = (mu[f] * (8 if edge else 0)) + rng.gauss(0, 0.02)
    mkt = {m: rng.gauss(0.005, 0.04) for m in months}
    return fac, mkt


class T(unittest.TestCase):
    def test_panel_pit_and_shapes(self):
        fac, mkt = synth()
        P = FT.panel(fac, mkt, "2000-01", "2012-12")
        self.assertEqual(P[0]["m"], "2004-12")              # 60 months of history needed
        for d in P:
            self.assertLess(d["m"], d["next"])
            self.assertEqual(len(d["X"][0]), 7)

    def test_momentum_finds_planted_edge_and_ridge_gbm_run(self):
        fac, mkt = synth(edge=True)
        P = FT.panel(fac, mkt, "2000-01", "2012-12")
        fits = {(m, y): FT.fit_year((P, y, m)) for m in ("RIDGE",) for y in (2010, 2011, 2012)}
        sc = FT.scores(P, "2010-01", "2012-12", fits)
        bt = FT.backtest(P, sc["MOM"], 0.2)
        self.assertGreater(sum(x["active"] for x in bt), 0)
        self.assertEqual(len(sc["RIDGE"]), len(sc["MOM"]))
        rows = FT.training_rows(P, "2010-01")
        self.assertTrue(rows)
        g = FT.gbm_fit(rows, n_trees=5, min_leaf=20)
        self.assertEqual(len(g["trees"]), 5)

    def test_training_excludes_future_targets(self):
        fac, mkt = synth()
        P = FT.panel(fac, mkt, "2000-01", "2012-12")
        n_all = len(FT.training_rows(P, "2011-01"))
        n_cut = sum(len(d["names"]) for d in P if d["next"] < "2011-01")
        self.assertEqual(n_all, n_cut)

    def test_costs(self):
        fac, mkt = synth()
        P = FT.panel(fac, mkt, "2000-01", "2012-12")
        sc = {d["m"]: list(range(len(d["names"]))) for d in P}
        a = FT.backtest(P, sc, 0.2, switch_bp=0)
        b = FT.backtest(P, sc, 0.2, switch_bp=100)
        self.assertLessEqual(sum(x["net"] for x in b), sum(x["net"] for x in a))
        self.assertAlmostEqual(FT._solve([[2, 0], [0, 4]], [2, 8])[1], 2.0)


if __name__ == "__main__":
    unittest.main()
