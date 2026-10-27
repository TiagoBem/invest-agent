"""Append-only lessons the live paper routine can read before the advanced run finishes.

The reader the paper process imports is `agent.learning.hist_sim_lessons.lessons_for_paper`
(repo root on sys.path). This module is the same functions, for the sim runner.
"""
from __future__ import annotations

from pathlib import Path

from agent.learning.hist_sim_lessons import append_lesson, lessons_for_paper, read_lessons

from .clock import ADVANCED_LESSONS_NAME, STUDIES


def lessons_path(studies: Path | None = None) -> Path:
    return Path(studies or STUDIES) / ADVANCED_LESSONS_NAME


__all__ = ["append_lesson", "lessons_for_paper", "lessons_path", "read_lessons"]
