import json
import math
import random
import tempfile
import unittest
from pathlib import Path

from agent.hypotheses import catalogue_har_vol as P
from agent.hypotheses import graph as G
from agent.studies import har_vol as H
from scripts.historical_sim import brier_levers as bl


def _walk_pts(n=900, seed=3, logret=False):
    r = random.Random(seed)
    v, x, s = [], 1.2 if logret else 3.0, 0.01
    out = []
    for i in range(n):
        s = max(0.002, 0.95 * s + 0.05 * 0.01 + 0.002 * r.gauss(0, 1))
        x = x * math.exp(s * r.gauss(0, 1)) if logret else x + s * 5 * r.gauss(0, 1)
        d = bl.add_weekdays("2001-01-01", i)
        out.append((d, x))
    return out


class HarVol(unittest.TestCase):
    def test_prod_rows_equal_production_vol5(self):
        for logret in (False, True):
            pts = _walk_pts(logret=logret)
            prod, har = H.build_rows(pts, logret, 5, [])
            ref = bl.series_questions("s", pts, logret)["s_vol_5d"]
            self.assertEqual(len(prod), len(ref))
            for a, b in zip(prod, ref):
                self.assertEqual((a["made"], a["settle"], a["y"]), (b["made"], b["settle"], b["y"]))
                for u, w in zip(a["x"], b["x"]):
                    self.assertAlmostEqual(u, w, places=12)
            self.assertEqual([r["y"] for r in har], [r["y"] for r in prod])
            self.assertTrue(all(len(r["x"]) == 5 for r in har))

    def test_features_use_only_past(self):
        pts = _walk_pts()
        prod, har = H.build_rows(pts, False, 20, [])
        cut = har[200]["made"]
        trunc = [p for p in pts if p[0] <= bl.add_weekdays(cut, 25)]
        p2, h2 = H.build_rows(trunc, False, 20, [])
        i = [r["made"] for r in h2].index(cut)
        self.assertEqual(h2[i]["x"], har[200]["x"])
        self.assertEqual(p2[i]["x"], prod[200]["x"])

    def test_flag_window(self):
        pts = _walk_pts(n=500)
        made = pts[400][0]
        cal = [bl.add_weekdays(made, 3)]
        _, har = H.build_rows(pts, False, 5, cal)
        row = next(r for r in har if r["made"] == made)
        self.assertEqual(row["x"][4], 1.0)
        far = next(r for r in har if r["made"] == pts[380][0])
        self.assertEqual(far["x"][4], 0.0)

    def test_blocks_and_window(self):
        self.assertEqual(H.blocks([1, 1, 3, 3, 5], 2), [1, 3])

    def test_loader_drops_holdout(self):
        with tempfile.TemporaryDirectory() as d:
            agg = Path(d) / "agg"
            agg.mkdir()
            rows = [{"obs": "2024-09-30", "value": 1.0}, {"obs": "2024-10-01", "value": 2.0}]
            for f in ("ust_10y.json", "eurusd.json"):
                (agg / f).write_text(json.dumps(rows))
            (agg / "pit_ext.json").write_text(json.dumps({"series": {"ust2y": rows, "usdjpy": rows}}))
            (agg / "fomc_calendar.json").write_text(json.dumps({"scheduled": [{"decision": "2024-09-18"},
                                                                              {"decision": "2024-11-07"}]}))
            (agg / "cle_nowcast.json").write_text(json.dumps({"rows": [{"release": "2024-09-11"},
                                                                       {"release": "2024-10-10"}]}))
            c = H.load(Path(d))
            self.assertEqual(c["data_max_date"], "2024-09-30")
            self.assertEqual(c["calendar"], ["2024-09-11", "2024-09-18"])
            for k in P.SERIES:
                self.assertTrue(all(o <= P.CUTOFF for o, _ in c[k]))

    def test_registration_digests_stable(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(H.register(Path(d)), len(P.TRIALS))
            self.assertEqual(H.register(Path(d)), 0)
            reg = G._read(Path(d) / G.LEDGER_DIR / "registry.jsonl")
            self.assertEqual({r["id"] for r in reg}, {P.trial_id(s, h) for s, h in P.TRIALS})

    def test_repo_registry_matches_plan(self):
        p = Path(__file__).resolve().parents[1] / G.LEDGER_DIR / "registry.jsonl"
        if not p.exists():
            self.skipTest("registry not present")
        reg = {r["id"]: r for r in G._read(p)}
        for c in H.candidates({}, {"data_max_date": P.CUTOFF}):
            self.assertIn(c.id, reg)
            self.assertEqual(reg[c.id]["digest"], c.digest())

    def test_gates_synthetic(self):
        res = {}
        for s, h in P.TRIALS:
            w = {"n": 100, "n_blocks": 40, "bss_har_vs_prod": 0.01, "block_hac_t": 3.0}
            res[(s, h)] = {"recent": w, "full": {"bss_har_vs_prod": -0.001}}
        tid = P.trial_id("ust10y", 5)
        run = {"multiple_testing": {"tried_total": 10, "holm_adj_over_total": {tid: 0.01}}, "verified": [tid]}
        g = H.gates(res, run)
        self.assertEqual(g[tid]["outcome"], "NOT SUPPORTED")  # G6 fails (full window sign flip)
        self.assertFalse(g[tid]["gates"]["G6"])
        res[("ust10y", 5)]["full"]["bss_har_vs_prod"] = 0.002
        self.assertEqual(H.gates(res, run)[tid]["outcome"], "PROMOTE-ELIGIBLE")


if __name__ == "__main__":
    unittest.main()
