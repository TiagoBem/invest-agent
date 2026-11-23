"""D-172: key-day tournament early stop after a decision-stable round, F skip at climatology, compact relay."""
import json
import tempfile
import unittest
from pathlib import Path

from agent.debate import tournament as T

ROLES = ("QNT", "MAC", "ADV", "RSK", "JUI")


def th(role, v, p, base=0.5):
    return {"thesis_id": f"{role}-k-ust10y-v{v}", "kind": "forecast", "question": "ust10y next print up",
            "mechanism": "climatology " * 60, "resolution": "settle", "horizon": "next print", "p": p,
            "baseline": base, "evidence_ids": ["bt:climatology"], "series": "ust10y"}


def w(root, rel, obj):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


def att(aid, tgt, by_claim="base rate stale"):
    return {"attack_id": aid, "target_thesis_id": tgt, "lens": "base_rate", "claim": by_claim,
            "material": True, "p_materializes": 0.3, "resolution": "settle vs base rate"}


class EarlyStop(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()) / "ust10y" / "rounds"
        self.d.mkdir(parents=True)

    def start(self, qp=0.4779, mp=0.4779, policy=True, clim=0.4779):
        w(self.d, "R0/QNT.json", {"role": "QNT", "round": 0, "blind": True, "theses": [th("QNT", 0, qp)]})
        w(self.d, "R0/MAC.json", {"role": "MAC", "round": 0, "blind": True, "theses": [th("MAC", 0, mp)]})
        T.seal(self.d)
        if policy:
            T._append(self.d, {"event": "policy", "key": T.EARLY_STOP_KEY, "tol": 0.01, "min_round": 2,
                               "compact_relay": True, "climatology": clim})

    def r1(self):
        w(self.d, "R1/MAC.json", {"role": "MAC", "round": 1, "attacks": [att("A1", "QNT-k-ust10y-v0")]})
        w(self.d, "R1/QNT.json", {"role": "QNT", "round": 1, "attacks": [att("A2", "MAC-k-ust10y-v0")]})
        for r in ("ADV", "RSK", "JUI"):
            w(self.d, f"R1/{r}.json", {"role": r, "round": 1})

    def r2(self, qnt_new_p=0.4779, new_attack=True):
        rev = {"replaces": "QNT-k-ust10y-v0", "thesis": th("QNT", 1, qnt_new_p, 0.4779), "change_reason": "baseline"}
        w(self.d, "R2/QNT.json", {"role": "QNT", "round": 2, "revisions": [rev],
                                  "defences": [{"attack_id": "A1", "concede": False, "rebuttal": "PIT base rate"}]})
        w(self.d, "R2/MAC.json", {"role": "MAC", "round": 2,
                                  "defences": [{"attack_id": "A2", "concede": False, "rebuttal": "PIT base rate"}],
                                  "attacks": [att("A3", "QNT-k-ust10y-v1", "new angle")] if new_attack else []})
        for r in ("ADV", "RSK", "JUI"):
            w(self.d, f"R2/{r}.json", {"role": r, "round": 2})

    def test_stable_r2_waits_for_jui_then_skips_to_size_at_climatology(self):
        self.start()
        self.r1()
        self.r2()
        st = T.compute(self.d)
        self.assertEqual(st["wake"], {"JUI": "R2/JUI_ruling"})  # never stops before the ruling is in
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "PIT"},
                                                     {"attack_id": "A2", "upheld": False, "reason": "PIT"}]})
        st = T.record(self.d)
        self.assertEqual(st["early_stop"]["round"], 2)
        self.assertEqual(st["early_stop"]["unadjudicated_material_attacks"], 1)
        self.assertTrue(st["f_skipped"])
        self.assertEqual(st["phase"], "SIZE")
        self.assertEqual(st["winner"], "QNT-k-ust10y-v1")
        ev = [r["event"] for r in T.read_ledger(self.d)]
        self.assertIn("early_stop", ev)
        self.assertTrue(T.verify_ledger(self.d))
        T.record(self.d)  # idempotent
        self.assertEqual([r["event"] for r in T.read_ledger(self.d)].count("early_stop"), 1)

    def test_p_move_above_tol_keeps_debating(self):
        self.start()
        self.r1()
        self.r2(qnt_new_p=0.53)
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "x"},
                                                     {"attack_id": "A2", "upheld": False, "reason": "x"}]})
        st = T.compute(self.d)
        self.assertIsNone(st["early_stop"])
        self.assertEqual(st["phase"], "R3")

    def test_elimination_keeps_debating(self):
        self.start()
        self.r1()
        self.r2()
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "x"},
                                                     {"attack_id": "A2", "upheld": True, "reason": "x"}]})
        st = T.compute(self.d)
        self.assertEqual(st["status"]["MAC-k-ust10y-v0"], "eliminated")
        self.assertIsNone(st["early_stop"])
        self.assertEqual(st["phase"], "R3")

    def test_r1_never_early_stops(self):
        self.start()
        self.r1()
        st = T.compute(self.d)
        self.assertEqual(st["phase"], "R2")

    def test_edge_survivors_still_get_f(self):
        self.start(qp=0.60, mp=0.40)
        self.r1()
        rev = {"replaces": "QNT-k-ust10y-v0", "thesis": th("QNT", 1, 0.605), "change_reason": "tweak"}
        w(self.d, "R2/QNT.json", {"role": "QNT", "round": 2, "revisions": [rev],
                                  "defences": [{"attack_id": "A1", "concede": False, "rebuttal": "r"}]})
        w(self.d, "R2/MAC.json", {"role": "MAC", "round": 2,
                                  "defences": [{"attack_id": "A2", "concede": False, "rebuttal": "r"}]})
        for r in ("ADV", "RSK", "JUI"):
            w(self.d, f"R2/{r}.json", {"role": r, "round": 2})
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "x"},
                                                     {"attack_id": "A2", "upheld": False, "reason": "x"}]})
        st = T.next_actions(self.d)
        self.assertEqual(st["early_stop"]["round"], 2)
        self.assertEqual(st["phase"], "F")
        f = json.loads((self.d / "_to_QNT_F.json").read_text())
        self.assertTrue(f["compact"])
        self.assertLessEqual(len(f["survivors"]["MAC-k-ust10y-v0"]["mechanism"]), 323)

    def test_without_policy_rule_is_unchanged(self):
        self.start(policy=False)
        self.r1()
        self.r2()
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "x"},
                                                     {"attack_id": "A2", "upheld": False, "reason": "x"}]})
        st = T.next_actions(self.d)
        self.assertIsNone(st["early_stop"])
        self.assertEqual(st["phase"], "R3")
        self.assertNotIn("compact", json.loads((self.d / "_to_QNT_R3.json").read_text()))

    def test_compact_relay_sends_only_new_opponent_theses(self):
        self.start(qp=0.60, mp=0.40)
        st = T.next_actions(self.d)
        d1 = json.loads((self.d / "_to_MAC_R1.json").read_text())
        self.assertIn("QNT-k-ust10y-v0", d1["live_theses_of_others"])  # round 1: everything is new
        self.r1()
        rev = {"replaces": "QNT-k-ust10y-v0", "thesis": th("QNT", 1, 0.65), "change_reason": "moved"}
        w(self.d, "R2/QNT.json", {"role": "QNT", "round": 2, "revisions": [rev],
                                  "defences": [{"attack_id": "A1", "concede": False, "rebuttal": "r"}]})
        w(self.d, "R2/MAC.json", {"role": "MAC", "round": 2,
                                  "defences": [{"attack_id": "A2", "concede": False, "rebuttal": "r"}]})
        for r in ("ADV", "RSK", "JUI"):
            w(self.d, f"R2/{r}.json", {"role": r, "round": 2})
        w(self.d, "R2/JUI_ruling.json", {"rulings": [{"attack_id": "A1", "upheld": False, "reason": "x"},
                                                     {"attack_id": "A2", "upheld": False, "reason": "x"}]})
        st = T.next_actions(self.d)
        self.assertEqual(st["phase"], "R3")  # p moved 0.60 -> 0.65
        to_mac = json.loads((self.d / "_to_MAC_R3.json").read_text())
        to_qnt = json.loads((self.d / "_to_QNT_R3.json").read_text())
        self.assertIn("QNT-k-ust10y-v1", to_mac["live_theses_of_others"])  # revised in R2 -> relayed
        self.assertEqual(to_qnt["live_theses_of_others"], {})  # MAC thesis unchanged since R1
        self.assertEqual(to_qnt["unchanged_others"], {"MAC-k-ust10y-v0": 0.4})
        self.assertEqual(to_qnt["your_live_p"], {"QNT-k-ust10y-v1": 0.65})
        for name in ("_to_MAC_R3.json", "_to_QNT_R3.json"):
            body = json.loads((self.d / name).read_text())
            for k in ("phase", "role", "your_live_theses", "attacks_on_you", "live_theses_of_others",
                      "history_since_last", "rule"):
                self.assertIn(k, body)  # same keys as the full delta


