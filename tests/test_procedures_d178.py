import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from agent.ops import procedures as P


class FakeRun:
    def __init__(self, responses):
        self.calls, self.responses = [], responses

    def __call__(self, argv, timeout=600):
        self.calls.append(argv)
        for key, resp in self.responses.items():
            if key in " ".join(argv):
                return resp
        return 0, "{}"


def setup(d):
    base = Path(d) / "repo"
    kd = base / P.LIVED_REL / "keyday"
    (kd / "answers" / "RID").mkdir(parents=True)
    (base / P.LIVED_REL / "control").mkdir(parents=True)
    (base / "state").mkdir()
    hs = Path(d) / "hs"
    hs.mkdir()
    return base, kd, hs


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        rc = fn(*a, **k)
    return rc, json.loads(buf.getvalue())


class KeydayStep(unittest.TestCase):
    def test_waits_for_r0(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            ctx = P.Ctx(base, hs, apply=True, runner=FakeRun({}))
            rc, out = quiet(P.keyday_step, ctx, "RID")
            self.assertEqual(rc, P.WAIT)
            self.assertEqual({r["role"] for r in out["relay"]}, {"QNT", "MAC"})

    def test_reveal_sync_next_relay(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            for r in ("QNT", "MAC"):
                (kd / "answers" / "RID" / f"{r}.r0.json").write_text("{}")
            nxt = {"eurusd": {"phase": "R1", "wake": ["ADV", "QNT"]}, "ust10y": {"phase": "R1", "wake": ["ADV"]}}
            fr = FakeRun({"keyday_tournament next": (0, json.dumps(nxt))})
            rc, out = quiet(P.keyday_step, P.Ctx(base, hs, apply=True, runner=fr), "RID")
            self.assertEqual(rc, P.WAIT)
            self.assertIn("reveal", " ".join(fr.calls[0]))
            self.assertEqual(len(out["relay"]["ADV"]), 2)
            self.assertIn("_to_QNT_R1.json", out["relay"]["QNT"][0])

    def test_done_assembles_and_answers(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            (kd / "ledger.jsonl").write_text(json.dumps({"event": "revealed", "request_id": "RID"}) + "\n")
            fr = FakeRun({"keyday_tournament next": (0, json.dumps({"eurusd": {"phase": "DONE", "wake": []}}))})
            rc, out = quiet(P.keyday_step, P.Ctx(base, hs, apply=True, runner=fr), "RID")
            self.assertEqual(rc, P.OK)
            joined = [" ".join(c) for c in fr.calls]
            self.assertTrue(any("assemble RID --out" in c for c in joined))
            self.assertTrue(any("keyday answer RID" in c and "assembled.json" in c for c in joined))

    def test_dry_run_executes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            (kd / "ledger.jsonl").write_text(json.dumps({"event": "revealed", "request_id": "RID"}) + "\n")
            fr = FakeRun({})
            rc, out = quiet(P.keyday_step, P.Ctx(base, hs, apply=False, runner=fr), "RID")
            self.assertEqual(fr.calls, [])
            self.assertEqual(len(out["plan"]), 2)

    def test_answered_is_nothing_to_do(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            (kd / "ledger.jsonl").write_text(json.dumps({"event": "answered", "request_id": "RID"}) + "\n")
            rc, _ = quiet(P.keyday_step, P.Ctx(base, hs, runner=FakeRun({})), "RID")
            self.assertEqual(rc, P.NOTHING)


class StopResume(unittest.TestCase):
    def test_stop_waits_for_day_then_pauses_and_restores_flag(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            lived = base / P.LIVED_REL
            (lived / "state.json").write_text(json.dumps({"last_day": "2019-07-30"}))
            (lived / "control" / "status.json").write_text(json.dumps({"phase": "running"}))
            (base / "state" / "QUOTA_RESERVE_PAUSE.owner_override_20261122T2337").write_text('{"x":1}')
            fr = FakeRun({})
            rc, _ = quiet(P.hs_stop, P.Ctx(base, hs, apply=True, runner=fr), "owner stop", "2019-07-31", None, "s")
            self.assertEqual(rc, P.WAIT)
            (lived / "state.json").write_text(json.dumps({"last_day": "2019-07-31"}))
            (hs / "keyday_defer_stop.sh").write_text("exit 0\n")
            rc, out = quiet(P.hs_stop, P.Ctx(base, hs, apply=True, runner=fr), "owner stop", "2019-07-31", None, "s")
            self.assertEqual(rc, P.OK)
            self.assertEqual(json.loads((lived / "control" / "status.json").read_text())["phase"], "paused_quota")
            self.assertTrue((hs / "STOP_DRAIN").exists())
            self.assertTrue((base / "state" / "QUOTA_RESERVE_PAUSE").exists())
            self.assertIn("override_end", (base / "state" / "quota_override.jsonl").read_text())
            self.assertTrue(any("keyday_defer_stop.sh" in " ".join(c) for c in fr.calls))

    def test_resume_refuses_at_ceiling_and_never_deletes(self):
        with tempfile.TemporaryDirectory() as d:
            base, kd, hs = setup(d)
            lived = base / P.LIVED_REL
            (lived / "control" / "status.json").write_text(json.dumps({"phase": "paused_quota"}))
            (base / "state" / "QUOTA_RESERVE_PAUSE").write_text("{}")
            (hs / "STOP_DRAIN").touch()
            ctx = P.Ctx(base, hs, apply=True, runner=FakeRun({}))
            rc, _ = quiet(P.hs_resume, ctx, "t576u", 50.0, 50.0, "CheckSubscriptionUsage", is_running=lambda p: False)
            self.assertEqual(rc, P.PRECOND)
            ctx = P.Ctx(base, hs, apply=False, runner=FakeRun({}))
            rc, out = quiet(P.hs_resume, ctx, "t576u", 31.6, 50.0, "CheckSubscriptionUsage", is_running=lambda p: False)
            self.assertEqual(rc, P.OK)
            self.assertTrue((hs / "STOP_DRAIN").exists())  # dry run: untouched
            self.assertTrue(any("rename, not delete" in s["step"] for s in out["plan"]))
            rc, _ = quiet(P.hs_resume, ctx, "t576u", 31.6, 50.0, "x", is_running=lambda p: True)
            self.assertEqual(rc, P.NOTHING)


if __name__ == "__main__":
    unittest.main()
