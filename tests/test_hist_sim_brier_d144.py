"""D-144: PIT recalibration strategies, base-rate standing rule, model-only volatility questions."""
import json
import math
import random
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from historical_sim import advanced, backtest, inject_role_expertise, vol_questions  # noqa: E402
from agent.debate.role_rules import ROLES, rules_for  # noqa: E402
import test_hist_sim_backtest as T  # noqa: E402

REC = {"day": "2005-01-10", "pre": 0.45, "post": 0.53, "weight": 0.001, "dd": 0.0}


def _state(n, y, last="2005-01-07", bins=None):
    rs = backtest.recal_blank()
    rs.update({"n": n, "y": y, "last_settle": last})
    if bins:
        rs["bins"] = bins
    return rs


class Recal(unittest.TestCase):
    def test_no_recal_state_keeps_d143_menu(self):
        s = backtest.strategies(REC)
        self.assertNotIn("ACTUAL_RECAL", s)
        self.assertNotIn("BASE_M0_RECAL", s)

    def test_identity_before_min_n(self):
        s = backtest.strategies(REC, _state(backtest.RECAL_MIN_N - 1, 20))
        self.assertEqual(s["ACTUAL_RECAL"][0], 0.53)
        self.assertEqual(s["BASE_M0_RECAL"][0], 0.45)

    def test_fitted_map_is_shrunk_bin_frequency(self):
        b = backtest._bin(0.53)
        rs = _state(100, 40, bins={"ACTUAL": {b: [20, 18]}, "BASE_M0": {}})
        c = 41 / 102
        q, fitted = backtest.recal_p(rs, "ACTUAL", 0.53, "2005-01-10")
        self.assertTrue(fitted)
        self.assertAlmostEqual(q, (18 + backtest.RECAL_PRIOR * c) / (20 + backtest.RECAL_PRIOR))
        q0, _ = backtest.recal_p(rs, "BASE_M0", 0.45, "2005-01-10")  # empty bin -> base rate
        self.assertAlmostEqual(q0, c)

    def test_pit_guard_outcome_settled_after_made_day(self):
        rs = _state(100, 40, last="2005-01-11")
        self.assertEqual(backtest.recal_p(rs, "ACTUAL", 0.53, "2005-01-10"), (0.53, False))
        self.assertEqual(backtest.recal_p(rs, "ACTUAL", 0.53, None), (0.53, False))

    def test_own_outcome_not_used_and_folded_after(self):
        res = []
        for up in (True, False):
            recal = {"ust10y": _state(60, 30)}
            bt = backtest.score_pending(dict(REC), up, 0.01, recal=recal, series="ust10y", settle_day="2005-01-11")
            res.append(bt["strategies"]["ACTUAL_RECAL"]["p"])
            self.assertEqual(recal["ust10y"]["n"], 61)
            self.assertEqual(recal["ust10y"]["last_settle"], "2005-01-11")
        self.assertEqual(res[0], res[1])

    def test_rsk_sizing_and_leakage_tags(self):
        s = backtest.strategies(REC, _state(100, 70))
        q = s["ACTUAL_RECAL"][0]
        self.assertAlmostEqual(s["ACTUAL_RECAL"][1], backtest._rsk(q, 0.0))
        self.assertIn("BASE_M0_RECAL", backtest.LEAKAGE_FREE)
        self.assertNotIn("ACTUAL_RECAL", backtest.LEAKAGE_FREE)

    def test_promotion_gate(self):
        self.assertFalse(backtest.promotion_gate({})["promotable"])
        sm = {"ALL": {"ACTUAL_RECAL": {"n": 40, "t_brier": -2.5, "d_brier_vs_actual": -0.001, "brier_verdict": "better"}}}
        self.assertTrue(backtest.promotion_gate(sm)["promotable"])
        sm["ALL"]["ACTUAL_RECAL"]["brier_verdict"] = "not_demonstrated"
        self.assertFalse(backtest.promotion_gate(sm)["promotable"])

    def test_climatology_block(self):
        self.assertIsNone(backtest.climatology_block({}, "2005-01-10"))
        self.assertIsNone(backtest.climatology_block({"x": _state(5, 3)}, "2005-01-10"))
        rs = backtest.recal_blank()
        for i in range(80):
            backtest.recal_update(rs, {"ACTUAL": 0.5}, i % 4 != 0, "2005-01-01")
        blk = backtest.climatology_block({"ust10y": rs}, "2005-01-10")
        self.assertEqual(blk["id"], "bt:climatology")
        row = blk["series"]["ust10y"]
        self.assertAlmostEqual(row["base_rate_up"], round(61 / 82, 4))
        self.assertEqual(row["n_check"], 80 - backtest.RECAL_MIN_N)


