"""Append-only session log for one DAC day (D-129).

The debate ledger plus the frozen packet are the source of truth. A second
veredicto for the same day is not written: the same fingerprint is a no-op,
and a different fingerprint is a conflict.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def append_veredicto(debate_dir: Path, body: str, *, writer: str = "ORQ") -> dict:
    """Record 90_veredicto.json once per day fingerprint. Does not rewrite earlier lines."""
    debate_dir = Path(debate_dir)
    debate_dir.mkdir(parents=True, exist_ok=True)
    path = debate_dir / "ledger.jsonl"
    digest = _sha(body)
    rows = _rows(path)
    for row in rows:
        if row.get("file") in ("90_veredicto.md", "90_veredicto.json"):
            if row.get("sha256") == digest:
                return {"status": "noop", "sha256": digest}
            return {"status": "conflict", "sha256": digest, "existing": row.get("sha256")}
    prev = "0" * 64
    if rows:
        prev = rows[-1].get("chain") or rows[-1].get("sha256") or prev
    rec = {
        "file": "90_veredicto.json",
        "sha256": digest,
        "prev": prev,
        "writer": writer,
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    blob = json.dumps(rec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    rec["chain"] = hashlib.sha256(blob).hexdigest()
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(rec, sort_keys=True) + "\n")
    return {"status": "appended", "sha256": digest, "chain": rec["chain"]}
