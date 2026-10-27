"""Lessons written by the advanced historical sim, readable before that run finishes.

`available_at` is the session as-of. A paper decision at cutoff C may use only rows with
`available_at` <= C. This module does not place orders and does not import the sim runner.

    from agent.learning.hist_sim_lessons import lessons_for_paper
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from ..common import hashchain

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "studies" / "historical_sim" / "lessons.jsonl"


def _parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def read_lessons(path: Path | None = None) -> list[dict]:
    path = Path(path or DEFAULT_PATH)
    if not path.exists():
        return []
    return [e for e in hashchain.read_entries(path) if e.get("record_type") == "lesson"]


def lessons_for_paper(as_of: datetime | None = None, path: Path | None = None) -> list[dict]:
    """Lessons usable at as_of. None returns every lesson already on disk."""
    rows = read_lessons(path)
    if as_of is None:
        return rows
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    return [e for e in rows if _parse(e["available_at"]) <= as_of]


def append_lesson(path: Path, rec: dict) -> dict | None:
    """Append one lesson. The same as_of a second time is a no-op so a resume does not duplicate it."""
    path = Path(path)
    have = {e.get("as_of") for e in read_lessons(path)}
    if rec.get("as_of") in have:
        return None
    payload = dict(rec)
    payload["record_type"] = "lesson"
    return hashchain.append(path, payload)
