"""Advanced daily operational-experience runner.

NYSE sessions from 2000-01-03 through 2026-10-27. When a session finishes the clock
jumps to the next session. It does not sleep on weekends, and it does not write the
weekly ledger or progress.json.

  python3 scripts/historical_sim/advanced_batch.py --from 2000-01-03 --step daily
  python3 scripts/historical_sim/cli.py --mode advanced --from 2000-01-03 --step daily
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

# Runnable as `python3 scripts/historical_sim/advanced_batch.py` and importable as a package.
if __package__ in (None, ""):
    _HERE = Path(__file__).resolve().parent
    _SCRIPTS = _HERE.parent
    _ROOT = _SCRIPTS.parent
    sys.path = [p for p in sys.path if not p or Path(p).resolve() != _HERE]
    for _p in (_SCRIPTS, _ROOT):
        if str(_p) not in sys.path:
            sys.path.insert(0, str(_p))
    __package__ = "historical_sim"

from agent.agents.providers import ProviderError, ProviderTimeout
from agent.debate.m0 import sizing_probability

from . import __version__
from .sessions import iter_trading_days, trading_day_count
from .clock import (ADVANCED_LEDGER_NAME, ADVANCED_PROGRESS_NAME, ADVANCED_QUEUE_NAME, ADVANCED_RULES,
                    ADVANCED_START, ADVANCED_VERSION, STUDIES, TARGET, WEEKLY_BASELINE_NAMES, as_of_dt)
from .cycle import (begin_day, commit_market, finish_record, fresh_book, market_proposal, proposal_public)
from .debate_file import DebateMalformed, FileDebateProvider
from .ledger import Ledger
from .lessons import append_lesson


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _refuse_weekly(path: Path) -> None:
    if path.name in WEEKLY_BASELINE_NAMES:
        raise RuntimeError(
            f"refusing to write {path}: that name is the weekly baseline from the 1979 run. "
            "Advanced mode uses ledger_advanced.jsonl, progress_advanced.json and lessons.jsonl."
        )


def _write_progress(path: Path, doc: dict) -> None:
    _refuse_weekly(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc["updated_utc"] = _now()
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _iso_day(d: date) -> str:
    return d.isoformat()


def m0_only_lesson(packet: dict, proposal: dict, reason: str) -> str:
    gaps = ",".join(packet.get("gaps") or []) or "none"
    return (
        f"M0 only ({reason}). action={proposal.get('action')} weight={proposal.get('weight')} "
        f"p_up={proposal.get('p_up')} gaps={gaps}. No debate transcript."
    )


def apply_debate(proposal: dict, parsed: dict) -> dict:
    """Run the deterministic M0 gate. A failed gate does not use the model's probability."""
    gate = sizing_probability(parsed["m0_pre"], parsed["m0_post"], parsed.get("change_reason") or "",
                              parsed.get("new_evidence") or [])
    out = {
        "status": "ok" if gate["ok"] else "m0_gate_rejected",
        "blind_p": parsed["blind_p"],
        "challenger": parsed["challenger"],
        "judge_p": parsed["judge_p"],
        "judge_note": parsed.get("judge_note") or "",
        "m0_pre": parsed["m0_pre"],
        "m0_post": parsed["m0_post"],
        "change_reason": parsed.get("change_reason") or "",
        "new_evidence": list(parsed.get("new_evidence") or []),
        "lesson": parsed["lesson"],
        "sizing_p": gate["sizing_p"],
        "anti_escalation": bool(gate["anti_escalation"]),
        "gate_reasons": list(gate["reasons"]),
        "parametric_leakage_risk": True,
        "weight_scale": 1.0,
        "p_override": None,
        "model_name": parsed.get("model") or "unreported",
    }
    if not gate["ok"]:
        return out
    out["p_override"] = gate["sizing_p"]
    if gate["anti_escalation"] and proposal.get("action") == "set":
        post = float(parsed["m0_post"])
        pre = float(parsed["m0_pre"])
        if post > 0:
            out["weight_scale"] = pre / post
        else:
            out["status"] = "m0_gate_rejected"
            out["p_override"] = None
            out["weight_scale"] = 1.0
            out["gate_reasons"] = list(out["gate_reasons"]) + ["post_debate_p is zero; scale refused"]
    return out


def _fallback(proposal: dict, packet: dict, status: str, seconds: float, detail: str | None = None) -> dict:
    return {
        "status": status,
        "blind_p": None,
        "challenger": None,
        "judge_p": None,
        "judge_note": "",
        "m0_pre": proposal.get("p_up"),
        "m0_post": proposal.get("p_up"),
        "change_reason": "",
        "new_evidence": [],
        "lesson": m0_only_lesson(packet, proposal, detail or status),
        "sizing_p": proposal.get("p_up"),
        "anti_escalation": False,
        "gate_reasons": [detail or status],
        "parametric_leakage_risk": False,
        "weight_scale": 1.0,
        "p_override": None,
        "model_name": None,
        "seconds": seconds,
    }


