import json
import tempfile
import unittest
from pathlib import Path

from agent.debate import tournament as T


def th(role, tid, p=0.52, base=0.51, sym="UUP", **kw):
    row = {"thesis_id": f"{role}-{tid}", "question": f"{sym} close > entry", "mechanism": "m", "resolution": "close vs entry",
           "horizon": "1d", "p": p, "baseline": base, "evidence_ids": ["T:x"], "symbol": sym, "direction": "long",
           "target": {"price": 29.5, "horizon": "1d"}, "invalidation": 29.0,
           "catalysts": ["packet FX tilt"], "key_risks": ["rates reverse"]}
    row.update(kw)
    return row


def w(root, rel, obj):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


class TournamentTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()) / "2026-11-10" / "rounds"
        self.d.mkdir(parents=True)

    def r0(self):
        w(self.d, "R0/QNT.json", {"role": "QNT", "round": 0, "blind": True, "theses": [th("QNT", "a", sym="IEF")]})
        w(self.d, "R0/MAC.json", {"role": "MAC", "round": 0, "blind": True, "theses": [th("MAC", "b")]})

    def test_blind_r0_required_then_seal(self):
        st = T.next_actions(self.d)
        self.assertEqual(st["phase"], "R0")
        self.assertEqual(set(st["wake"]), {"QNT", "MAC", "ADV", "RSK", "JUI"})  # optional proposers woken too
        self.assertEqual(set(T.next_actions(self.d, quota_paused=True)["wake"]), {"QNT", "MAC"})
        self.assertNotIn("live_theses_of_others", json.loads((self.d / "_to_QNT_R0.json").read_text()))
        self.r0()
        T.seal(self.d)
        with self.assertRaises(T.TournamentError):
            T.seal(self.d)
        w(self.d, "R0/QNT.json", {"role": "QNT", "round": 0, "blind": True, "theses": [th("QNT", "a", p=0.6)]})
        with self.assertRaises(T.TournamentError):
            T.compute(self.d)

    def test_not_blind_refused(self):
        w(self.d, "R0/QNT.json", {"role": "QNT", "round": 0, "blind": True, "saw_host_answer": True,
                                  "theses": [th("QNT", "a")]})
        with self.assertRaises(T.TournamentError):
            T.compute(self.d)

    def test_unanswered_material_attack_eliminates_and_converges_to_winner_and_signed_size(self):
        self.r0()
        T.seal(self.d)
        att = {"attack_id": "A1", "target_thesis_id": "QNT-a", "lens": "base_rate", "claim": "IEF base 0.39",
               "material": True, "p_materializes": 0.6, "resolution": "IEF close < entry"}
        w(self.d, "R1/MAC.json", {"role": "MAC", "round": 1, "attacks": [att]})
        for r in ("QNT", "ADV", "RSK", "JUI"):
            w(self.d, f"R1/{r}.json", {"role": r, "round": 1})
        st = T.compute(self.d)
        self.assertEqual(st["phase"], "R2")
        for r in ("QNT", "MAC", "ADV", "RSK", "JUI"):
            w(self.d, f"R2/{r}.json", {"role": r, "round": 2})
        st = T.next_actions(self.d)  # needs JUI ruling? QNT did not answer -> no ruling needed for outcome
        self.assertIn(st["phase"], ("R2", "SIZE"))
        if st["phase"] == "R2":
            self.assertEqual(st["wake"], {"JUI": "R2/JUI_ruling"})
            w(self.d, "R2/JUI_ruling.json", {"rulings": []})
            st = T.compute(self.d)
        self.assertEqual(st["status"]["QNT-a"], "eliminated")
        self.assertEqual(st["phase"], "R3")  # an elimination is a change: one more round must find nothing new
        for r in ("QNT", "MAC", "ADV", "RSK", "JUI"):
            w(self.d, f"R3/{r}.json", {"role": r, "round": 3})
        st = T.compute(self.d)
        self.assertEqual(st["winner"], "MAC-b")
        self.assertEqual(st["phase"], "SIZE")
        bad = {"role": "RSK", "signed_by": "ORQ", "thesis_id": "MAC-b"}
        w(self.d, "SIZE/RSK.json", bad)
        with self.assertRaises(T.TournamentError):
            T.compute(self.d)
        good = T.sign({"role": "RSK", "signed_by": "RSK", "thesis_id": "MAC-b", "p_used": 0.51, "kelly_fraction": 0.0,
                       "weight": 0.002, "risk_pct_equity": 0.00001, "qty": 6, "stop_price": 29.0, "max_loss_usd": 0.6,
                       "veto": False})
        w(self.d, "SIZE/RSK.json", good)
        ver = T.finalize(self.d, "2026-11-10")
        self.assertEqual(ver["winner"], "MAC-b")
        self.assertTrue(T.verify_ledger(self.d))
        oi = json.loads((self.d.parent / "orders_intent.json").read_text())
        self.assertEqual(oi["orders"][0]["thesis_id"], "MAC-b")
        self.assertEqual(oi["orders"][0]["target_price"], 29.5)
        self.assertEqual(oi["orders"][0]["stop_price"], 29.0)

    def test_rebutted_attack_survives_with_jui_ruling_and_runoff(self):
        self.r0()
        T.seal(self.d)
        att = {"attack_id": "A1", "target_thesis_id": "QNT-a", "lens": "lookahead", "claim": "label leak",
               "material": True, "p_materializes": 0.3, "resolution": "check timestamps"}
        w(self.d, "R1/ADV.json", {"role": "ADV", "round": 1, "attacks": [att]})
        for r in ("QNT", "MAC", "RSK", "JUI"):
            w(self.d, f"R1/{r}.json", {"role": r, "round": 1})
        w(self.d, "R2/QNT.json", {"role": "QNT", "round": 2,
                                  "defences": [{"attack_id": "A1", "concede": False, "rebuttal": "timestamp 08:00 < cutoff"}]})
        for r in ("MAC", "ADV", "RSK", "JUI"):
            w(self.d, f"R2/{r}.json", {"role": r, "round": 2})
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "rebutted"}]})
        st = T.compute(self.d)
        self.assertEqual(st["live"], ["MAC-b", "QNT-a"])
        self.assertEqual(st["phase"], "F")
        w(self.d, "F/QNT.json", {"role": "QNT", "ranking": ["QNT-a", "MAC-b"]})
        for r in ("MAC", "ADV", "RSK", "JUI"):
            w(self.d, f"F/{r}.json", {"role": r, "ranking": ["MAC-b", "QNT-a"]})
        st = T.compute(self.d)
        self.assertEqual(st["winner"], "MAC-b")

    def test_repeated_attack_not_material_and_cannot_attack_own(self):
        self.r0()
        T.seal(self.d)
        w(self.d, "R1/QNT.json", {"role": "QNT", "round": 1, "attacks": [
            {"attack_id": "X", "target_thesis_id": "QNT-a", "lens": "other", "claim": "c", "material": False}]})
        for r in ("MAC", "ADV", "RSK", "JUI"):
            w(self.d, f"R1/{r}.json", {"role": r, "round": 1})
        with self.assertRaises(T.TournamentError):
            T.compute(self.d)

    def test_material_attack_needs_resolution(self):
        with self.assertRaises(T.TournamentError):
            T.validate_round({"role": "ADV", "round": 1, "attacks": [
                {"attack_id": "A", "target_thesis_id": "QNT-a", "lens": "costs", "claim": "c", "material": True,
                 "p_materializes": 0.5}]}, "ADV", 1)

    def test_misspelled_defence_keys_fail_closed(self):
        # 10 Nov 2026: QNT wrote 'defenses'/'revised_theses' and the engine silently eliminated its thesis.
        with self.assertRaises(T.TournamentError) as cm:
            T.validate_round({"role": "QNT", "round": 2, "defenses": [{"attack_id": "A", "concede": True}],
                              "revised_theses": [{"x": 1}]}, "QNT", 2)
        self.assertIn("defences", str(cm.exception))


