"""Recurring multi-step operations as single tested commands (D-178).

Each command plans first and prints the plan; side effects need `--apply` (plan-before-execute). Existing CLIs are
wrapped, never edited: keyday / keyday_tournament (Westworld key days), /workspace/hs/*.sh (drain), quota_reserve,
daily_routine.sh. Routine prompts call ONE command and branch on its exit code.

  keyday-step <rid> [--apply]          advance a key day by one mechanical step:
                                       reveal (when both r0 commits exist) -> sync + next -> assemble + answer.
  hs-stop  --reason R [--after-day D] [--usage-pct X --source S] [--apply]
                                       pause the Westworld: phase paused_quota, STOP_DRAIN, stop runner between days,
                                       quota flag (reading or restored backup), override_end logged.
  hs-resume --authorized-by ID --usage-pct X --ceiling C [--source S] [--apply]
                                       log the owner override, park the quota flag as a backup, phase running,
                                       clear STOP_DRAIN (renamed, not deleted), start runner + drain.
  monday-check                         readiness before the first live session of the week (read-only).
  report-rehearsal [--as-of D] [--apply]  run the daily routine against scratch/rehearsal/<date> (never the real base).

Exit codes: 0 done/ready, 10 waiting on bots or on a precondition that time will satisfy, 20 nothing to do,
2 error, 3 precondition failed (needs a human/owner decision), 4 readiness warnings, 5 quota paused.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
LISBON = ZoneInfo("Europe/Lisbon")
OK, WAIT, NOTHING, ERR, PRECOND, WARN, PAUSED = 0, 10, 20, 2, 3, 4, 5
LIVED_REL = Path("studies") / "historical_sim" / "advanced_lived"
HS_DIR = Path(os.environ.get("HS_DIR", "/workspace/hs"))
RUNNER_ARGS = ["-m", "scripts.historical_sim.advanced", "--out-dir", "studies/historical_sim/advanced_lived",
               "--host-queue", "studies/historical_sim/advanced_lived/host_queue", "--host-wait", "300",
               "--host-hold-max", "21600", "--target", "2026-10-27"]


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _py(base: Path) -> str:
    for c in (base / ".venv" / "bin" / "python3", base / ".venv" / "bin" / "python"):
        if c.exists():
            return str(c)
    return sys.executable


class Ctx:
    def __init__(self, base: Path = REPO, hs: Path = HS_DIR, apply: bool = False, runner=None):
        self.base, self.hs, self.apply = Path(base), Path(hs), apply
        self.lived = self.base / LIVED_REL
        self.kd = self.lived / "keyday"
        self.plan: list[dict] = []
        self.run = runner or self._run

    def _run(self, argv: list[str], timeout: int = 600) -> tuple[int, str]:
        p = subprocess.run(argv, cwd=self.base, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def step(self, what: str, fn=None):
        rec = {"step": what, "applied": False}
        self.plan.append(rec)
        if self.apply and fn is not None:
            rec["result"] = fn()
            rec["applied"] = True
        return rec

    def out(self, code: int, **kw) -> int:
        print(json.dumps({"exit": code, "apply": self.apply, "plan": self.plan, **kw}, indent=1, default=str))
        return code


def _ledger(kd: Path) -> list[dict]:
    p = kd / "ledger.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


# ------------------------------------------------------------------ key day
def keyday_step(ctx: Ctx, rid: str) -> int:
    py = _py(ctx.base)
    led = _ledger(ctx.kd)
    if any(r.get("event") == "answered" and r.get("request_id") == rid for r in led):
        return ctx.out(NOTHING, state="answered")
    ans = ctx.kd / "answers" / rid
    revealed = any(r.get("event") == "revealed" and r.get("request_id") == rid for r in led)
    if not revealed:
        missing = [r for r in ("QNT", "MAC") if not (ans / f"{r}.r0.json").exists()]
        if missing:
            return ctx.out(WAIT, state="awaiting_r0", relay=[{"role": r, "write": f"answers/{rid}/{r}.r0.json"}
                                                             for r in missing])
        rv = ctx.step(f"keyday reveal {rid}",
                      lambda: ctx.run([py, "-m", "scripts.historical_sim.keyday", "reveal", rid]))
        if ctx.apply and rv["result"][0] != 0:
            return ctx.out(ERR, state="reveal_failed", detail=rv["result"][1][-800:])
        if not ctx.apply:
            return ctx.out(OK, state="ready_to_reveal")
    rc, txt = 0, ""
    rec = ctx.step(f"keyday_tournament sync {rid}",
                   lambda: ctx.run([py, "-m", "scripts.historical_sim.keyday_tournament", "sync", rid]))
    if ctx.apply and rec["result"][0] != 0:
        return ctx.out(ERR, state="sync_failed", detail=rec["result"][1][-800:])
    rec = ctx.step(f"keyday_tournament next {rid}",
                   lambda: ctx.run([py, "-m", "scripts.historical_sim.keyday_tournament", "next", rid]))
    if not ctx.apply:
        return ctx.out(OK, state="planned")
    rc, txt = rec["result"]
    if rc != 0:
        return ctx.out(ERR, state="next_failed", detail=txt[-800:])
    try:
        st = json.loads(txt[txt.index("{"):])
    except ValueError:
        return ctx.out(ERR, state="next_unparsable", detail=txt[-800:])
    if st and all(v.get("phase") == "DONE" for v in st.values()):
        outp = ctx.kd / "answers" / rid / "assembled.json"
        r1 = ctx.step(f"keyday_tournament assemble {rid}",
                      lambda: ctx.run([py, "-m", "scripts.historical_sim.keyday_tournament", "assemble", rid,
                                       "--out", str(outp)]))
        if r1["result"][0] != 0:
            return ctx.out(ERR, state="assemble_failed", detail=r1["result"][1][-800:])
        r2 = ctx.step(f"keyday answer {rid}",
                      lambda: ctx.run([py, "-m", "scripts.historical_sim.keyday", "answer", rid, str(outp)]))
        return ctx.out(OK if r2["result"][0] == 0 else ERR, state="answered", detail=r2["result"][1][-400:])
    base_rel = f"studies/historical_sim/advanced_lived/keyday/tournament/{rid}"
    relay = {}
    for series, v in st.items():
        for role in v.get("wake") or []:
            relay.setdefault(role, []).append(f"{series}: read {series}/rounds/_to_{role}_{v['phase']}.json, "
                                              f"write {series}/rounds/{v['phase']}/{role}.json")
    return ctx.out(WAIT, state="awaiting_bots", base=base_rel, phases={k: v.get("phase") for k, v in st.items()},
                   relay=relay)


# ------------------------------------------------------------------ Westworld stop / resume
def _status_path(ctx: Ctx) -> Path:
    return ctx.lived / "control" / "status.json"


def _set_status(ctx: Ctx, **kw) -> dict:
    p = _status_path(ctx)
    s = json.loads(p.read_text()) if p.exists() else {}
    s.update(kw)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(s, indent=1) + "\n")
    tmp.replace(p)
    return {k: s.get(k) for k in kw}


def _append_override(ctx: Ctx, row: dict) -> dict:
    p = ctx.base / "state" / "quota_override.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as fh:
        fh.write(json.dumps(row, separators=(",", ":")) + "\n")
    return row


def _last_day(ctx: Ctx) -> str:
    try:
        return json.loads((ctx.lived / "state.json").read_text()).get("last_day") or ""
    except (OSError, ValueError):
        return ""


def hs_stop(ctx: Ctx, reason: str, after_day: str | None, usage: float | None, source: str) -> int:
    ld = _last_day(ctx)
    if after_day and ld < after_day:
        return ctx.out(WAIT, state="waiting_for_day", last_day=ld, after_day=after_day)
    ctx.step("control/status.json phase=paused_quota",
             lambda: _set_status(ctx, phase="paused_quota", reason=reason,
                                 paused_at_lisbon=datetime.now(LISBON).isoformat(timespec="seconds"),
                                 **({"usage_reported_pct": usage} if usage is not None else {})))
    ctx.step(f"touch {ctx.hs / 'STOP_DRAIN'}", lambda: (ctx.hs / "STOP_DRAIN").touch() or "ok")
    stop_sh = ctx.hs / "keyday_defer_stop.sh"
    ctx.step(f"{stop_sh} (stops the runner between days; never mid-write)",
             lambda: ctx.run(["bash", str(stop_sh)], timeout=400) if stop_sh.exists() else (3, "missing script"))
    flag = ctx.base / "state" / "QUOTA_RESERVE_PAUSE"
    if usage is not None:
        ctx.step(f"quota_reserve --usage-pct {usage} --source '{source}'",
                 lambda: ctx.run([_py(ctx.base), "-m", "agent.ops.quota_reserve", "--usage-pct", str(usage),
                                  "--source", source]))
    else:
        backups = sorted((ctx.base / "state").glob("QUOTA_RESERVE_PAUSE.owner_override_*"))
        if backups and not flag.exists():
            ctx.step(f"restore {flag.name} from {backups[-1].name} (copy)",
                     lambda: shutil.copy2(backups[-1], flag) and "restored")
    ctx.step("append override_end to state/quota_override.jsonl",
             lambda: _append_override(ctx, {"ts": _now_utc(), "event": "override_end", "reason": reason}))
    return ctx.out(OK, last_day=ld)


def _running(pattern: str) -> bool:
    return subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode == 0


def hs_resume(ctx: Ctx, authorized_by: str, usage: float, ceiling: float, source: str, is_running=_running) -> int:
    if usage >= ceiling:
        return ctx.out(PRECOND, state="usage_at_or_above_ceiling", usage_pct=usage, ceiling_pct=ceiling)
    if is_running("scripts.historical_sim.advanced"):
        return ctx.out(NOTHING, state="runner_already_running")
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M")
    ctx.step("append owner_override to state/quota_override.jsonl",
             lambda: _append_override(ctx, {"ts": _now_utc(), "event": "owner_override", "by": "owner",
                                            "authorized_by": authorized_by,
                                            "rule": f"Westworld may run until weekly usage reaches {ceiling}%",
                                            "usage_pct_at_start": usage, "source": source}))
    flag = ctx.base / "state" / "QUOTA_RESERVE_PAUSE"
    if flag.exists():
        ctx.step(f"park {flag.name} as {flag.name}.owner_override_{ts} (rename, not delete)",
                 lambda: flag.rename(flag.with_name(f"{flag.name}.owner_override_{ts}")) and "parked")
    ctx.step("control/status.json phase=running",
             lambda: _set_status(ctx, phase="running", ceiling_pct=ceiling, usage_reported_pct=usage,
                                 reason=f"resume_{authorized_by}_cap_{int(ceiling)}pct",
                                 resumed_at_lisbon=datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z")))
    sd = ctx.hs / "STOP_DRAIN"
    if sd.exists():
        ctx.step(f"clear STOP_DRAIN (rename to STOP_DRAIN.cleared_{ts})",
                 lambda: sd.rename(sd.with_name(f"STOP_DRAIN.cleared_{ts}")) and "cleared")
    py = _py(ctx.base)
    log = ctx.lived / "run.log"

    def start():
        with open(log, "a") as fh:
            subprocess.Popen([py, *RUNNER_ARGS], cwd=ctx.base, stdout=fh, stderr=fh, start_new_session=True)
        with open("/tmp/clim_loop_forever.log", "a") as fh:
            subprocess.Popen(["bash", str(ctx.hs / "drain_forever.sh")], cwd=ctx.base, stdout=fh, stderr=fh,
                             start_new_session=True)
        return "started"
    ctx.step(f"start runner ({' '.join(RUNNER_ARGS[1:3])} ...) and {ctx.hs / 'drain_forever.sh'}", start)
    return ctx.out(OK)


# ------------------------------------------------------------------ readiness / rehearsal
def monday_check(ctx: Ctx) -> int:
    py = _py(ctx.base)
    checks = []

    def add(name, ok, detail, blocking=False):
        checks.append({"check": name, "status": "ok" if ok else ("fail" if blocking else "warn"), "detail": detail})

    add("venv", Path(py).parent.parent == ctx.base / ".venv", py, blocking=True)
    rc, txt = ctx.run([py, "-m", "agent.ops.quota_reserve", "--check"])
    add("quota_reserve", rc == 0, "paused (discretionary work only; live routines run)" if rc == 5 else "not paused")
    try:
        from agent.evaluation.settlement import iex_hist_status
        st = iex_hist_status(timeout=10)
        add("iex_hist", st["ok"], st.get("note") or st.get("error") or f"HTTP {st.get('http_status')}")
    except Exception as e:  # noqa: BLE001
        add("iex_hist", False, f"{type(e).__name__}: {e}")
    try:
        from agent.broker import guard
        guard.load_credentials()
        add("alpaca_paper_credentials", True, "present (values not printed)", blocking=True)
    except Exception as e:  # noqa: BLE001
        add("alpaca_paper_credentials", False, type(e).__name__, blocking=True)
    bp = ctx.base / "debate" / "placar.json"
    add("bot_board", bp.exists(), "debate/placar.json present" if bp.exists() else "missing")
    gp = ctx.base / "reports" / "debate_gate" / "latest.json"
    add("debate_gate_report", gp.exists(), str(gp.relative_to(ctx.base)) if gp.exists() else "run debate_gate report --write")
    fb = ctx.base / "debate" / "placar" / "FEEDBACK.json"
    add("bot_feedback", fb.exists(), "present" if fb.exists() else "run bot_board --refresh --alpaca-fallback")
    rh = ctx.base / "state" / "routine_health"
    add("routine_health_dir", rh.exists(), str(rh))
    code = ERR if any(c["status"] == "fail" for c in checks) else (WARN if any(c["status"] == "warn" for c in checks) else OK)
    return ctx.out(code, checks=checks)


def report_rehearsal(ctx: Ctx, as_of: str) -> int:
    d = f"scratch/rehearsal/{as_of}"
    rec = ctx.step(f"scripts/daily_routine.sh --as-of {as_of} --rehearsal {d} --label rehearsal",
                   lambda: ctx.run(["bash", "scripts/daily_routine.sh", "--as-of", as_of, "--rehearsal", d,
                                    "--label", "rehearsal"], timeout=3000))
    if not ctx.apply:
        return ctx.out(OK, state="planned")
    rc = rec["result"][0]
    # daily_routine.sh: 0 complete, 10 awaiting host answers, 2 failed, 11 locked, 3 precondition
    code = {0: OK, 10: WAIT, 11: WAIT, 3: PRECOND}.get(rc, ERR)
    return ctx.out(code, routine_exit=rc, tail=rec["result"][1][-1200:])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="procedures", description="Recurring operations as single commands (D-178)")
    ap.add_argument("--base-dir", default=str(REPO))
    ap.add_argument("--hs-dir", default=str(HS_DIR))
    sp = ap.add_subparsers(dest="cmd", required=True)
    k = sp.add_parser("keyday-step")
    k.add_argument("rid")
    s = sp.add_parser("hs-stop")
    s.add_argument("--reason", required=True)
    s.add_argument("--after-day")
    s.add_argument("--usage-pct", type=float)
    s.add_argument("--source", default="CheckSubscriptionUsage")
    r = sp.add_parser("hs-resume")
    r.add_argument("--authorized-by", required=True)
    r.add_argument("--usage-pct", type=float, required=True)
    r.add_argument("--ceiling", type=float, required=True)
    r.add_argument("--source", default="CheckSubscriptionUsage")
    sp.add_parser("monday-check")
    q = sp.add_parser("report-rehearsal")
    q.add_argument("--as-of", default=datetime.now(LISBON).date().isoformat())
    for p in (k, s, r, q):
        p.add_argument("--apply", action="store_true", help="execute the plan (default: print it only)")
    a = ap.parse_args(argv)
    ctx = Ctx(Path(a.base_dir), Path(a.hs_dir), apply=getattr(a, "apply", False))
    try:
        if a.cmd == "keyday-step":
            return keyday_step(ctx, a.rid)
        if a.cmd == "hs-stop":
            return hs_stop(ctx, a.reason, a.after_day, a.usage_pct, a.source)
        if a.cmd == "hs-resume":
            return hs_resume(ctx, a.authorized_by, a.usage_pct, a.ceiling, a.source)
        if a.cmd == "monday-check":
            return monday_check(ctx)
        return report_rehearsal(ctx, a.as_of)
    except Exception as e:  # noqa: BLE001 - CLI boundary
        return ctx.out(ERR, error=f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    raise SystemExit(main())
