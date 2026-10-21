"""Hash-chained, append-only learning log (default learning/learning.jsonl).
Record types: diagnosis, experiment, experiment_result, promotion, active_config, monitor_check, memory."""
from datetime import datetime
from pathlib import Path

from ..common import hashchain
from ..common.timeutil import iso_lisbon, iso_utc, now_utc

RECORD_TYPES = ("diagnosis", "experiment", "experiment_result", "promotion", "active_config", "monitor_check", "memory")


class LearningError(Exception):
    pass


class LearningLog:
    def __init__(self, path: Path, clock=now_utc):
        self.path, self.clock = Path(path), clock

    def entries(self, record_type: str | None = None):
        es = hashchain.read_entries(self.path)
        return [e for e in es if record_type is None or e["record_type"] == record_type]

    def append(self, record_type: str, body: dict) -> dict:
        if record_type not in RECORD_TYPES:
            raise LearningError(f"unknown record type {record_type}")
        t = self.clock()
        rec = {"record_type": record_type, "created_at_utc": iso_utc(t), "created_at_lisbon": iso_lisbon(t)}
        rec.update(body)
        return hashchain.append(self.path, rec)

    def now(self) -> datetime:
        return self.clock()

    def verify(self):
        return hashchain.verify(self.path)
