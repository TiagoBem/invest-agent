"""D-146: Brier levers — PIT question learners, combiners, gate, conformal, packet block, INJECT section."""
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from historical_sim import brier_levers as BL, inject_role_expertise  # noqa: E402
from agent.evaluation.metrics import brier_skill  # noqa: E402

CACHE = ROOT / "data-cache" / "historical_sim"
HAVE_CACHE = (CACHE / "agg" / "pit_ext.json").exists()


def _day(i):
    from datetime import date
    return date.fromordinal(date(2001, 1, 1).toordinal() + i).isoformat()


class Walk(unittest.TestCase):
    def test_label_unused_before_settle(self):
        rows = [{"made": _day(i), "settle": _day(i + 100), "x": [1.0], "y": 1} for i in range(80)]
        fc = BL.walk(rows, 1)
        self.assertTrue(all(r["p"] == 0.5 and r["clim"] == 0.5 for r in fc))

    def test_future_label_does_not_move_past_forecasts(self):
        rng = random.Random(3)
        rows = [{"made": _day(i), "settle": _day(i + 5), "x": [rng.gauss(0, 1), 1.0], "y": rng.randint(0, 1)}
                for i in range(300)]
        a = BL.walk([dict(r) for r in rows], 2)
        rows2 = [dict(r) for r in rows]
        rows2[250]["y"] = 1 - rows2[250]["y"]
        b = BL.walk(rows2, 2)
        for i in range(255):  # row 250 is released only at made >= day 255
            self.assertEqual(a[i]["p"], b[i]["p"])
            self.assertEqual(a[i]["clim"], b[i]["clim"])
        self.assertNotEqual(a[260]["p"], b[260]["p"])

    def test_learner_picks_up_signal_and_beats_climatology(self):
        rng = random.Random(5)
        rows = []
        for i in range(1500):
            x = rng.gauss(0, 1)
            rows.append({"made": _day(i), "settle": _day(i + 1), "x": [x], "y": 1 if rng.random() < BL.sigmoid(2 * x) else 0})
        s = BL.score_rows(BL.walk(rows, 1), _day(0), None)
        self.assertGreater(s["bss"], 0.05)
        self.assertEqual(s["verdict"], "better")


def _lived_rows(n, seed=7, base_sig=0.0):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        up = rng.random() < 0.5
        pb = min(0.9, max(0.1, 0.5 + rng.gauss(0, 0.05) + (base_sig if up else -base_sig)))
        st = {k: {"p": 0.5 + rng.gauss(0, 0.02)} for k in BL.LF_COMPONENTS + BL.HOST_COMPONENTS}
        st["BASE_M0"] = {"p": pb}
        out.append({"series": "s", "made_day": _day(i), "settle_day": _day(i + 1), "up": up,
                    "backtest": {"strategies": st}, "parametric_leakage_risk": True})
    return out


class Combiners(unittest.TestCase):
    def test_pit_own_and_future_outcomes_unused(self):
        rows = _lived_rows(400)
        a = BL.combine([dict(r) for r in rows])
        rows2 = [dict(r) for r in rows]
        rows2[300]["up"] = not rows2[300]["up"]
        b = BL.combine(rows2)
        for i in range(301):
            for k in BL.LEVERS:
                self.assertEqual(a[i][k], b[i][k], (i, k))

    def test_starts_at_climatology(self):
        fc = BL.combine(_lived_rows(10))
        self.assertEqual(fc[0]["TEMP_BASE_M0"], 0.5)
        self.assertEqual(fc[0]["STACK_LF"], 0.5)
        self.assertEqual(fc[0]["GATE_SMS"], fc[0]["CLIM"])

    def test_signal_in_base_is_captured_by_temperature_and_gate(self):
        fc = BL.combine(_lived_rows(1500, base_sig=0.08))
        res = BL.score_levers(fc, None, rw=False)
        self.assertGreater(res["TEMP_BASE_M0"]["bss"], 0.0)
        self.assertGreater(sum(1 for r in fc if r["_gate_src"] != "CLIM"), 100)

    def test_no_signal_gate_stays_mostly_at_climatology(self):
        fc = BL.combine(_lived_rows(800))
        self.assertLess(sum(1 for r in fc if r["_gate_src"] != "CLIM") / len(fc), 0.5)