class RunnerParity(unittest.TestCase):
    """Inline RECAL rows (with maps re-seeded from lessons at restart) equal the offline recompute."""

    def test_inline_equals_offline_with_seed(self):
        c = T.corpus_fx_moves()
        saved = advanced.OUT, advanced.load_corpus, advanced.ADV_START, backtest.RECAL_MIN_N
        try:
            advanced.load_corpus = lambda: c
            advanced.ADV_START = date(2005, 8, 1)
            backtest.RECAL_MIN_N = 5
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "rule"
                advanced.run(date(2005, 8, 31), out_dir=out)
                st = json.loads((out / "state.json").read_text())
                self.assertIn("recal", st["agg"])
                del st["agg"]["recal"]  # a tree checkpointed before D-144
                (out / "state.json").write_text(json.dumps(st))
                advanced.run(date(2005, 9, 30), out_dir=out)
                lines = [json.loads(l) for l in (out / "lessons.jsonl").read_text().splitlines() if l.strip()]
                inline = {(s["made_day"], s["series"]): s["backtest"]["strategies"]
                          for r in lines if r.get("record_type") == "day" for s in r["settled"]
                          if s["status"] == "scored" and "backtest" in s and "ACTUAL_RECAL" in s["backtest"]["strategies"]}
                res = backtest.recompute(out)
                self.assertTrue(inline)
                fitted = 0
                for row in res["rows"]:
                    k = (row["made_day"], row["series"])
                    if k in inline:
                        for name in ("ACTUAL_RECAL", "BASE_M0_RECAL"):
                            self.assertAlmostEqual(inline[k][name]["p"], row["backtest"]["strategies"][name]["p"], places=6)
                        fitted += inline[k]["ACTUAL_RECAL"]["p"] != inline[k]["ACTUAL"]["p"]
                self.assertGreater(fitted, 0)
                st = json.loads((out / "state.json").read_text())
                self.assertEqual(st["agg"]["recal"], json.loads(json.dumps(res["recal"])))
                seed = backtest.recal_seed(out, "2005-08-31")
                self.assertLess(sum(v["n"] for v in seed.values()), sum(v["n"] for v in res["recal"].values()))
        finally:
            advanced.OUT, advanced.load_corpus, advanced.ADV_START, backtest.RECAL_MIN_N = saved

    def test_host_packet_carries_climatology(self):
        saved = backtest.RECAL_MIN_N
        backtest.RECAL_MIN_N = 5
        try:
            with tempfile.TemporaryDirectory() as td:
                out, _ = T.Inline._run(None, td, host=True)
                reqs = [json.loads(p.read_text()) for p in (out / "host_queue" / "requests").glob("*.json")]
                with_c = [r for r in reqs if "climatology" in r["packet"]]
                self.assertTrue(with_c)
                for r in with_c:
                    self.assertIn("bt:climatology", r["packet"]["evidence_ids"])
                    self.assertLess(r["packet"]["climatology"]["through"], r["packet"]["day"])
                rules = (out / "host_queue" / "STANDING_RULES.md").read_text()
                self.assertIn("Base rate (D-144)", rules)
        finally:
            backtest.RECAL_MIN_N = saved


class BaseRateRule(unittest.TestCase):
    def test_every_role_carries_the_rule(self):
        for r in ROLES:
            txt = rules_for(r)
            self.assertIn("Base rate (D-144)", txt)
            self.assertIn("not 0.5", txt)
        self.assertIn("base rate", rules_for("JUI").splitlines()[-1])
        self.assertIn("bt:climatology", rules_for("QNT").splitlines()[-1])

    def test_standing_rules_role_lines_single_line(self):
        with tempfile.TemporaryDirectory() as td:
            txt = advanced.write_standing_rules(Path(td)).read_text()
            for r in ROLES:
                self.assertEqual(sum(1 for l in txt.splitlines() if l.startswith(f"- {r}: ")), 1)
            self.assertIn("Base rate (D-144)", txt)

    def test_inject_section(self):
        doc = {"climatology": {"through": "2006-01-20", "series": {"ust10y": {"n": 1400, "base_rate_up": 0.465}}}}
        for r in ROLES:
            sec = inject_role_expertise.base_rate_section(r, doc)
            self.assertIn("## Base rate (D-144)", sec)
            self.assertIn("ust10y 0.465 (n=1400)", sec)
        self.assertNotIn("Tool-printed", inject_role_expertise.base_rate_section("JUI", None))
        self.assertIn("ACTUAL_RECAL", inject_role_expertise.BACKTEST_FOCUS["JUI"])