class AdapterPolicy(unittest.TestCase):
    def test_sync_writes_policy_once_with_packet_climatology(self):
        from scripts.historical_sim import keyday_tournament as K
        kd = Path(tempfile.mkdtemp())
        (kd / "answers" / "rid2").mkdir(parents=True)
        (kd / "requests").mkdir()
        (kd / "requests" / "2019-08-30_rid2.json").write_text(json.dumps(
            {"packet": {"climatology": {"series": {"eurusd": {"base_rate_up": 0.5087}}}}}))
        (kd / "ledger.jsonl").write_text(json.dumps({"event": "revealed", "request_id": "rid2"}) + "\n")
        for role in ("QNT", "MAC"):
            (kd / "answers" / "rid2" / f"{role}.r0.json").write_text(json.dumps(
                {"role": role, "round": 0, "targets": {"eurusd": {"p": 0.5087, "why": "w", "evidence": ["bt:x"]}}}))
        root = Path(K.sync("rid2", kd)["eurusd"])
        K.sync("rid2", kd)  # re-sync: no second policy event
        pols = [r for r in T.read_ledger(root) if r.get("event") == "policy"]
        self.assertEqual(len(pols), 1)
        self.assertEqual(pols[0]["climatology"], 0.5087)
        self.assertEqual(pols[0]["tol"], K.EARLY_STOP_TOL)
        self.assertTrue(T.verify_ledger(root))

    def test_sync_can_opt_out(self):
        from scripts.historical_sim import keyday_tournament as K
        kd = Path(tempfile.mkdtemp())
        (kd / "answers" / "rid3").mkdir(parents=True)
        (kd / "ledger.jsonl").write_text(json.dumps({"event": "revealed", "request_id": "rid3"}) + "\n")
        for role in ("QNT", "MAC"):
            (kd / "answers" / "rid3" / f"{role}.r0.json").write_text(json.dumps(
                {"role": role, "round": 0, "targets": {"eurusd": {"p": 0.5, "why": "w", "evidence": ["bt:x"]}}}))
        root = Path(K.sync("rid3", kd, early_stop=False)["eurusd"])
        self.assertIsNone(T.early_stop_policy(T.read_ledger(root)))


if __name__ == "__main__":
    unittest.main()