class Stats(unittest.TestCase):
    def test_verdict_rules(self):
        self.assertEqual(BL.verdict(-2.5, 100), "better")
        self.assertEqual(BL.verdict(2.5, 100), "worse")
        self.assertEqual(BL.verdict(-2.5, 10), "not_demonstrated")
        self.assertEqual(BL.verdict(None, 100), "not_demonstrated")

    def test_holm_adjusted_monotone(self):
        q = {"a": {"n": 50, "t_hac": -4.0, "verdict": "better"}, "b": {"n": 50, "t_hac": -2.1, "verdict": "better"},
             "c": {"n": 50, "t_hac": 0.3, "verdict": "not_demonstrated"}}
        BL.holm(q)
        self.assertLessEqual(q["a"]["holm_p_adj"], q["b"]["holm_p_adj"])
        self.assertTrue(q["a"]["holm_better"])
        self.assertFalse(q["b"]["holm_better"])  # 3 * p(2.1) > 0.05

    def test_brier_skill_hand_check(self):
        r = brier_skill([0.8, 0.2], [True, False], [0.5, 0.5])
        self.assertAlmostEqual(r["brier"], 0.04)
        self.assertAlmostEqual(r["bss"], 1 - 0.04 / 0.25)
        self.assertAlmostEqual(r["brier"], r["rel"] - r["res"] + r["unc"])


@unittest.skipUnless(HAVE_CACHE, "historical_sim cache not on disk")
class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = BL.truncate(BL.load_corpus(CACHE), "2004-12-31")
        cls.qf_full = BL.question_forecasts(cls.full)

    def test_truncation_invariance(self):
        cut = "2003-06-30"
        qt = BL.question_forecasts(BL.truncate(self.full, cut))
        for k, fc in qt.items():
            full = {r["made"]: r for r in self.qf_full[k]}
            self.assertTrue(fc, k)
            for r in fc:
                self.assertAlmostEqual(r["p"], full[r["made"]]["p"], places=12, msg=(k, r["made"]))
                self.assertAlmostEqual(r["clim"], full[r["made"]]["clim"], places=12, msg=(k, r["made"]))

    def test_rows_never_settle_before_made(self):
        for k, fc in self.qf_full.items():
            self.assertTrue(all(r["settle"] > r["made"] for r in fc), k)

    def test_packet_block_strictly_before_as_of(self):
        BL._QCACHE.clear()
        BL._QCACHE[str(CACHE)] = self.qf_full
        b = BL.packet_block(CACHE, "2004-06-15")
        self.assertEqual(b["id"], "bt:levers")
        for k, v in b["questions"].items():
            self.assertLess(v["made"], "2004-06-15")
            if v["verdict_vs_climatology"] != "better":
                self.assertEqual(v["p_use"], v["pit_climatology"])
        BL._QCACHE.clear()

    def test_conformal_coverage_near_nominal(self):
        c = BL.aci_band(self.full["ust10y"], False, "2000-01-03", "2004-12-31")
        self.assertLess(abs(c["coverage_aci"] - BL.BAND_Q), 0.02)


class Inject(unittest.TestCase):
    def test_levers_section(self):
        doc = {"through": "2006-03-15", "questions": {"fed_hike_20d": {"n": 100, "bss": 0.3, "t_hac": -5.0,
                                                                         "verdict": "better", "bss_vs_naive": 0.29}},
               "combiners": {"ust10y": {"levers": {"STACK_LF": {"promotable": False}}}}}
        s = inject_role_expertise.levers_section("MAC", doc)
        self.assertIn("Brier levers (D-146", s)
        self.assertIn("fed_hike_20d n=100: BSS +0.3000", s)
        self.assertIn("none promotable", s)
        self.assertEqual(inject_role_expertise.levers_section("MAC", None), "")
        for role in inject_role_expertise.LEVERS_FOCUS:
            self.assertIn(role, inject_role_expertise.LEVERS_USE)


if __name__ == "__main__":
    unittest.main()
