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
