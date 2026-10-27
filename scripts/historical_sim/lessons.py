"""Append-only lived lessons the paper routine can read before that run finishes.

The reader the paper process imports is `agent.learning.hist_sim_lessons.lessons_for_paper`
(repo root on sys.path, ``root="auto"``). Lived lessons win per day; otherwise the
rule_dac_v1 lesson under ``studies/historical_sim/advanced/`` is used. This module
re-exports those functions for the lived runner. It does not write the rule tree.
"""
from __future__ import annotations

from pathlib import Path

from agent.learning.hist_sim_lessons import append_lesson, lessons_for_paper, read_lessons

from .clock import ADVANCED_LESSONS_NAME, lived_studies_dir


def lessons_path(studies: Path | None = None) -> Path:
    return Path(studies or lived_studies_dir()) / ADVANCED_LESSONS_NAME


__all__ = ["append_lesson", "lessons_for_paper", "lessons_path", "read_lessons"]
