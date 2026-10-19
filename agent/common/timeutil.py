"""Provenance: adapted from /workspace/invest-research/collector/timeutil.py
(pilot repo commit 4223a50e7c0a101d528f7adb48a66cbc9fdc38a6). Unchanged logic."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

LISBON = ZoneInfo("Europe/Lisbon")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def iso_lisbon(dt: datetime) -> str:
    return dt.astimezone(LISBON).isoformat(timespec="seconds")


def lisbon_date(dt: datetime) -> date:
    return dt.astimezone(LISBON).date()
