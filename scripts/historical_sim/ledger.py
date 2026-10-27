"""Append-only experience ledger. Orchestrator outcomes live on the week they become knowable.

agent_view(as_of) returns only week records at or before as_of, so a later settlement
is not visible early. The file is the orchestrator's store; readers must use agent_view.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from agent.common import hashchain


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def entries(self) -> list[dict]:
        return hashchain.read_entries(self.path) if self.path.exists() else []

    def append(self, rec: dict) -> dict:
        return hashchain.append(self.path, rec)

    def verify(self):
        return hashchain.verify(self.path)

    def weeks(self) -> list[dict]:
        return [e for e in self.entries() if e.get("record_type") == "week"]

    def days(self) -> list[dict]:
        return [e for e in self.entries() if e.get("record_type") == "day"]


def _parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def agent_view(entries: list[dict], as_of: datetime) -> list[dict]:
    """Weeks whose as-of is <= the clock, with settlements already on those weeks only."""
    out = []
    for e in entries:
        if e.get("record_type") not in ("week", "day"):
            continue
        if _parse(e["as_of"]) <= as_of:
            out.append(e)
    return out
