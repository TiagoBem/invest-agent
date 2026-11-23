import json
import tempfile
import unittest
from pathlib import Path

from agent.evaluation import vol20d_questions as V
from agent.hypotheses import catalogue_vol20d as P
from agent.hypotheses import graph as G
from agent.studies import har_vol as H
from agent.studies import vol20d_live as S
from scripts.historical_sim import brier_levers as bl
from tests.test_har_vol_e1 import _walk_pts


class Vol20dRows(unittest.TestCase):
    def test_closed_rows_equal_e1_prod_arm(self):
        for logret in (False, True):
            pts = _walk_pts(logret=logret)
            ref, _ = H.build_rows(pts, logret, 20, [])
            got = V.rows(pts, logret, 20)
            self.assertEqual(len(got), len(ref))
            for a, b in zip(got, ref):
                self.assertEqual((a["made"], a["settle"], a["y"]), (b["made"], b["settle"], b["y"]))
                for u, w in zip(a["x"], b["x"]):
                    self.assertAlmostEqual(u, w, places=12)

    def test_open_tail_reaches_newest_obs_and_is_pit(self):
        pts = _walk_pts()
        rr = V.rows(pts, False, 20, open_tail=True)
        self.assertEqual(rr[-1]["made"], pts[-1][0])
        self.assertIsNone(rr[-1]["y"])
        self.assertEqual(sum(1 for r in rr if r["y"] is None), 20)
        closed = V.rows(pts, False, 20)
        self.assertEqual([r for r in rr if r["y"] is not None], closed)
        # feature at a made-day does not change when later data is removed
        cut = rr[-1]["made"]
        rr2 = V.rows([p for p in pts if p[0] <= cut], False, 20, open_tail=True)
        self.assertEqual(rr2[-1]["x"], rr[-1]["x"])

    def test_forecasts_walk_open_tail_never_learns(self):
        pts = _walk_pts()
        c = {"ust10y": pts}
        a = V.forecasts(c, open_tail=True, series=("ust10y",))["ust10y_vol_20d"]
        b = V.forecasts(c, open_tail=False, series=("ust10y",))["ust10y_vol_20d"]
        self.assertEqual([r["p"] for r in a[:len(b)]], [r["p"] for r in b])

    def test_spread_series(self):
        c = {"ust10y": [("2020-01-01", 2.0), ("2020-01-02", 2.1)], "ust2y": [("2020-01-02", 1.5)]}
        self.assertEqual(V.series_pts(c, "us2s10s"), [("2020-01-02", 2.1 - 1.5)])


