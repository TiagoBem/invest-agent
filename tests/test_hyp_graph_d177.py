import random
import tempfile
import unittest
from pathlib import Path

from agent.debate.node_contracts import validate
from agent.hypotheses import graph as G


def series(mu, n=120, seed=0):
    r = random.Random(seed)
    return [mu + r.gauss(0, 0.01) for _ in range(n)]


def cand(cid, mu, seed, sources=("iex_hist",), data_max="2026-10-01", holdout=False, claimed=None):
    def ev():
        return {"d": series(mu, seed=seed), "sources": list(sources), "data_max_date": data_max,
                "cutoff": "2026-10-31", "holdout_touched": holdout, "stat_claimed": claimed}
    return G.Candidate(cid, "equity", {"mu": mu, "seed": seed, "src": list(sources)}, ev)


class Graph(unittest.TestCase):
    def test_requires_preregistration(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                G.run(Path(d), lambda r, s: [cand("h1", 0.01, 1)] if r == 1 else [])

    def test_changed_spec_refused(self):
        with tempfile.TemporaryDirectory() as d:
            G.register(Path(d), [cand("h1", 0.01, 1)])
            with self.assertRaises(ValueError):
                G.register(Path(d), [cand("h1", 0.02, 1)])

    def test_full_loop_prunes_verifies_and_stops(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            r1 = [cand("good", 0.01, 1), cand("dup", 0.01, 1), cand("noise", 0.0, 2),
                  cand("leak", 0.01, 3, data_max="2026-11-15"), cand("fred", 0.01, 4, sources=("fred",)),
                  cand("liar", 0.01, 5, claimed={"t": 99.0})]
            r2 = [cand("good2", 0.008, 7)]
            G.register(base, r1 + r2)
            prop = {1: r1, 2: r2}
            out = G.run(base, lambda r, s: prop.get(r, []), cfg={"rw_boot": 200})
            self.assertEqual(validate("hyp_graph_run/1", out), [])
            rd1 = out["rounds"][0]
            self.assertIn("near-duplicate", rd1["dropped"]["dup"])
            self.assertIn("noise", rd1["dropped"])
            self.assertEqual(rd1["verdicts"]["leak"]["verdict"], "fail")  # lookahead = hard veto despite 2/3
            self.assertFalse(rd1["verdicts"]["leak"]["current"])
            self.assertEqual(rd1["verdicts"]["fred"]["verdict"], "fail")  # licence = hard veto
            self.assertFalse(rd1["verdicts"]["liar"]["correct"])
            self.assertIn("good", out["verified"])
            self.assertEqual(out["stop_reason"], "no_new_proposals")
            self.assertIn("good2", out["verified"])
            self.assertEqual(out["tried_total"], 7)
            # second run: earlier trials count in the multiple-testing total
            G.register(base, [cand("late", 0.01, 9)])
            out2 = G.run(base, lambda r, s: [cand("late", 0.01, 9)] if r == 1 else [], cfg={"rw_boot": 200})
            self.assertEqual(out2["multiple_testing"]["tried_total"], 8)

    def test_hard_cap(self):
        with tempfile.TemporaryDirectory() as d:
            cs = [cand(f"h{i}", 0.01, 100 + i) for i in range(10)]
            G.register(Path(d), cs)
            out = G.run(Path(d), lambda r, s: cs, cfg={"max_trials": 4, "rw_boot": 100})
            self.assertEqual(out["tried_this_run"], 4)
            self.assertEqual(out["stop_reason"], "max_trials")

    def test_verifier_contract(self):
        n = G.node_of(cand("x", 0.01, 1), 1, {"x": {"registered_utc": "2000-01-01T00:00:00+00:00"}})
        v = G.verify(n, "2099-01-01T00:00:00+00:00")
        self.assertEqual(validate("verifier_verdict/1", v), [])
        self.assertEqual(v["verdict"], "pass")

    def test_holm(self):
        adj = G.holm({"a": 0.01, "b": 0.04}, total=10)
        self.assertAlmostEqual(adj["a"], 0.1)
        self.assertAlmostEqual(adj["b"], 0.36)



class GraphPatience(unittest.TestCase):
    def test_two_quiet_rounds_stop(self):
        with tempfile.TemporaryDirectory() as d:
            cs = {r: [cand(f"n{r}", 0.0, 50 + r)] for r in range(1, 6)}
            G.register(Path(d), [c for v in cs.values() for c in v])
            out = G.run(Path(d), lambda r, s: cs.get(r, []), cfg={"rw_boot": 100})
            self.assertEqual(out["stop_reason"], "2_rounds_without_new_survivor")
            self.assertEqual(len(out["rounds"]), 2)


if __name__ == "__main__":
    unittest.main()