def _debate_block(applied: dict, seconds: float) -> dict:
    keys = ("status", "blind_p", "challenger", "judge_p", "judge_note", "m0_pre", "m0_post",
            "change_reason", "new_evidence", "sizing_p", "anti_escalation", "gate_reasons",
            "parametric_leakage_risk", "weight_scale", "model_name")
    block = {k: applied[k] for k in keys}
    block["seconds"] = round(seconds, 3)
    return block


def _restore(ledger: Ledger):
    book = fresh_book()
    experience: list[dict] = []
    days = ledger.days()
    if days:
        last = days[-1]
        book["nav"] = last["nav"]
        book["peak"] = last["peak"]
        book["weight"] = last["market"].get("weight") or 0.0
        book["earns"] = last["market"].get("earns")
        book["p_up"] = last["market"].get("p_up")
        geo = last.get("geo") or {}
        book["geo_pending"] = geo if geo.get("status") == "call" else None
        book["as_of"] = _parse(last["as_of"])
        for e in days:
            experience.extend(e.get("settled") or [])
    return book, experience, days


def _base_progress(start: date, target: date, total: int, wait_s: float) -> dict:
    low = round(total * 10)
    high = round(total * wait_s)
    return {
        "schema": "historical_sim_progress_advanced/1",
        "rules_version": ADVANCED_RULES,
        "code_version": ADVANCED_VERSION,
        "weekly_code_version": __version__,
        "cadence": "daily",
        "step": "trading_day",
        "start_date": start.isoformat(),
        "target_date": target.isoformat(),
        "why_start": (
            "First NYSE session on or after 2000-01-01. 2000-01-01 was a Saturday and "
            "2000-01-02 a Sunday, so the session is Monday 2000-01-03. The weekly 1979 "
            "ledger is a separate baseline and is not written by this mode."
        ),
        "days_total": total,
        "days_completed": 0,
        "days_debate_ok": 0,
        "days_debate_timeout": 0,
        "days_debate_malformed": 0,
        "days_debate_unavailable": 0,
        "days_m0_gate_rejected": 0,
        "lessons_appended": 0,
        "market_decisions": 0,
        "market_holds": 0,
        "market_abstain": 0,
        "market_scored": 0,
        "phase": "batch",
        "last_as_of": None,
        "nav": 1.0,
        "debate_wait_seconds": wait_s,
        "eta_seconds": None,
        "eta_plan_seconds_at_10s": low,
        "eta_plan_seconds_at_wait": high,
        "eta_plan_note": (
            f"{total} NYSE sessions. About {low / 3600:.1f}h if each debate returns in 10s; "
            f"about {high / 3600:.1f}h if every session waits {wait_s:g}s. "
            "The clock does not sleep between sessions. Re-running resumes. "
            "eta_seconds is this process's measured rate, not the 10s plan."
        ),
        "weekly_baseline_untouched": ["ledger.jsonl", "progress.json"],
        "wall_started_utc": _now(),
        "gaps_last": [],
    }


def _tally(progress: dict, days: list[dict], lessons_n: int, scheduler_note: str | None = None) -> None:
    progress["days_completed"] = len({e["as_of"][:10] for e in days})
    progress["days_debate_ok"] = sum(1 for e in days if e.get("debate_status") == "ok")
    progress["days_debate_timeout"] = sum(1 for e in days if e.get("debate_status") == "debate_timeout")
    progress["days_debate_malformed"] = sum(1 for e in days if e.get("debate_status") == "debate_malformed")
    progress["days_debate_unavailable"] = sum(1 for e in days if e.get("debate_status") == "debate_unavailable")
    progress["days_m0_gate_rejected"] = sum(1 for e in days if e.get("debate_status") == "m0_gate_rejected")
    progress["lessons_appended"] = lessons_n
    progress["market_decisions"] = sum(1 for e in days if e.get("market", {}).get("action") == "set")
    progress["market_holds"] = sum(1 for e in days if e.get("market", {}).get("action") == "hold")
    progress["market_abstain"] = sum(1 for e in days if e.get("market", {}).get("action") == "abstain")
    progress["market_scored"] = sum(1 for e in days for s in e.get("settled") or []
                                    if s.get("kind") == "market" and s.get("brier") is not None)
    if days:
        progress["last_as_of"] = days[-1]["as_of"]
        progress["nav"] = days[-1]["nav"]
        progress["gaps_last"] = days[-1].get("gaps") or []
        progress["mode"] = days[-1].get("mode")
    if scheduler_note:
        progress["note"] = scheduler_note


