"""Morning ORQ helper: print the last N advanced hist-sim lessons (safe mid-run).

python3 -m scripts.historical_sim.read_lessons --n 5 [--kind consolidated|day]
"""
from __future__ import annotations

import argparse
import json
from collections import deque

from .advanced import OUT


def tail(n: int = 5, kind: str | None = "consolidated") -> list[dict]:
    p = OUT / "lessons.jsonl"
    if not p.exists():
        return []
    q: deque = deque(maxlen=n)
    with p.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if kind is None or r.get("record_type") == kind:
                q.append(r)
    return list(q)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--kind", default="consolidated", choices=["consolidated", "day", "all"])
    a = ap.parse_args(argv)
    prog = OUT / "progress_advanced.json"
    if prog.exists():
        pr = json.loads(prog.read_text())
        print(f"# progress: phase={pr['phase']} days={pr['days_done']}/{pr['days_total']} last_day={pr['last_day']}")
    for r in tail(a.n, None if a.kind == "all" else a.kind):
        print(f"- [{r['day']}] ({r.get('brain')}, leak={r.get('parametric_leakage_risk')}) {r['lesson']}")


if __name__ == "__main__":
    main()
