"""Morning ORQ helper: print historical-sim lessons (safe mid-run).

Prefer a lived lesson for a day when one exists, otherwise the rule_dac_v1 lesson.
``--root auto`` is the default and is what the morning routine should use.

    python3 -m scripts.historical_sim.read_lessons --n 5 --root auto
    python3 -m scripts.historical_sim.read_lessons --n 10 --kind day --root auto
    python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced
    python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced_lived --kind lesson

Does not import the rule runner or the lived runner, and does not write either tree.
"""
from __future__ import annotations

import argparse
import json

from agent.learning.hist_sim_lessons import (
    LIVED_PROGRESS,
    ROOTS,
    RULE_PROGRESS,
    lessons_for_paper,
)


def tail(n: int = 5, kind: str | None = "consolidated", root: str = "auto") -> list[dict]:
    rows = lessons_for_paper(root=root)
    if kind == "day":
        rows = [r for r in rows if r.get("record_type") in ("day", "lesson")]
    elif kind == "lesson":
        rows = [r for r in rows if r.get("record_type") == "lesson"]
    elif kind == "consolidated":
        rows = [r for r in rows if r.get("record_type") == "consolidated"]
    if n <= 0:
        return []
    return rows[-n:]


def _progress_lines(root: str) -> list[str]:
    paths = []
    if root in ("auto", "advanced") and RULE_PROGRESS.exists():
        paths.append(RULE_PROGRESS)
    if root in ("auto", "advanced_lived") and LIVED_PROGRESS.exists():
        paths.append(LIVED_PROGRESS)
    lines = []
    for prog in paths:
        pr = json.loads(prog.read_text(encoding="utf-8"))
        done = pr.get("days_done", pr.get("days_completed"))
        total = pr.get("days_total")
        last = pr.get("last_day") or pr.get("last_as_of")
        lines.append(f"# progress {prog.parent.name}: phase={pr.get('phase')} days={done}/{total} last={last}")
    return lines


def _print_row(r: dict) -> None:
    day = r.get("day") or str(r.get("as_of") or "")[:10]
    who = r.get("brain") or r.get("debate_status") or r.get("source") or "?"
    leak = r.get("parametric_leakage_risk")
    root = r.get("source_root") or "?"
    print(f"- [{day}] ({who}, leak={leak}, root={root}) {r.get('lesson')}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Read hist-sim lessons (lived preferred when --root auto)")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--kind", default="consolidated", choices=["consolidated", "day", "lesson", "all"])
    ap.add_argument("--root", default="auto", choices=list(ROOTS))
    a = ap.parse_args(argv)
    for line in _progress_lines(a.root):
        print(line)
    kind = None if a.kind == "all" else a.kind
    for r in tail(a.n, kind, a.root):
        _print_row(r)


if __name__ == "__main__":
    main()
