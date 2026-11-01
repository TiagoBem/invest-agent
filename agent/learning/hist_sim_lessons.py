"""Lessons from the historical sim, readable before either advanced run finishes.

Two trees, never mixed on write:

- ``studies/historical_sim/advanced/lessons.jsonl`` is the rule_dac_v1 baseline
  (plain JSONL, ``record_type`` ``day`` or ``consolidated``). Do not rewrite it.
- ``studies/historical_sim/advanced_lived/lessons.jsonl`` is the lived file-queue
  pass (hash chain, ``record_type`` ``lesson``).

``lessons_for_paper(..., root="auto")`` keeps the latest lived lesson for a day
when one exists, otherwise the rule day lesson. Consolidated rows stay with the
rule file unless the lived file has some. ``available_at`` is the session as-of
(the rule file's ``as_of`` when it has no ``available_at``). A paper decision at
cutoff C may use only rows with ``available_at`` <= C.

Pass ``path`` to read one file exactly, with no merge and no latest-per-day collapse.
That is what the runner uses when it counts rows in the lived chain.

This module does not place orders and does not import either sim runner.

    from agent.learning.hist_sim_lessons import lessons_for_paper
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..common import hashchain

REPO = Path(__file__).resolve().parents[2]
STUDIES = REPO / "studies" / "historical_sim"
RULE_DIR = STUDIES / "advanced"
LIVED_DIR = STUDIES / "advanced_lived"
RULE_LESSONS = RULE_DIR / "lessons.jsonl"
LIVED_LESSONS = LIVED_DIR / "lessons.jsonl"
RULE_PROGRESS = RULE_DIR / "progress_advanced.json"
LIVED_PROGRESS = LIVED_DIR / "progress_advanced.json"
DEFAULT_PATH = LIVED_LESSONS
ROOTS = ("auto", "advanced", "advanced_lived")


def _parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _is_hashchain(rows: list[dict]) -> bool:
    return bool(rows) and "entry_hash" in rows[0] and "prev_hash" in rows[0]


def _load_file(path: Path) -> list[dict]:
    """Hash-chained lived lessons, or every object in a plain rule JSONL file."""
    rows = _read_jsonl(path)
    if _is_hashchain(rows):
        return [e for e in rows if e.get("record_type") == "lesson"]
    return rows


def _day_key(rec: dict) -> str | None:
    if rec.get("day") and rec.get("record_type") != "consolidated":
        return str(rec["day"])[:10]
    if rec.get("as_of"):
        return str(rec["as_of"])[:10]
    if rec.get("day"):
        return str(rec["day"])[:10]
    return None


def _latest_per_day(rows: list[dict]) -> list[dict]:
    order: list[str] = []
    by: dict[str, dict] = {}
    for rec in rows:
        key = _day_key(rec)
        if key is None:
            continue
        if key not in by:
            order.append(key)
        by[key] = rec
    return [by[k] for k in order]


def _with_source(rec: dict, source_root: str) -> dict:
    out = dict(rec)
    out["source_root"] = source_root
    if not out.get("available_at"):
        if out.get("as_of"):
            out["available_at"] = out["as_of"]
        elif out.get("day"):
            out["available_at"] = f"{str(out['day'])[:10]}T21:00:00Z"
    return out


def _pair(root: str, rule_path: Path | None, lived_path: Path | None) -> tuple[Path | None, Path | None]:
    if root not in ROOTS:
        raise ValueError(f"root must be one of {', '.join(ROOTS)}; got {root!r}")
    rule = Path(rule_path) if rule_path else RULE_LESSONS
    lived = Path(lived_path) if lived_path else LIVED_LESSONS
    if root == "advanced":
        return rule, None
    if root == "advanced_lived":
        return None, lived
    return rule, lived


def _merged(rule_path: Path | None, lived_path: Path | None) -> list[dict]:
    lived_rows = []
    if lived_path is not None:
        lived_rows = [_with_source(r, "advanced_lived") for r in _load_file(lived_path)]
    rule_rows = []
    if rule_path is not None:
        rule_rows = [_with_source(r, "advanced") for r in _load_file(rule_path)]
    lived_days = _latest_per_day([r for r in lived_rows if r.get("record_type") != "consolidated"])
    lived_keys = {_day_key(r) for r in lived_days}
    rule_days = [
        r for r in _latest_per_day([r for r in rule_rows if r.get("record_type") == "day"])
        if _day_key(r) not in lived_keys
    ]
    days = lived_days + rule_days
    days.sort(key=lambda r: _day_key(r) or "")
    lived_cons = [r for r in lived_rows if r.get("record_type") == "consolidated"]
    rule_cons = [r for r in rule_rows if r.get("record_type") == "consolidated"]
    cons = lived_cons or rule_cons
    cons.sort(key=lambda r: (str(r.get("month") or ""), str(r.get("day") or "")))
    return days + cons


def read_lessons(path: Path | None = None, *, root: str = "auto",
                 rule_path: Path | None = None, lived_path: Path | None = None) -> list[dict]:
    """One file when ``path`` is set. Otherwise the tree named by ``root``.

    ``auto`` is the morning-routine view: latest lived lesson per day, else the
    rule day lesson, plus consolidated rows. ``advanced`` and ``advanced_lived``
    read only that tree (lived rows collapsed to the latest per day).
    """
    if path is not None:
        return _load_file(Path(path))
    rule, lived = _pair(root, rule_path, lived_path)
    if root == "advanced_lived":
        rows = _merged(None, lived)
        return [r for r in rows if r.get("record_type") != "consolidated"]
    if root == "advanced":
        return _merged(rule, None)
    return _merged(rule, lived)


def lessons_for_paper(as_of: datetime | None = None, path: Path | None = None, *,
                      root: str = "auto", rule_path: Path | None = None,
                      lived_path: Path | None = None) -> list[dict]:
    """Lessons usable at as_of. None returns every lesson already selected on disk."""
    rows = read_lessons(path, root=root, rule_path=rule_path, lived_path=lived_path)
    if as_of is None:
        return rows
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    kept = []
    for e in rows:
        stamp = e.get("available_at") or e.get("as_of")
        if not stamp:
            continue
        if _parse(str(stamp)) <= as_of:
            kept.append(e)
    return kept


def role_intelligence(role: str, as_of: datetime | None = None, *, root: str = "auto") -> dict:
    """Standing rules plus lesson lines already on disk. Does not invent a hit rate.

    Lived rows win over rule rows for the same day (root=auto), which is the
    morning read. The rules are the same text every role receives.
    """
    from ..debate.role_rules import rules_for
    rows = lessons_for_paper(as_of, root=root)
    lines = []
    for row in rows:
        text = row.get("lesson")
        if isinstance(text, str) and text.strip():
            lines.append(text.strip())
    return {"role": role, "rules": rules_for(role), "lessons": lines[-5:], "n_lessons": len(lines),
            "hit_rate": None}


def append_lesson(path: Path, rec: dict, *, supersede: bool = False) -> dict | None:
    """Append one lived lesson.

    The same as_of a second time is a no-op so a resume does not duplicate it.
    ``supersede=True`` appends another row for that as_of (a retry of
    debate_timeout / debate_malformed / debate_unavailable). Readers that merge
    trees keep the latest row. The hash chain is not rewritten.
    """
    path = Path(path)
    if not supersede:
        have = {e.get("as_of") for e in read_lessons(path)}
        if rec.get("as_of") in have:
            return None
    payload = dict(rec)
    payload["record_type"] = "lesson"
    return hashchain.append(path, payload)
