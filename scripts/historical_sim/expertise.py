"""Role dossiers and inject briefs for the lived pass and the paper team (D-132).

Every role receives the same standing rules. Stats are counts of lesson rows
already on disk. This module does not invent a hit rate and does not start the runner.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent.debate.role_rules import ROLES, rules_for

WORD_CAP = 800


def _words(text: str) -> int:
    return len(text.split())


def render_inject(role: str, n_lessons: int, recent: list[str]) -> str:
    quoted = []
    for line in recent[-3:]:
        words = str(line).split()
        quoted.append("- " + " ".join(words[:40]))
    recent_block = "\n".join(quoted) if quoted else "- none on disk"
    text = (
        f"# INJECT_{role}\n\n"
        f"Role: {role}. Lesson rows in the selected tree: {n_lessons}. "
        "That number is a file count, not a hit rate and not a forecast.\n\n"
        f"{rules_for(role)}\n"
        "Recent lesson lines (quoted from disk, truncated):\n"
        f"{recent_block}\n"
    )
    if _words(text) > WORD_CAP:
        text = "\n".join(text.splitlines()[:80]) + "\n"
    return text


def lesson_lines(rows: list[dict]) -> list[str]:
    out = []
    for row in rows:
        text = row.get("lesson")
        if isinstance(text, str) and text.strip():
            out.append(text.strip())
    return out


def write_injects(out_dir: Path, rows: list[dict] | None = None) -> dict:
    """Write INJECT_<ROLE>.md, <ROLE>.json and EXPERTISE_INDEX.md. Does not send anything."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = lesson_lines(rows or [])
    index = ["# Expertise index", "", "Rules: D-126 standing intelligence, identical for every role.",
             "Hit rates are not computed here.", ""]
    written = []
    for role in ROLES:
        body = render_inject(role, len(lines), lines)
        (out_dir / f"INJECT_{role}.md").write_text(body, encoding="utf-8")
        side = {"role": role, "n_lessons": len(lines), "hit_rate": None,
                "rules": "D-126", "invented": False}
        (out_dir / f"{role}.json").write_text(json.dumps(side, indent=1) + "\n", encoding="utf-8")
        (out_dir / f"{role}.md").write_text(body, encoding="utf-8")
        index.append(f"- {role}: lesson rows {len(lines)}; hit_rate not computed")
        written.append(role)
    (out_dir / "EXPERTISE_INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    return {"roles": written, "n_lessons": len(lines)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write role inject briefs. Does not start hist-sim.")
    parser.add_argument("--out", default="studies/historical_sim/advanced_lived/expertise")
    parser.add_argument("--lessons", default=None, help="optional lessons.jsonl to quote; missing file means zero rows")
    args = parser.parse_args(argv)
    rows = []
    if args.lessons:
        path = Path(args.lessons)
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rows.append(json.loads(line))
    write_injects(Path(args.out), rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
