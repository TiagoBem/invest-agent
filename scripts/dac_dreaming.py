#!/usr/bin/env python3
"""Weekly dreaming job (D-131).

Reads recent debate folders and, when present, Alpaca ledger marks. Writes a
proposal under docs/proposals/ or learning/. Does not edit prompts, and does
not start the hist-sim runner.

ORQ cron text (do not enable the hist-sim drain from this job):
  0 18 * * 6  python3 scripts/dac_dreaming.py --debate debate --out docs/proposals --days 5 \
                 --hist-lessons studies/historical_sim/advanced_lived/lessons.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _allowed(out_dir: Path) -> None:
    parts = set(out_dir.parts)
    if "proposals" not in parts and "learning" not in parts:
        raise ValueError("dreaming proposals write only under docs/proposals or learning")


def _day_notes(day: Path) -> list[str]:
    notes = []
    status = day / "status.json"
    if status.exists():
        try:
            doc = json.loads(status.read_text(encoding="utf-8"))
            notes.append(f"status {doc.get('status')}")
        except json.JSONDecodeError:
            notes.append("status.json is not JSON")
    else:
        notes.append("no status.json")
    for name in ("90_veredicto.json", "90_veredicto.md"):
        if (day / name).exists():
            notes.append(f"has {name}")
    return notes


def _pnl_anchor(ledger: Path | None) -> str:
    if ledger is None or not ledger.exists():
        return "No Alpaca ledger path was supplied, so there is no P&L anchor."
    marks = 0
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("record_type") == "mark":
            marks += 1
    return f"Alpaca ledger mark rows: {marks}. Levels are not copied into this proposal."


def hist_sim_section(lessons: Path | None, n_days: int = 60) -> list[str]:
    """D-141: read the lived hist-sim lessons tail (read-only) into proposal bullets. Applies nothing."""
    if lessons is None:
        return []
    out = ["", "## Lived hist-sim lessons (read-only)"]
    if not lessons.exists():
        return out + [f"- `{lessons}` is absent; nothing read."]
    days, cons = [], []
    for line in lessons.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("record_type") == "day":
            days.append(rec)
        elif rec.get("record_type") == "consolidated":
            cons.append(rec)
    days = days[-n_days:]
    if not days:
        return out + ["- No day records."]
    from collections import Counter
    fan = Counter((d.get("fan_in") or {}).get("status", "pre_D141") for d in days)
    reasons = Counter(r.split(":")[0] for d in days for r in (d.get("fan_in") or {}).get("reasons") or [])
    gaps = Counter(g for d in days for g in d.get("gaps") or [])
    broke = Counter()
    for d in days:
        for s in d.get("settled") or []:
            note = s.get("broken_inference_note") or ""
            if note.startswith("inference broke at "):
                broke[f"{s.get('series')}:{note.split(':')[0][len('inference broke at '):]}"] += 1
    out.append(f"- Window: {days[0].get('day')} .. {days[-1].get('day')} ({len(days)} days). Fan-in: {dict(fan)}.")
    if reasons:
        out.append(f"- DEGRADED reasons: {dict(reasons.most_common(5))}. Proposal: add the top reason to the host checklist.")
    if gaps:
        out.append(f"- Most frequent gaps: {dict(gaps.most_common(5))}. Proposal: decide whether a free PIT source can close one; otherwise keep it named.")
    if broke:
        out.append(f"- Where inference broke most: {dict(broke.most_common(5))}. Proposal: one ADV catalogue line per repeated break, after review.")
    if cons:
        out.append(f"- Last consolidated line: {str(cons[-1].get('lesson'))[:400]}")
    out.append("- These bullets are text to review, not facts for a live packet, and change no prompt.")
    return out


def build_proposal(debate_root: Path, n: int = 5, ledger: Path | None = None,
                   hist_lessons: Path | None = None) -> str:
    days = []
    if debate_root.exists():
        days = sorted(p for p in debate_root.iterdir() if p.is_dir())[-n:]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        f"# Dreaming proposal {stamp}",
        "",
        "Status: proposal only. This file does not change a live prompt, a schema, or a role brief.",
        "Review gate: a person accepts or discards each bullet. Nothing here is auto-applied.",
        "Hist-sim: this job does not resume a paused_quota runner and does not drain the host queue.",
        "",
        _pnl_anchor(ledger),
        "",
        "## Days read",
    ]
    if not days:
        lines.append("- No debate day folders were present.")
    for day in days:
        lines.append(f"- `{day.name}`: " + "; ".join(_day_notes(day)))
    lines.extend([
        "",
        "## Proposed edits (not applied)",
        "- If several days are DEGRADED for the same missing artifact, add that artifact to the ORQ checklist.",
        "- If ADV critiques cite a repeated failure, add one line to debate/catalogo_objecoes.md after review.",
        "- If a tool-printed number was paraphrased in a veredicto, replace the paraphrase with the printed line.",
    ])
    lines.extend(hist_sim_section(hist_lessons))
    lines.append("")
    return "\n".join(lines)


def write_proposal(debate_root: Path, out_dir: Path, n: int = 5, ledger: Path | None = None,
                   hist_lessons: Path | None = None) -> Path:
    out_dir = Path(out_dir)
    _allowed(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = out_dir / f"DREAM_{stamp}.md"
    path.write_text(build_proposal(debate_root, n=n, ledger=ledger, hist_lessons=hist_lessons), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write a dreaming proposal. Does not apply it.")
    parser.add_argument("--debate", default="debate")
    parser.add_argument("--out", default="docs/proposals")
    parser.add_argument("--days", type=int, default=5)
    parser.add_argument("--ledger", default=None)
    parser.add_argument("--hist-lessons", default=None,
                        help="lived hist-sim lessons.jsonl to read (read-only), e.g. "
                             "studies/historical_sim/advanced_lived/lessons.jsonl")
    args = parser.parse_args(argv)
    path = write_proposal(Path(args.debate), Path(args.out), n=args.days,
                          ledger=Path(args.ledger) if args.ledger else None,
                          hist_lessons=Path(args.hist_lessons) if args.hist_lessons else None)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