class VolQuestions(unittest.TestCase):
    @staticmethod
    def _series(n=900, seed=7):
        rnd = random.Random(seed)
        v, sd, pts = 4.0, 0.03, []
        for i in range(n):
            sd = 0.03 if (i // 60) % 2 else 0.09  # volatility regimes: clustering the model can learn
            v += rnd.gauss(0, sd)
            pts.append((f"{2000 + i // 250}-{1 + (i % 250) // 21:02d}-{1 + i % 21:02d}", v))
        return pts

    def test_pit_forecast_ignores_future_labels(self):
        rows = vol_questions.rows(vol_questions.changes(self._series(), "diff"))
        fc = vol_questions.forecast(rows)
        k = len(rows) // 2
        rows2 = [dict(r) for r in rows]
        for r in rows2[k:]:
            r["y"] = 1 - r["y"]
        fc2 = vol_questions.forecast(rows2)
        for a, b in zip(fc[:k + 1], fc2[:k + 1]):  # row k is forecast before its own label is used
            self.assertEqual(a["p"], b["p"])
            self.assertEqual(a["clim"], b["clim"])
        self.assertNotEqual(fc[k + 1]["p"], fc2[k + 1]["p"])

    def test_threshold_uses_past_changes_only(self):
        ch = vol_questions.changes(self._series(), "diff")
        rows = vol_questions.rows(ch)
        ch2 = ch[:vol_questions.WARMUP + 1] + [(o, x * 100) for o, x in ch[vol_questions.WARMUP + 1:]]
        self.assertEqual(rows[0]["threshold"], vol_questions.rows(ch2)[0]["threshold"])
        self.assertEqual(rows[0]["x"], vol_questions.rows(ch2)[0]["x"])

    def test_score_reports_bss_and_respects_clock(self):
        fc = vol_questions.forecast(vol_questions.rows(vol_questions.changes(self._series(), "diff")))
        hi = fc[len(fc) // 2]["settle"]
        sc = vol_questions.score(fc, fc[0]["made"], hi)
        self.assertLessEqual(sc["last"], hi)
        self.assertGreater(sc["n"], 30)
        self.assertAlmostEqual(sc["bss_vs_pit_climatology"], round(1 - sc["brier"] / sc["brier_pit_climatology"], 4), places=3)
        self.assertIn(sc["verdict_vs_climatology"], ("better", "worse", "not_demonstrated"))
        full = vol_questions.score(fc, fc[0]["made"], None)
        self.assertGreater(full["bss_vs_pit_climatology"], 0)  # regimes are learnable

    def test_logret_and_cli_write(self):
        self.assertAlmostEqual(vol_questions.changes([("a", 1.0), ("b", math.e)], "logret")[0][1], 1.0)
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "cache"
            (cache / "agg").mkdir(parents=True)
            pts = [{"obs": o, "value": v} for o, v in self._series()]
            (cache / "agg" / "ust_10y.json").write_text(json.dumps(pts))
            (cache / "agg" / "eurusd.json").write_text(json.dumps([{"obs": p["obs"], "value": 1 + p["value"] / 10} for p in pts]))
            root = Path(td) / "tree"
            root.mkdir()
            rc = vol_questions.main(["--root", str(root), "--cache", str(cache), "--from", "2000-01-01",
                                     "--through", "2003-12-31", "--write"])
            self.assertEqual(rc, 0)
            doc = json.loads((root / "backtest" / "vol_questions.json").read_text())
            self.assertEqual(set(doc["questions"]), {"ust10y_vol", "eurusd_vol"})
            self.assertTrue((root / "backtest" / "VOL_QUESTIONS.md").exists())
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["backtest"])


if __name__ == "__main__":
    unittest.main()
