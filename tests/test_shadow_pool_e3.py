import json
import math
import tempfile
import unittest
from pathlib import Path

from agent.evaluation import shadow_pool as S


def _setup(d: Path, n=3, copy=False, start=24, reg="2026-11-24T07:40:00+00:00", verdict="better"):
    mq = d / "debate" / "model_questions"
    mq.mkdir(parents=True)
    rows, qs = [], {}
    for i in range(n):
        made = f"2026-11-{10 + i:02d}"
        fid = f"ust10y_vol_5d:{made}"
        rows.append({"kind": "forecast", "fid": fid, "question": "ust10y_vol_5d", "made": made, "p_model": 0.6,
                     "p_use": 0.6, "verdict_at_registration": verdict, "registered_utc": reg})
        rows.append({"kind": "settle", "fid": fid, "question": "ust10y_vol_5d", "y": 1, "pit_ok": True})
        dd = d / "debate" / f"2026-11-{start + i:02d}"
        dd.mkdir(parents=True)
        (dd / "12_mq_QNT.json").write_text(json.dumps(
            {"role": "QNT", "date": dd.name,
             "questions": {"ust10y_vol_5d": {"p": 0.6 if copy else 0.8, "evidence": [f"mq:ust10y_vol_5d:{made}"]}}}))
    rows.append({"kind": "forecast", "fid": "x:mlp:2026-11-10", "question": "x", "made": "2026-11-10", "p_model": 0.5,
                 "p_use": 0.5, "verdict_at_registration": "better", "registered_utc": reg})
    (mq / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")


class ShadowPool(unittest.TestCase):
    def test_arms(self):
        a = S.arms(0.6, 0.8)
        z = (math.log(0.6 / 0.4) + math.log(0.8 / 0.2)) / 2
        self.assertAlmostEqual(a["AVG"], 1 / (1 + math.exp(-z)))
        self.assertAlmostEqual(a["EXT"], 1 / (1 + math.exp(-1.5 * z)))
        self.assertEqual(S.arms(0.7, 0.7)["AVG"], 0.7)
        self.assertEqual(S.arms(0.0, 1.0)["MODEL"], 0.01)

    def test_refresh_idempotent_and_scores(self):
        with tempfile.TemporaryDirectory() as d:
            _setup(Path(d))
            r = S.refresh(Path(d))
            self.assertEqual((r["eligible"], r["appended"]), (3, 3))
            self.assertEqual(S.refresh(Path(d))["appended"], 0)
            b = S.board(Path(d), write=False)["families"]["ust10y_vol_5d"]
            self.assertEqual(b["status"], "running")
            self.assertGreater(b["arms"]["AVG"]["bss_vs_model"], 0)  # y=1 and DAC more confident
            self.assertIsNone(b["arms"]["AVG"]["verdict"])

    def test_preregistration_window(self):
        with tempfile.TemporaryDirectory() as d:
            _setup(Path(d), start=10)  # DAC files dated before FIRST_DAY
            self.assertEqual(S.refresh(Path(d))["eligible"], 0)
        with tempfile.TemporaryDirectory() as d:
            _setup(Path(d), reg="2026-11-20T07:40:00+00:00")  # model forecast registered before the plan
            self.assertEqual(S.refresh(Path(d))["eligible"], 0)
        with tempfile.TemporaryDirectory() as d:
            _setup(Path(d), verdict="not_demonstrated")  # not a promoted family
            self.assertEqual(S.refresh(Path(d))["eligible"], 0)

    def test_stop_rule(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rows = [{"fid": f"q:{i}", "question": "q", "made": f"{i:04d}", "p_model": 0.6, "p_dac": 0.7, "role": "QNT",
                     "source": "s", "y": i % 2} for i in range(S.STOP_N + 5)]
            self.assertEqual(S.append(base, rows), S.STOP_N + 5)
            led = S._read(base / S.LEDGER)
            self.assertEqual(sum(1 for r in led if r["after_stop"]), 5)
            b = S.board(base, write=False)["families"]["q"]
            self.assertEqual((b["n"], b["status"]), (S.STOP_N, "decided"))
            self.assertIn(b["arms"]["AVG"]["verdict"], ("better", "not_better"))

    def test_list_form_and_copy(self):
        with tempfile.TemporaryDirectory() as d:
            _setup(Path(d), copy=True)
            S.refresh(Path(d))
            b = S.board(Path(d), write=False)["families"]["ust10y_vol_5d"]
            self.assertEqual(b["identical_share"], 1.0)
            self.assertAlmostEqual(b["arms"]["AVG"]["bss_vs_model"], 0.0)

    def test_registers_plan(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(S.register_plan(Path(d)), 1)
            self.assertEqual(S.register_plan(Path(d)), 0)


if __name__ == "__main__":
    unittest.main()