class Vol20dStudy(unittest.TestCase):
    def test_register_idempotent_and_frozen(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(S.register(Path(td)), 5)
            self.assertEqual(S.register(Path(td)), 0)
            reg = [json.loads(x) for x in (Path(td) / G.LEDGER_DIR / "registry.jsonl").read_text().splitlines()]
            self.assertEqual({r["id"] for r in reg}, {P.trial_id(s) for s in P.SERIES})

    def test_repo_registry_has_plan(self):
        reg = [json.loads(x) for x in (Path(__file__).resolve().parents[1] / G.LEDGER_DIR / "registry.jsonl")
               .read_text().splitlines()]
        have = {r["id"]: r["digest"] for r in reg}
        for c in S.candidates({}, {"data_max_date": P.CUTOFF}):
            self.assertEqual(have.get(c.id), c.digest(), c.id)

    def test_window_blocks_and_signs(self):
        fc = [{"made": bl.add_weekdays("2020-01-01", i), "settle": bl.add_weekdays("2020-01-01", i + 20),
               "y": i % 2, "p": 0.9 if i % 2 else 0.1, "clim": 0.5} for i in range(700)]
        w = S.window(fc, "2020-01-01", "2024-09-30")
        self.assertGreater(w["bss_vs_clim"], 0.9)
        self.assertEqual(w["n_blocks"], w["n"] // 20)

    def test_portfolio_gate_drops_lowest(self):
        names = list(S.current_live_names())
        per = {w: {q: {"n": 50, "brier": 0.2, "brier_ref": 0.25} for q in names} for w in ("recent", "full")}
        for w in per:
            per[w]["ust10y_vol_20d"] = {"n": 50, "brier": 0.15, "brier_ref": 0.25}
            per[w]["eurusd_vol_20d"] = {"n": 50, "brier": 0.26, "brier_ref": 0.25}
        res = {"ust10y": {"recent": {"bss_vs_clim": 0.4}}, "eurusd": {"recent": {"bss_vs_clim": 0.01}}}
        pg = S.portfolio_gate(per, ["ust10y", "eurusd"], res)
        self.assertEqual(pg["promoted"], ["ust10y"])

    def test_month_hi(self):
        self.assertEqual(S._month_hi("2021-03-15"), "2021-02-28")


class Vol20dLiveWiring(unittest.TestCase):
    def test_live_set_equals_promoted_in_report(self):
        from agent.evaluation import model_questions as MQ
        js = json.loads((Path(__file__).resolve().parents[1] / "reports" / "d181_vol20d_2026-11-23.json").read_text())
        self.assertEqual(set(MQ.D181_QUESTIONS), {f"{s}_vol_20d" for s in js["promoted"]})
        for q, (series, h, fam) in MQ.D181_QUESTIONS.items():
            self.assertEqual((series, h, fam), (V.SOURCE_SERIES[q.split("_vol_")[0]], 20, "vol"))
        self.assertFalse(set(MQ.D181_QUESTIONS) & (set(MQ.LIVE_QUESTIONS) | set(MQ.D153_QUESTIONS)))

    def test_block_register_settle(self):
        from datetime import date, timedelta
        from unittest import mock
        from agent.evaluation import model_questions as MQ
        from tests.test_brier_d148 import _fake_corpus
        full = _fake_corpus(900)
        cut = full["ust10y"][-30][0]
        c = bl.truncate(full, cut)
        as_of = (date.fromisoformat(cut) + timedelta(days=1)).isoformat()
        blk = MQ.live_block(as_of, corpus=c)
        for q in MQ.D181_QUESTIONS:
            v = blk["questions"][q]
            self.assertEqual(v["made"], cut)
            self.assertEqual(v["evidence_id"], f"mq:{q}:{cut}")
            self.assertEqual(v["horizon_obs"], 20)
            self.assertIn("20-day", v["doc"])
            if v["verdict_vs_climatology"] != "better":
                self.assertEqual(v["p_use"], v["pit_climatology"])
        self.assertEqual(blk["gaps_d181"], [])
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            MQ.register(base, blk, write_day_copy=False)
            fids = {r["fid"] for r in MQ.read_ledger(base)}
            for q in MQ.D181_QUESTIONS:
                self.assertIn(f"{q}:{cut}", fids)
            self.assertEqual(MQ.settle(base, corpus=c)["settled"], 0)  # label not known yet
            st = MQ.settle(base, corpus=full)  # 29 more observations: 20-day labels mature
            rows = [r for r in MQ.read_ledger(base) if r.get("kind") == "settle"]
            got = {r["question"] for r in rows}
            self.assertTrue(set(MQ.D181_QUESTIONS) <= got, (got, st))
            ref = MQ.question_forecasts(full)
            for r in rows:
                if r["question"] in MQ.D181_QUESTIONS:
                    lab = next(x for x in ref[r["question"]] if x["made"] == cut)
                    self.assertEqual(r["y"], lab["y"])
                    self.assertEqual(r["settle_obs"], lab["settle"])

    def test_failure_in_vol20d_never_removes_other_questions(self):
        from unittest import mock
        from agent.evaluation import model_questions as MQ
        from tests.test_brier_d148 import _fake_corpus
        c = _fake_corpus(600)
        with mock.patch.object(V, "forecasts", side_effect=RuntimeError("x")):
            qf = MQ.question_forecasts(c)
        self.assertIn("ust10y_vol_5d", qf)
        self.assertFalse(set(MQ.D181_QUESTIONS) & set(qf))


if __name__ == "__main__":
    unittest.main()