def run_advanced(corpus, ledger_path: Path, progress_path: Path, lessons_path: Path,
                 provider=None, max_days: int | None = None, start: date | None = None,
                 target: date | None = None, queue_dir: Path | None = None,
                 wait_seconds: float = 30.0) -> dict:
    ledger_path = Path(ledger_path)
    progress_path = Path(progress_path)
    lessons_path = Path(lessons_path)
    for path in (ledger_path, progress_path, lessons_path):
        _refuse_weekly(path)
    start = start or ADVANCED_START
    target = target or TARGET
    if start > target:
        raise RuntimeError(f"advanced start {start} is after target {target}")
    queue_dir = Path(queue_dir or (ledger_path.parent / ADVANCED_QUEUE_NAME))
    if provider is None:
        provider = FileDebateProvider(queue_dir, wait_seconds=wait_seconds)
    sessions = list(iter_trading_days(start, target))
    if max_days:
        sessions = sessions[:max_days]
    total = trading_day_count(start, target)
    ledger = Ledger(ledger_path)
    if not any(e.get("record_type") == "run_open" for e in ledger.entries()):
        ledger.append({
            "record_type": "run_open",
            "mode": "advanced",
            "cadence": "daily",
            "rules_version": ADVANCED_RULES,
            "start": start.isoformat(),
            "target": target.isoformat(),
            "market_rule": (
                "Same M0 as the weekly baseline: sign of trailing 12 published JKP US market excess months; "
                "exploratory half-Kelly cap 3%; weight set when a new month prints and held until the next print. "
                "No invented daily equity P&L. A debate may replace the scored probability and, when M0 "
                "anti-escalation fires, scale a newly set weight by pre/post. It cannot invent a price."
            ),
            "debate_rule": (
                "Every NYSE session, before the decision is logged: write debate_queue/<date>/packet.json and "
                "wait for response.json (blind_p, challenger, judge_p, m0_pre, m0_post, lesson). "
                "Timeout logs debate_timeout and uses deterministic M0 for that session only. The clock still advances."
            ),
            "gdelt_rule": "visible only when as-of >= DATEADDED + 1 calendar day 00:00 UTC; missing corpus is a gap code",
            "iex_rule": "single-name lookup is legal from 2016-12-12 and is a gap when no bar file is loaded",
            "not": "weight training",
            "weekly_ledger": "not modified",
        })
    book, experience, existing = _restore(ledger)
    done_asof = {e["as_of"][:10] for e in existing}
    progress = _base_progress(start, target, total, wait_seconds)
    _tally(progress, existing, _lesson_count(lessons_path))
    started = time.monotonic()
    n_this = 0
    prev_dt = book["as_of"]
    for d in sessions:
        if _iso_day(d) in done_asof:
            prev_dt = as_of_dt(d)
            continue
        as_of = as_of_dt(d)
        opened = begin_day(corpus, as_of, book, experience, prev_dt)
        packet = opened["packet"]
        proposal = market_proposal(packet, book, opened["hist"], as_of)
        public = proposal_public(proposal)
        t0 = time.monotonic()
        try:
            result = provider.complete({
                "role": "hist_sim_advanced_debate",
                "spec_version": ADVANCED_RULES,
                "prompt_version": "daily-dac-m0",
                "prompt": "see packet prompt",
                "packet": packet,
                "m0_proposal": public,
                "attempt": 1,
                "previous_errors": [],
            })
            parsed = result.get("output") if isinstance(result, dict) else None
            if not isinstance(parsed, dict) or "lesson" not in parsed:
                raise DebateMalformed("provider output missing lesson")
            applied = apply_debate(proposal, parsed)
        except ProviderTimeout:
            applied = _fallback(proposal, packet, "debate_timeout", time.monotonic() - t0)
        except (DebateMalformed, KeyError, ValueError, TypeError) as e:
            applied = _fallback(proposal, packet, "debate_malformed", time.monotonic() - t0, str(e))
        except ProviderError as e:
            applied = _fallback(proposal, packet, "debate_unavailable", time.monotonic() - t0,
                                getattr(e, "reason", None) or str(e))
        seconds = applied.get("seconds", time.monotonic() - t0)
        model = "M0_after_debate" if applied["p_override"] is not None else None
        market_action = commit_market(
            book, proposal, p_override=applied["p_override"], weight_scale=applied["weight_scale"], model=model)
        geo_call = _geo_from(packet, opened["hist"])
        book["geo_pending"] = geo_call
        debate = _debate_block(applied, seconds)
        rec = finish_record(
            as_of, book, packet, opened["settled"], opened["shock"], opened["shock_reasons"],
            market_action, geo_call, record_type="day",
            extra={"debate": debate, "debate_status": applied["status"]})
        lesson_rec = {
            "as_of": rec["as_of"],
            "available_at": rec["as_of"],
            "source": "debate" if applied["status"] in ("ok", "m0_gate_rejected") else "m0_only",
            "debate_status": applied["status"],
            "lesson": applied["lesson"],
            "blind_p": applied["blind_p"],
            "judge_p": applied["judge_p"],
            "m0_pre": applied["m0_pre"],
            "m0_post": applied["m0_post"],
            "sizing_p": applied["sizing_p"],
            "anti_escalation": applied["anti_escalation"],
            "gaps": list(packet.get("gaps") or []),
            "parametric_leakage_risk": applied["parametric_leakage_risk"],
            "action": market_action.get("action"),
            "weight": market_action.get("weight"),
            "p_up": market_action.get("p_up"),
        }
        append_lesson(lessons_path, lesson_rec)
        ledger.append(rec)
        book["as_of"] = as_of
        prev_dt = as_of
        n_this += 1
        done_asof.add(_iso_day(d))
        days_now = existing + [rec]
        existing = days_now
        _tally(progress, days_now, _lesson_count(lessons_path))
        elapsed = max(time.monotonic() - started, 1e-6)
        remaining = max(total - progress["days_completed"], 0)
        progress["eta_seconds"] = 0.0 if remaining == 0 else round(elapsed / n_this * remaining, 3)
        progress["wall_seconds"] = round(elapsed, 3)
        _write_progress(progress_path, progress)
    days_final = ledger.days()
    _tally(progress, days_final, _lesson_count(lessons_path))
    progress["phase"] = "done" if progress["days_completed"] >= total else "partial"
    elapsed = time.monotonic() - started
    remaining = max(total - progress["days_completed"], 0)
    progress["wall_seconds"] = round(elapsed, 3)
    progress["eta_seconds"] = 0.0 if remaining == 0 else round(elapsed / max(n_this, 1) * remaining, 3)
    _write_progress(progress_path, progress)
    v = ledger.verify()
    if not v.ok:
        raise RuntimeError(f"advanced ledger failed verification: {v.reason}")
    from agent.common import hashchain
    if lessons_path.exists():
        lv = hashchain.verify(lessons_path)
        if not lv.ok:
            raise RuntimeError(f"lessons failed verification: {lv.reason}")
    return progress


