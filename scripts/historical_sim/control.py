"""Lived hist-sim pause gate (D-129).

A status file with phase paused_quota blocks the runner. The file is not rewritten.
"""
from __future__ import annotations

import json
from pathlib import Path


def assert_resume_allowed(path: Path) -> None:
    """Raise when the lived pass is paused. Do not create or modify the status file."""
    path = Path(path)
    if not path.exists():
        return
    raw = path.read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"control status is not JSON: {exc}") from exc
    if isinstance(doc, dict) and doc.get("phase") == "paused_quota":
        raise RuntimeError(
            "hist-sim lived runner is paused_quota; refusing to resume; control/status.json was not modified"
        )


# D-134: two lived writers exist after the PR #3 integration.
#   host_queue  -> scripts/historical_sim/advanced.py --out-dir ... --host-queue ...   (private tree, 1accedb;
#                  writes state.json + decisions.jsonl + lessons.jsonl + progress_advanced.json + host_queue/)
#   file_queue  -> scripts/historical_sim/advanced_batch.py / run_advanced.sh            (PR #3, 9657de1;
#                  writes ledger_advanced.jsonl (hash chain) + lessons.jsonl + progress_advanced.json + debate_queue/)
# Both default to studies/historical_sim/advanced_lived/ and share two file names with different schemas.
# A directory belongs to whichever writer touched it first; the other writer refuses it.
HOST_QUEUE_MARKERS = ("state.json", "decisions.jsonl")
FILE_QUEUE_MARKERS = ("ledger_advanced.jsonl",)
WRITERS = ("host_queue", "file_queue")


def lived_writer(directory: Path) -> str | None:
    """Return which lived writer already owns ``directory`` (``host_queue``, ``file_queue``) or None."""
    directory = Path(directory)
    host = any((directory / name).exists() for name in HOST_QUEUE_MARKERS)
    fileq = any((directory / name).exists() for name in FILE_QUEUE_MARKERS)
    if host and fileq:
        return "mixed"
    if host:
        return "host_queue"
    if fileq:
        return "file_queue"
    return None


def assert_single_writer(directory: Path, writer: str) -> None:
    """Refuse to write a lived directory that the other runner already owns. Reads only."""
    if writer not in WRITERS:
        raise ValueError(f"unknown lived writer {writer!r}")
    owner = lived_writer(directory)
    if owner is None or owner == writer:
        return
    raise RuntimeError(
        f"{directory} is owned by the {owner} lived writer; refusing to write it as {writer}. "
        "Use a separate --out-dir / --studies-dir (D-134: one directory, one writer; lessons.jsonl and "
        "progress_advanced.json schemas differ between the two runners)."
    )
