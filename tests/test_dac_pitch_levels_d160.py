"""D-160: target + invalidation required on trade theses; propagate to orders_intent; levels settle."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agent.debate import tournament as T
from agent.debate.contracts import SchemaError, validate_orders_intent, validate_pitch_levels, validate_thesis
from agent.debate.ownership import jui_checks
from agent.evaluation import bot_board as B


def pitch(**kw):
    base = {
        "target": {"price": 30.0, "horizon": "1d"},
        "invalidation": 28.0,
        "catalysts": ["catalyst A"],
        "key_risks": ["risk A"],
    }
    base.update(kw)
    return base


def th(role, tid, **kw):
    row = {
        "thesis_id": f"{role}-{tid}",
        "question": "UUP close > entry",
        "mechanism": "m",
        "resolution": "close vs entry",
        "horizon": "1d",
        "p": 0.52,
        "baseline": 0.51,
        "evidence_ids": ["T:x"],
        "symbol": "UUP",
        "direction": "long",
        **pitch(),
    }
    row.update(kw)
    return row


def w(root, rel, obj):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


class PitchSchemaTest(unittest.TestCase):
    def test_required_pitch_errors(self):
        errs = []
        validate_pitch_levels({}, errs, required=True)
        self.assertTrue(any("target" in e for e in errs))
        self.assertTrue(any("invalidation" in e for e in errs))

    def test_long_target_above_invalidation(self):
        errs = []
        validate_pitch_levels({"direction": "long", **pitch(target={"price": 27.0, "horizon": "1d"})}, errs, required=True)
        self.assertTrue(any("above invalidation" in e for e in errs))

    def test_legacy_thesis_without_pitch_still_validates(self):
        validate_thesis({
            "role": "QNT", "thesis_id": "T", "symbol": "UUP", "direction": "long",
            "mechanism": "m", "horizon": "1d", "refutation": "r", "exit": "e",
            "pre_debate_p": 0.5, "baseline": 0.5, "evidence_ids": ["x"], "abstain": False,
        })

    def test_jui_flags_missing_pitch(self):
        flags = jui_checks({
            "direction": "long", "symbol": "UUP", "p": 0.51, "baseline": 0.51,
            "evidence_ids": ["T:x"], "mechanism": "m",
        }, {"model_questions": {}})
        self.assertTrue(any(f.startswith("missing_pitch_levels:") for f in flags))


class TournamentPitchTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()) / "2026-11-10" / "rounds"
        self.d.mkdir(parents=True)

    def test_seal_rejects_missing_target(self):
        bad = th("QNT", "a")
        del bad["target"]
        w(self.d, "R0/QNT.json", {"role": "QNT", "round": 0, "blind": True, "theses": [bad]})
        w(self.d, "R0/MAC.json", {"role": "MAC", "round": 0, "blind": True, "theses": [th("MAC", "b")]})
        with self.assertRaises(T.TournamentError) as cm:
            T.seal(self.d)
        self.assertIn("target", str(cm.exception))

    def test_finalize_propagates_target_and_requires_stop_eq_invalidation(self):
        w(self.d, "R0/QNT.json", {"role": "QNT", "round": 0, "blind": True, "theses": [th("QNT", "a", symbol="IEF")]})
        w(self.d, "R0/MAC.json", {"role": "MAC", "round": 0, "blind": True, "theses": [th("MAC", "b")]})
        T.seal(self.d)
        for n in (1, 2):
            for r in ("QNT", "MAC", "ADV", "RSK", "JUI"):
                w(self.d, f"R{n}/{r}.json", {"role": r, "round": n})
        st = T.compute(self.d)
        self.assertEqual(st["phase"], "F")
        for r in ("QNT", "MAC", "ADV", "RSK", "JUI"):
            w(self.d, f"F/{r}.json", {"role": r, "ranking": ["MAC-b", "QNT-a"]})
        # stop != invalidation -> refuse
        bad = T.sign({"role": "RSK", "signed_by": "RSK", "thesis_id": "MAC-b", "p_used": 0.51,
                      "kelly_fraction": 0.0, "weight": 0.002, "risk_pct_equity": 0.0, "qty": 6,
                      "stop_price": 27.0, "max_loss_usd": 0.6, "veto": False})
        w(self.d, "SIZE/RSK.json", bad)
        with self.assertRaises(T.TournamentError) as cm:
            T.finalize(self.d, "2026-11-10")
        self.assertIn("invalidation", str(cm.exception))
        good = T.sign({"role": "RSK", "signed_by": "RSK", "thesis_id": "MAC-b", "p_used": 0.51,
                       "kelly_fraction": 0.0, "weight": 0.002, "risk_pct_equity": 0.0, "qty": 6,
                       "stop_price": 28.0, "max_loss_usd": 0.6, "veto": False})
        w(self.d, "SIZE/RSK.json", good)
        ver = T.finalize(self.d, "2026-11-10")
        self.assertEqual(ver["winner"], "MAC-b")
        oi = json.loads((self.d.parent / "orders_intent.json").read_text())
        self.assertEqual(oi["orders"][0]["target_price"], 30.0)
        self.assertEqual(oi["orders"][0]["stop_price"], 28.0)
        validate_orders_intent(oi)


class LevelsSettleTest(unittest.TestCase):
    def test_levels_outcome_target_first(self):
        out = B.levels_outcome(100, high=105, low=99, close=104, direction="long",
                               target=104, invalidation=95)
        self.assertEqual(out["y"], 1)
        self.assertEqual(out["result"], "target_first")

    def test_levels_outcome_invalidation_conservative_when_both(self):
        out = B.levels_outcome(100, high=110, low=90, close=105, direction="long",
                               target=105, invalidation=95)
        self.assertEqual(out["y"], 0)

    def test_ingest_emits_thesis_levels(self):
        day = Path(tempfile.mkdtemp()) / "2026-11-11"
        day.mkdir()
        (day / "10_tese_MAC.json").write_text(json.dumps({
            "role": "MAC", "thesis_id": "MAC-1", "symbol": "UUP", "direction": "long",
            "pre_debate_p": 0.54, "baseline": 0.51,
            "target": {"price": 29.5, "horizon": "1d"}, "invalidation": 29.0,
            "catalysts": ["c"], "key_risks": ["r"],
        }))
        rows = B.ingest_live_day(day)
        fams = {r["family"] for r in rows if r.get("thesis_id") == "MAC-1"}
        self.assertIn("thesis_pre", fams)
        self.assertIn("thesis_levels", fams)
        lv = next(r for r in rows if r["family"] == "thesis_levels")
        self.assertEqual(lv["target_price"], 29.5)
        self.assertEqual(lv["invalidation"], 29.0)


if __name__ == "__main__":
    unittest.main()