def _lesson_count(path: Path) -> int:
    from .lessons import read_lessons
    return len(read_lessons(path))


def _geo_from(packet, hist):
    from .cycle import _geo_call
    return _geo_call(packet, hist)


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Advanced daily historical sim (paper / experience only)")
    ap.add_argument("--mode", choices=["advanced"], default="advanced")
    ap.add_argument("--from", dest="from_date", default=ADVANCED_START.isoformat())
    ap.add_argument("--step", choices=["daily"], default="daily")
    ap.add_argument("--to", dest="to_date", default=TARGET.isoformat())
    ap.add_argument("--wait-seconds", type=float, default=30.0)
    ap.add_argument("--max-days", type=int, default=0)
    ap.add_argument("--studies-dir", default=None)
    ap.add_argument("--queue-dir", default=None)
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args(argv)
    studies = Path(args.studies_dir) if args.studies_dir else STUDIES
    progress_path = studies / ADVANCED_PROGRESS_NAME
    if args.status:
        if not progress_path.exists():
            print(json.dumps({"phase": "not_started", "cadence": "daily", "start_date": args.from_date,
                              "code_version": ADVANCED_VERSION}, indent=1))
            return 0
        print(progress_path.read_text(encoding="utf-8"))
        return 0
    from .load import load_corpus
    from .sessions import first_session_on_or_after
    start = first_session_on_or_after(date.fromisoformat(args.from_date))
    target = date.fromisoformat(args.to_date)
    progress = run_advanced(
        load_corpus(),
        studies / ADVANCED_LEDGER_NAME,
        progress_path,
        studies / "lessons.jsonl",
        max_days=args.max_days or None,
        start=start,
        target=target,
        queue_dir=Path(args.queue_dir) if args.queue_dir else studies / ADVANCED_QUEUE_NAME,
        wait_seconds=args.wait_seconds,
    )
    brief_keys = ("phase", "start_date", "target_date", "days_completed", "days_total", "last_as_of",
                  "days_debate_ok", "days_debate_timeout", "days_debate_malformed", "lessons_appended",
                  "eta_seconds", "eta_plan_note", "wall_seconds", "nav", "gaps_last")
    print(json.dumps({k: progress[k] for k in brief_keys if k in progress}, indent=1, default=str))
    return 0 if progress.get("phase") in ("done", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
