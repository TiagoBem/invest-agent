"""D-157: key-day defer_until_reset when the quota reserve is paused (never scripted-release)."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from agent.ops import quota_reserve as Q
from scripts.historical_sim import keyday as kd

L = ZoneInfo("Europe/Lisbon")


def _lived(tmp: Path, day="2016-06-24", last="2016-06-23", sel_day="2016-06-24") -> tuple[Path, str]:
    lv = tmp / "lived"
    q = lv / "host_queue"
    (q / "requests").mkdir(parents=True)
    (q / "responses").mkdir()
    (lv / "state.json").write_text(json.dumps({"last_day": last, "agg": {}}))
    pk = {"day": day, "as_of": f"{day}T21:00:00Z", "evidence_ids": ["ctx:curve:1"],
          "backtest_so_far": {"id": "bt:cumulative", "through": last, "actual": {"n": 1, "brier": 0.25, "pnl_sum": 0},
                              "vs_actual": {}}}
    draft = {"targets": {"ust10y": {"m0_before": 0.45, "m0_after": 0.45, "weight": 0.0,
                                     "roles": {"BASE": {"p": 0.45}, "QNT": {"p": 0.6}}}}}
    rid = "defer157"
    (q / "requests" / f"{rid}.json").write_text(json.dumps({
        "request_id": rid, "packet": pk, "rule_draft": draft,
        "prompt": "P", "prompt_version": "dac-m0-daily-2"}))
    kd.kd_dir(lv)
    (lv / "keyday" / "selected.json").write_text(json.dumps({
        "days": {sel_day: {"day": sel_day, "labels": ["Brexit"], "kinds": ["anchor"], "tier": 1}}}))
    (lv / "keyday" / "config.json").write_text(json.dumps({
        "enabled": True, "max_debates": 22, "timeout_hours": 3.0,
        "cost_pct_per_debate": 2.5, "budget_pct": 59.0, "defer_when_quota_paused": True}))
    return lv, rid


class QuotaPolicyTest(unittest.TestCase):
    def test_policy_defers_not_releases(self):
        base = Path(tempfile.mkdtemp())
        rep = Q.assess(base, 46.5, datetime(2026, 11, 9, 12, 0, tzinfo=L))
        self.assertTrue(rep["pause"])
        Q.write_flag(base, rep)
        policy, why = Q.keyday_policy(base)
        self.assertEqual(policy, "defer")
        self.assertIn("not released to the scripted host", why)
        ok, why2 = Q.keyday_may_hold(base)
        self.assertFalse(ok)
        self.assertIn("deferred until reset", why2)


class DeferUntilResetTest(unittest.TestCase):
    def test_defer_helper_no_timeout_and_no_quota_release(self):
        lv, rid = _lived(Path(tempfile.mkdtemp()))
        now = datetime.now(timezone.utc)
        rc = kd._defer(lv, rid, "2016-06-24", "quota reserve: test", now)
        self.assertEqual(rc, kd.DEFER)
        hold = json.loads((lv / "host_queue/requests" / f"{rid}.hold").read_text())
        self.assertTrue(hold["defer_until_reset"])
        self.assertTrue((lv / "keyday/DEFER_UNTIL_RESET.json").exists())
        led = kd.ledger(lv)
        self.assertTrue(any(r.get("event") == "deferred" for r in led))
        self.assertFalse(any(r.get("event") == "quota_release" for r in led))
        later = now + timedelta(hours=48)
        self.assertEqual(kd.gate(rid, lv, now=later), kd.DEFER)
        self.assertTrue((lv / "host_queue/requests" / f"{rid}.hold").exists())

    def test_gate_defers_when_lived_is_real_tree(self):
        """Point LIVED at a temp tree so the production quota check path runs without touching prod files."""
        tmp = Path(tempfile.mkdtemp())
        lv, rid = _lived(tmp)
        # Fake a pause flag under a temp repo root and patch ROOT + LIVED.
        root = tmp / "repo"
        (root / "state").mkdir(parents=True)
        rep = Q.assess(root, 46.5, datetime(2026, 11, 9, 12, 0, tzinfo=L))
        Q.write_flag(root, rep)
        prev_lived, prev_root = kd.LIVED, kd.ROOT
        kd.LIVED = lv
        kd.ROOT = root
        try:
            self.assertEqual(kd.gate(rid, lv), kd.DEFER)
            hold = json.loads((lv / "host_queue/requests" / f"{rid}.hold").read_text())
            self.assertTrue(hold["defer_until_reset"])
            # Marker written; STOP_DRAIN only when lived==LIVED (here equal) — clean up if created.
            self.assertTrue((lv / "keyday/DEFER_UNTIL_RESET.json").exists())
        finally:
            kd.LIVED, kd.ROOT = prev_lived, prev_root
            Path("/workspace/hs/STOP_DRAIN").unlink(missing_ok=True)

    def test_normal_hold_still_times_out_without_defer_flag(self):
        lv, rid = _lived(Path(tempfile.mkdtemp()))
        self.assertEqual(kd.gate(rid, lv), kd.HELD)  # temp lived: quota check skipped
        later = datetime.now(timezone.utc) + timedelta(hours=10)
        self.assertEqual(kd.gate(rid, lv, now=later), kd.RELEASE)
        self.assertFalse((lv / "host_queue/requests" / f"{rid}.hold").exists())

    def test_already_held_debate_unaffected_by_later_defer_path(self):
        lv, rid = _lived(Path(tempfile.mkdtemp()))
        self.assertEqual(kd.gate(rid, lv), kd.HELD)
        # Re-entry keeps HELD (no defer_until_reset on the hold file)
        self.assertEqual(kd.gate(rid, lv), kd.HELD)

    def test_constants(self):
        self.assertEqual(kd.HELD, 10)
        self.assertEqual(kd.RELEASE, 1)
        self.assertEqual(kd.DEFER, 11)


if __name__ == "__main__":
    unittest.main()
