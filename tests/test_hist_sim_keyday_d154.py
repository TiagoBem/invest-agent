"""D-154: key-day PIT-safe labels, blind round 0 / round-1 reveal, scheduled FOMC in events_today."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from scripts.historical_sim import keyday as kd
from scripts.historical_sim import pit_context as pc

HINDSIGHT = ["COVID crash and Fed emergency response", "Volmageddon", "FOMC hike into Q4 selloff"]


def _lived(tmp: Path, day="2016-03-16", kinds=("crisis_window", "anchor"), labels=HINDSIGHT, rules="",
           protocol_legacy=False):
    lv = tmp / "lived"
    q = lv / "host_queue"
    (q / "requests").mkdir(parents=True)
    (q / "responses").mkdir()
    (lv / "state.json").write_text(json.dumps({"last_day": "2016-03-15", "agg": {}}))
    if rules:
        (q / "STANDING_RULES.md").write_text(rules)
    pk = {"day": day, "as_of": f"{day}T21:00:00Z", "evidence_ids": ["ctx:curve:1"], "events_today": [],
          "backtest_so_far": {"id": "bt:cumulative", "through": "2016-03-15",
                              "actual": {"n": 9, "brier": 0.25, "pnl_sum": 0},
                              "vs_actual": {"BASE_M0_RECAL": {"n": 9, "brier": "not_demonstrated", "pnl": "worse",
                                                              "t_brier": -1.1, "t_pnl": -2.2, "d_brier": -0.001,
                                                              "d_pnl": -0.01}}}}
    draft = {"targets": {"ust10y": {"m0_before": 0.4519, "m0_after": 0.4731, "weight": 0.0, "scoreable": True,
                                     "roles": {"BASE": {"p": 0.4519}, "QNT": {"p": 0.6173}, "MAC": {"p": 0.3887}}}}}
    rid = "rid154"
    (q / "requests" / f"{rid}.json").write_text(json.dumps({"request_id": rid, "packet": pk, "rule_draft": draft,
                                                            "prompt": "P", "prompt_version": "dac-m0-daily-2"}))
    kd.kd_dir(lv)
    (lv / "keyday" / "selected.json").write_text(json.dumps({"days": {day: {
        "day": day, "labels": list(labels), "kinds": list(kinds), "tier": 1}}}))
    return lv, rid


ANS = {"targets": {"ust10y": {"m0_after": 0.44, "weight": 0.0, "roles": {"QNT": {"p": 0.44, "why": "x"},
                                                                           "MAC": {"p": 0.45, "why": "y"}},
                              "adv_attack": "a", "evidence": ["ctx:curve:1"]}},
       "roles": {"QNT": {"p": 0.44, "why": "x"}, "MAC": {"p": 0.45, "why": "y"},
                 "ADV": {"fresh_context": True, "objection": "o", "lenses": {
                     n: {"material": False, "note": "n"} for n in ("correct", "current", "source_real")}},
                 "JUI": {"scoreable": True}, "RSK": {"veto": False}, "EXE": {"chooses_size": False}},
       "lesson": "hold the base rate"}


def _r0(lv, rid, roles=("QNT", "MAC")):
    d = lv / "keyday/answers" / rid
    d.mkdir(parents=True, exist_ok=True)
    for r in roles:
        (d / f"{r}.r0.json").write_text(json.dumps({"role": r, "round": 0, "targets": {"ust10y": {"p": 0.47, "why": "w"}}}))


def _bot_files(lv):
    return {p.name: p.read_text() for p in (lv / "keyday/requests").iterdir()}


class KeyDayD154(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        cal = self.tmp / "fomc.json"
        cal.write_text(json.dumps({"scheduled": [{"decision": "2016-03-16", "label": "March 15-16 Meeting - 2016"},
                                                 {"decision": "2008-10-29", "label": "October 28-29 Meeting - 2008"}],
                                   "unscheduled": [{"decision": "2016-03-17", "label": "x (unscheduled)"}]}))
        self._old = pc.FOMC_CALENDAR
        pc.FOMC_CALENDAR = cal
        pc._scheduled_fomc.cache_clear()

    def tearDown(self):
        pc.FOMC_CALENDAR = self._old
        pc._scheduled_fomc.cache_clear()
        self._td.cleanup()

    # 1) PIT labels
    def test_hindsight_labels_never_in_bot_files_but_kept_private(self):
        lv, rid = _lived(self.tmp, day="2020-03-09")
        self.assertEqual(kd.gate(rid, lv), kd.HELD)
        _r0(lv, rid)
        kd.reveal(rid, lv)
        for name, text in _bot_files(lv).items():
            for bad in HINDSIGHT + ["crash", "crisis_window", "anchor", "Q4", "tier"]:
                self.assertNotIn(bad, text, f"{bad!r} leaked in {name}")
            self.assertIn("selected key day", text)
        led = kd.ledger(lv)
        self.assertIn("Volmageddon", led[0]["label"])  # private ledger keeps the hindsight label
        self.assertEqual(led[0]["label_pit"], "selected key day")
        self.assertIn("COVID", (lv / "keyday/selected.json").read_text())

    def test_fomc_kind_gets_neutral_scheduled_label(self):
        self.assertTrue(kd.pit_label({"kinds": ["fomc_decision", "anchor", "crisis_window"],
                                      "labels": HINDSIGHT}).startswith("scheduled FOMC decision"))
        self.assertEqual(kd.pit_label({"kinds": ["fomc_unscheduled", "anchor"]}), "selected key day")
        self.assertTrue(kd.pit_label({"kinds": ["cpi_visible"]}).startswith("CPI release"))

    def test_scrub_post_as_of_text(self):
        t = kd.scrub("no market before 2020; IEX from 2016-12-12; seen 2016-03-01 and 2015; D-126", "2016-03-16")
        self.assertNotIn("2020", t)
        self.assertNotIn("2016-12-12", t)
        self.assertIn("2016-03-01", t)
        self.assertIn("2015", t)
        self.assertIn("D-126", t)
        lv, rid = _lived(self.tmp, rules="polymarket: no market before 2020 (D-120)")
        kd.gate(rid, lv)
        self.assertNotIn("2020", (lv / f"keyday/requests/2016-03-16_{rid}.md").read_text().split("## Packet")[0])

    # 2) blind round 0, reveal round 1
    def test_round0_is_blind_and_reveal_needs_commits(self):
        lv, rid = _lived(self.tmp)
        kd.gate(rid, lv)
        files = _bot_files(lv)
        self.assertEqual(sorted(files), [f"2016-03-16_{rid}.json", f"2016-03-16_{rid}.md"])
        for name, text in files.items():
            for secret in ("0.6173", "0.4519", "0.4731", "0.3887", "scripted_host_shadow", "m0_after", "m0_before"):
                self.assertNotIn(secret, text, f"{secret} visible in round 0 ({name})")
        r0 = json.loads(files[f"2016-03-16_{rid}.json"])
        self.assertEqual(r0["round"], 0)
        self.assertEqual(r0["backtest_verdicts"]["vs_actual"]["BASE_M0_RECAL"]["pnl"], "worse")
        self.assertNotIn("d_brier", json.dumps(r0["backtest_verdicts"]))
        f = self.tmp / "a.json"
        f.write_text(json.dumps(ANS))
        with self.assertRaises(SystemExit):
            kd.answer(rid, str(f), lv)  # not revealed
        _r0(lv, rid, roles=("QNT",))
        with self.assertRaises(SystemExit):
            kd.reveal(rid, lv)  # MAC missing
        _r0(lv, rid)
        self.assertTrue(kd.reveal(rid, lv).startswith("OK reveal"))
        rv = json.loads((lv / f"keyday/requests/2016-03-16_{rid}.reveal.json").read_text())
        self.assertEqual(rv["rule_draft"]["targets"]["ust10y"]["roles"]["QNT"]["p"], 0.6173)
        self.assertEqual(rv["base"]["ust10y"]["p"], 0.4519)
        self.assertIn("ust10y", rv["scripted_host_shadow"])
        ev = [r for r in kd.ledger(lv) if r["event"] == "revealed"][0]
        self.assertEqual(len(ev["round0"]["QNT"]["sha256"]), 64)
        self.assertEqual(ev["round0"]["MAC"]["p"], {"ust10y": 0.47})
        self.assertTrue(kd.answer(rid, str(f), lv).startswith("OK"))
        resp = json.loads((lv / f"host_queue/responses/{rid}.json").read_text())
        self.assertEqual(resp["provenance"]["protocol"], kd.PROTOCOL)
        self.assertIn("QNT", resp["provenance"]["round0"])
        self.assertNotIn("Volmageddon", json.dumps(resp))

    def test_forced_reveal_is_logged(self):
        lv, rid = _lived(self.tmp)
        kd.gate(rid, lv)
        self.assertIn("FORCED", kd.reveal(rid, lv, force="QNT silent"))
        ev = [r for r in kd.ledger(lv) if r["event"] == "revealed"][0]
        self.assertEqual(ev["forced"], "QNT silent")

    def test_legacy_held_request_answers_without_reveal(self):
        lv, rid = _lived(self.tmp)
        (lv / "host_queue/requests" / f"{rid}.hold").write_text(json.dumps({"held_at_utc": datetime.now(timezone.utc).isoformat()}))
        kd._log(lv, {"event": "held", "day": "2016-03-16", "request_id": rid, "label": "March 15-16 Meeting - 2016",
                     "shadow": {"ust10y": {"p": 0.45}}})
        f = self.tmp / "a.json"
        f.write_text(json.dumps(ANS))
        self.assertTrue(kd.answer(rid, str(f), lv).startswith("OK"))
        resp = json.loads((lv / f"host_queue/responses/{rid}.json").read_text())
        self.assertEqual(resp["provenance"]["protocol"], "legacy_single_file")

    # 3) scheduled FOMC event
    def test_fomc_event_added_to_keyday_packet_and_stripped_for_runner(self):
        lv, rid = _lived(self.tmp, kinds=("fomc_decision",), labels=["March 15-16 Meeting - 2016"])
        kd.gate(rid, lv)
        r0 = json.loads((lv / f"keyday/requests/2016-03-16_{rid}.json").read_text())
        ev = r0["packet"]["events_today"]
        self.assertEqual([e["id"] for e in ev], ["evt:fomc_scheduled_decision:2016-03-16"])
        self.assertTrue(ev[0]["released_before_cutoff"])
        self.assertFalse(ev[0]["statement_in_corpus"])
        self.assertIn("evt:fomc_scheduled_decision:2016-03-16", r0["packet"]["evidence_ids"])
        raw = json.loads((lv / "host_queue/requests" / f"{rid}.json").read_text())
        self.assertEqual(raw["packet"]["events_today"], [])  # runner request untouched
        _r0(lv, rid)
        kd.reveal(rid, lv)
        a = json.loads(json.dumps(ANS))
        a["targets"]["ust10y"]["evidence"] = ["ctx:curve:1", "evt:fomc_scheduled_decision:2016-03-16"]
        f = self.tmp / "a.json"
        f.write_text(json.dumps(a))
        kd.answer(rid, str(f), lv)
        t = json.loads((lv / f"host_queue/responses/{rid}.json").read_text())["output"]["targets"]["ust10y"]
        self.assertEqual(t["evidence"], ["ctx:curve:1"])  # runner sees only ids it printed (no DEGRADED)
        self.assertEqual(t["keyday_evidence"], ["evt:fomc_scheduled_decision:2016-03-16"])

    def test_keyday_packet_no_duplicate_when_runner_has_event(self):
        as_of = datetime(2016, 3, 16, 21, tzinfo=timezone.utc)
        e = pc.fomc_scheduled_event("2016-03-16", as_of)
        pk, added = kd.keyday_packet({"as_of": "2016-03-16T21:00:00Z", "events_today": [e], "evidence_ids": [e["id"]]},
                                     "2016-03-16")
        self.assertEqual(added, [])
        self.assertEqual(len(pk["events_today"]), 1)

    def test_fomc_scheduled_event_pit(self):
        a16 = datetime(2016, 3, 16, 21, tzinfo=timezone.utc)
        self.assertIsNone(pc.fomc_scheduled_event("2016-03-15", a16))
        self.assertIsNone(pc.fomc_scheduled_event("2016-03-17", a16))  # unscheduled never pre-announced
        e = pc.fomc_scheduled_event("2016-03-16", a16)
        self.assertEqual(e["release_utc_approx"], "2016-03-16T18:00:00+00:00")
        self.assertTrue(e["released_before_cutoff"])
        e08 = pc.fomc_scheduled_event("2008-10-29", datetime(2008, 10, 29, 21, tzinfo=timezone.utc))
        self.assertEqual(e08["release_utc_approx"], "2008-10-29T18:15:00+00:00")
        early = pc.fomc_scheduled_event("2016-03-16", datetime(2016, 3, 16, 12, tzinfo=timezone.utc))
        self.assertFalse(early["released_before_cutoff"])
        self.assertIn("fomc_statement_text", pc.OUT_OF_SCOPE)


if __name__ == "__main__":
    unittest.main()
