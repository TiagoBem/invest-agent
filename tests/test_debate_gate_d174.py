import json
import tempfile
import unittest
from pathlib import Path

from agent.debate.node_contracts import validate
from agent.evaluation import debate_gate as G

CFG = dict(G.DEFAULT_CFG, n_boot=500)


def rows(n, gain, ctx="westworld_keyday", tt="keyday:eurusd"):
    out = []
    for i in range(n):
        y = i % 2
        b_s = 0.25 + (0.01 if i % 3 else 0.0)
        out.append({"context": ctx, "target_type": tt, "day": f"d{i}", "y": y, "b_scripted": b_s,
                    "b_debate": b_s - gain - (0.001 * (i % 5)), "b_base": 0.25})
    return out


class DebateGate(unittest.TestCase):
    def test_small_sample_routes_cheap_even_if_debate_looks_better(self):
        rep = G.evaluate(cfg=CFG, rows=rows(10, 0.02))
        c = rep["cells"]["westworld_keyday"]["keyday:eurusd"]
        self.assertEqual(c["verdict"], "not_demonstrated")
        r = G.route("westworld_keyday", "keyday:eurusd", report=rep, promoted=[], cfg=CFG)
        self.assertEqual(r["route"], "cheap_path")
        self.assertEqual(r["effective_route"], "cheap_path")  # keyday mode enforce
        self.assertEqual(validate("debate_gate_route/1", r), [])

    def test_demonstrated_gain_routes_full(self):
        rep = G.evaluate(cfg=CFG, rows=rows(40, 0.02))
        self.assertEqual(rep["cells"]["westworld_keyday"]["keyday:eurusd"]["verdict"], "debate_better")
        r = G.route("westworld_keyday", "keyday:eurusd", report=rep, promoted=[], cfg=CFG)
        self.assertEqual(r["route"], "full_debate")

    def test_worse_debate_detected(self):
        rep = G.evaluate(cfg=CFG, rows=rows(40, -0.02))
        self.assertEqual(rep["cells"]["westworld_keyday"]["keyday:eurusd"]["verdict"], "debate_worse")

    def test_promoted_direction_channel_routes_full_but_vol_does_not(self):
        rep = G.evaluate(cfg=CFG, rows=rows(5, 0.0))
        r = G.route("westworld_keyday", "keyday:eurusd", report=rep, promoted=["eurusd_vol_5d"], cfg=CFG)
        self.assertEqual(r["route"], "cheap_path")
        r = G.route("westworld_keyday", "keyday:eurusd", report=rep, promoted=["eurusd_dir_5d"], cfg=CFG)
        self.assertEqual(r["route"], "full_debate")

    def test_live_is_shadow(self):
        rep = G.evaluate(cfg=CFG, rows=rows(5, 0.0, ctx="live", tt="live:thesis"))
        r = G.route("live", "live:thesis", report=rep, promoted=[], cfg=CFG)
        self.assertEqual(r["route"], "cheap_path")
        self.assertEqual(r["mode"], "shadow")
        self.assertEqual(r["effective_route"], "full_debate")

    def test_contexts_not_pooled_for_routing(self):
        rep = G.evaluate(cfg=CFG, rows=rows(40, 0.02, ctx="live", tt="live:thesis") + rows(5, 0.0))
        r = G.route("westworld_keyday", "keyday:eurusd", report=rep, promoted=[], cfg=CFG)
        self.assertEqual(r["route"], "cheap_path")

    def test_live_rows_pair_pre_and_post(self):
        from agent.evaluation import bot_board as B
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            B.append(base, [
                {"kind": "forecast", "fid": "live:T1:pre", "context": "live", "bot": "QNT", "family": "thesis_pre",
                 "p": 0.6, "ref_p": 0.5, "date": "2026-11-02"},
                {"kind": "forecast", "fid": "live:T1:post", "context": "live", "bot": "QNT", "family": "thesis_post",
                 "p": 0.55, "ref_p": 0.5, "date": "2026-11-02"},
                {"kind": "settle", "fid": "live:T1:post", "context": "live", "bot": "QNT", "family": "thesis_post",
                 "y": 0}])
            rs = G.live_rows(base)
            self.assertEqual(len(rs), 1)
            self.assertAlmostEqual(rs[0]["b_debate"], 0.3025)
            self.assertAlmostEqual(rs[0]["b_scripted"], 0.36)
            self.assertAlmostEqual(rs[0]["b_base"], 0.25)

    def test_cli_route_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "config").mkdir()
            (Path(d) / "config" / "debate_gate.json").write_text(json.dumps({"n_boot": 200}))
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                rc = G.main(["--base-dir", d, "route", "--context", "live", "--target-type", "live:thesis",
                             "--promoted"])
            self.assertEqual(rc, G.EXIT_CHEAP)


if __name__ == "__main__":
    unittest.main()
