"""Accelerated historical operational-experience runner.

    python3 scripts/historical_sim/cli.py prepare
    python3 scripts/historical_sim/cli.py batch
    python3 scripts/historical_sim/cli.py step
    python3 scripts/historical_sim/cli.py status
    python3 scripts/historical_sim/cli.py run

    python3 scripts/historical_sim/cli.py --mode advanced --from 2000-01-03 --step daily
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
# The script directory must not sit on sys.path: a local calendar.py would hide the stdlib.
sys.path = [p for p in sys.path if not p or Path(p).resolve() != _HERE]
_SCRIPTS = _HERE.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from historical_sim import __version__
from historical_sim.batch import run_batch
from historical_sim.clock import STUDIES, week_count
from historical_sim.load import load_corpus
from historical_sim.prepare import prepare


def _progress_path():
    return STUDIES / "progress.json"


def _ledger_path():
    return STUDIES / "ledger.jsonl"


def cmd_status() -> int:
    p = _progress_path()
    if not p.exists():
        print(json.dumps({"phase": "not_started", "weeks_total": week_count(), "code_version": __version__}, indent=1))
        return 0
    print(p.read_text(encoding="utf-8"))
    return 0


def _wants_advanced(argv: list[str]) -> bool:
    if argv and argv[0] == "advanced":
        return True
    if "--mode" in argv:
        i = argv.index("--mode")
        if i + 1 < len(argv) and argv[i + 1] == "advanced":
            return True
    if "--step" in argv:
        i = argv.index("--step")
        if i + 1 < len(argv) and argv[i + 1] == "daily":
            return True
    return False


def _advanced_argv(argv: list[str]) -> list[str]:
    """Drop the markers the weekly parser does not know. Keep flags advanced_batch.main understands."""
    out = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "advanced":
            i += 1
            continue
        if tok == "--mode" and i + 1 < len(argv) and argv[i + 1] == "advanced":
            i += 2
            continue
        if tok == "status":
            out.append("--status")
            i += 1
            continue
        out.append(tok)
        i += 1
    return out


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if _wants_advanced(argv):
        from historical_sim.advanced_batch import main as advanced_main
        return advanced_main(_advanced_argv(argv))
    ap = argparse.ArgumentParser(description="Historical operational-experience sim (not weight training)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prepare")
    b = sub.add_parser("batch")
    b.add_argument("--max-weeks", type=int, default=0)
    sub.add_parser("step")
    sub.add_parser("status")
    sub.add_parser("run")
    args = ap.parse_args(argv)
    if args.cmd == "status":
        return cmd_status()
    if args.cmd in ("prepare", "run"):
        report = prepare()
        print(json.dumps({k: report[k] for k in report if k != "gdelt_1979"}, default=str))
        g = report.get("gdelt_1979") or {}
        print(json.dumps({"gdelt_kept": g.get("kept"), "gdelt_pub_min": g.get("pub_min"),
                          "gdelt_sql_min": g.get("sql_min"), "gdelt_sql_max": g.get("sql_max")}))
    if args.cmd == "prepare":
        return 0
    corpus = load_corpus()
    max_weeks = None
    if args.cmd == "step":
        max_weeks = None
        # one new week: batch is resumable; cap at existing+1
        from historical_sim.ledger import Ledger
        have = len(Ledger(_ledger_path()).weeks())
        progress = run_batch(corpus, _ledger_path(), _progress_path(), max_weeks=have + 1)
    elif args.cmd == "batch":
        progress = run_batch(corpus, _ledger_path(), _progress_path(),
                             max_weeks=args.max_weeks or None)
    else:
        progress = run_batch(corpus, _ledger_path(), _progress_path())
    brief = {k: progress[k] for k in (
        "phase", "start_date", "target_date", "weeks_completed", "weeks_total", "last_as_of",
        "market_scored", "weeks_with_gdelt_visible", "llm_cadence", "months_llm_completed",
        "eta_seconds", "on_track_weekly_path", "reachable_by_0730_lisbon_28_oct", "wall_seconds",
        "mode", "mode_switches", "checkpoint_2000_as_of", "nav")}
    print(json.dumps(brief, indent=1, default=str))
    return 0 if progress.get("phase") in ("done", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