if __name__ == "__main__":
    unittest.main()


class FanInTournamentTest(unittest.TestCase):
    def test_fan_in_complete_only_after_finalize(self):
        from agent.debate.fan_in import assess
        t = TournamentTest("test_blind_r0_required_then_seal")
        t.setUp()
        t.r0()
        T.seal(t.d)
        day = t.d.parent
        (day / "00_pacote.json").write_text(json.dumps({"drops": [{"id": "prices", "status": "ok"}]}))
        self.assertEqual(assess(day)["status"], "DEGRADED")
        for n in (1, 2):
            for r in ("QNT", "MAC", "ADV", "RSK", "JUI"):
                w(t.d, f"R{n}/{r}.json", {"role": r, "round": n})
        st = T.compute(t.d)
        self.assertEqual(st["phase"], "F")
        for r in ("QNT", "MAC", "ADV", "RSK", "JUI"):
            w(t.d, f"F/{r}.json", {"role": r, "ranking": ["MAC-b", "QNT-a"]})
        w(t.d, "SIZE/RSK.json", T.sign({"role": "RSK", "signed_by": "RSK", "thesis_id": "MAC-b", "p_used": 0.51,
                                        "kelly_fraction": 0.0, "weight": 0.002, "risk_pct_equity": 0.0, "qty": 6,
                                        "stop_price": 29.0, "max_loss_usd": 0.6, "veto": False}))
        T.finalize(t.d, "2026-11-10")
        res = assess(day)
        self.assertEqual(res["status"], "COMPLETE", res["reasons"])
        self.assertEqual(res["winner"], "MAC-b")


class KeydayAdapterTest(unittest.TestCase):
    def test_sync_requires_reveal(self):
        from scripts.historical_sim import keyday_tournament as K
        kd = Path(tempfile.mkdtemp())
        (kd / "answers" / "rid1").mkdir(parents=True)
        (kd / "ledger.jsonl").write_text(json.dumps({"event": "held", "request_id": "rid1"}) + "\n")
        for role, p in (("QNT", 0.52), ("MAC", 0.49)):
            (kd / "answers" / "rid1" / f"{role}.r0.json").write_text(json.dumps(
                {"role": role, "round": 0, "targets": {"eurusd": {"p": p, "why": "w", "evidence": ["bt:x"]}}}))
        with self.assertRaises(T.TournamentError):
            K.sync("rid1", kd)
        with (kd / "ledger.jsonl").open("a") as fh:
            fh.write(json.dumps({"event": "revealed", "request_id": "rid1"}) + "\n")
        out = K.sync("rid1", kd)
        self.assertIn("eurusd", out)
        st = T.compute(Path(out["eurusd"]))
        self.assertEqual(st["phase"], "R1")
        self.assertEqual(sorted(st["theses"]), ["MAC-rid1-eurusd-v0", "QNT-rid1-eurusd-v0"])
