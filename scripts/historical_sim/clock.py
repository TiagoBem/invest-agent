"""As-of clock. Weeks advance only when a cycle finishes. Nothing waits on wall time."""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from agent.core.pit import LeakageError

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path(os.environ.get("HIST_SIM_CACHE", str(ROOT / "data-cache" / "historical_sim")))
STUDIES = Path(os.environ.get("HIST_SIM_STUDIES", str(ROOT / "studies" / "historical_sim")))

# Locked 27 Oct 2026: first US trading day after GDELT 1.0's nominal 1979-01-01 start.
# 1 Jan 1979 was a Monday and a US holiday (New Year's Day); the session opened Tuesday.
START = date(1979, 1, 2)
TARGET = date(2026, 10, 27)
FULL_MODE_FROM = date(2016, 12, 12)  # IEX HIST daily bars exist from this date; not before
RULES_VERSION = "hist-sim-2026-10-27.1"
# Lived daily mode. Separate files so a re-run cannot rewrite the weekly baseline
# or the rule_dac_v1 tree under studies/historical_sim/advanced/.
ADVANCED_START = date(2000, 1, 3)
ADVANCED_RULES = "hist-sim-advanced-lived-2026-10-27.2"
ADVANCED_VERSION = "hist-sim-advanced-lived-2026-10-27.2"
ADVANCED_LEDGER_NAME = "ledger_advanced.jsonl"
ADVANCED_PROGRESS_NAME = "progress_advanced.json"
ADVANCED_LESSONS_NAME = "lessons.jsonl"
ADVANCED_QUEUE_NAME = "debate_queue"
LIVED_DIR_NAME = "advanced_lived"
RULE_DIR_NAME = "advanced"
WEEKLY_BASELINE_NAMES = frozenset({"ledger.jsonl", "progress.json"})
# Statuses a later pass may reopen. ok and m0_gate_rejected stay frozen.
RETRYABLE_DEBATE_STATUSES = frozenset({"debate_timeout", "debate_malformed", "debate_unavailable"})
DECISIVE_DEBATE_STATUSES = frozenset({"ok", "m0_gate_rejected"})


def lived_studies_dir() -> Path:
    """Default output directory for the lived file-queue pass. Not the rule tree."""
    return STUDIES / LIVED_DIR_NAME

# Deadline the owner asked ORQ to judge reachability against (Lisbon = WET = UTC on this date).
LISBON_DEADLINE = datetime(2026, 10, 28, 7, 30, tzinfo=timezone.utc)


def as_of_dt(d: date) -> datetime:
    """Decision instant: 21:00 UTC, after a same-calendar-day 00:00 publication."""
    return datetime(d.year, d.month, d.day, 21, 0, tzinfo=timezone.utc)


def iter_weeks(start: date = START, target: date = TARGET):
    d = start
    while d <= target:
        yield d
        d += timedelta(days=7)


def week_count(start: date = START, target: date = TARGET) -> int:
    return sum(1 for _ in iter_weeks(start, target))


def mode_for(d: date) -> str:
    return "full" if d >= FULL_MODE_FROM else "reduced"


def next_month(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    m += 1
    if m == 13:
        y, m = y + 1, 1
    return f"{y:04d}-{m:02d}"


def single_stock_bar(as_of: datetime, symbol: str):
    """IEX single-name bars are allowed only in full mode, and only if a file exists.

    Returns None when the mode allows the lookup but no bar file is loaded.
    Raises LeakageError before 2016-12-12. Never invents a price.
    """
    if as_of.date() < FULL_MODE_FROM:
        raise LeakageError(f"single-stock price refused before {FULL_MODE_FROM.isoformat()} ({symbol})")
    return None
