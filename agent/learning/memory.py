"""Persistent, point-in-time memory: summaries of past evaluations, diagnoses and abstentions, stored as
'memory' records in the learning log. Retrieval for a run with cutoff C returns only records that existed
at C (available_at <= C), and they enter packets as evidence items labelled as past records, never as facts
about the present."""
from datetime import datetime

from ..core.pit import LeakageError
from .log import LearningLog

KINDS = ("past_evaluation", "past_diagnosis", "past_abstention", "past_experiment")


def remember(log: LearningLog, asset: str, kind: str, summary: str, refs: list, available_at: str | None = None) -> dict:
    if kind not in KINDS:
        raise ValueError(f"memory kind must be one of {KINDS}")
    at = available_at or log.now().isoformat()
    if datetime.fromisoformat(at).tzinfo is None:
        raise ValueError("available_at must carry an offset")
    n = len(log.entries("memory")) + 1
    return log.append("memory", {"memory_id": f"MEM-{n:05d}", "asset": asset, "kind": kind, "summary": summary,
                                 "refs": list(refs), "available_at": at})


def recall(log: LearningLog, cutoff: str, asset: str | None = None, k: int = 10) -> list[dict]:
    c = datetime.fromisoformat(cutoff)
    if c.tzinfo is None:
        raise ValueError("cutoff must carry an offset")
    out = [m for m in log.entries("memory") if datetime.fromisoformat(m["available_at"]) <= c
           and (asset is None or m["asset"] in (asset, "*"))]
    out.sort(key=lambda m: (m["available_at"], m["memory_id"]), reverse=True)
    for m in out:
        if datetime.fromisoformat(m["available_at"]) > c:
            raise LeakageError(m["memory_id"])
    return out[:k]


def as_evidence(memories: list[dict]) -> list[dict]:
    return [{"evidence_id": f"E:memory:{m['memory_id']}", "kind": "memory", "sources": ["internal"],
             "available_at": m["available_at"],
             "content": {"label": "PAST RECORD (not a statement about the present)", "kind": m["kind"], "asset": m["asset"],
                         "summary": m["summary"], "refs": m["refs"], "recorded_at": m["available_at"]}} for m in memories]
