"""Append-only JSONL with a SHA-256 hash chain. TAMPER-EVIDENT, NOT IMMUTABLE.

Provenance: adapted from /workspace/invest-research/collector/ledger.py
(pilot repo commit 4223a50e7c0a101d528f7adb48a66cbc9fdc38a6).
Changes: generic (no schema_version injection by default), file lock on append.
"""
import fcntl
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

GENESIS_PREV_HASH = "0" * 64


def canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def compute_entry_hash(entry: dict) -> str:
    return sha256_hex(canonical_json({k: v for k, v in entry.items() if k != "entry_hash"}))


@dataclass
class VerifyResult:
    ok: bool
    entries: int
    first_broken_index: int | None
    reason: str | None
    head_hash: str | None

    def as_dict(self):
        return dict(self.__dict__)


def verify(path: Path) -> VerifyResult:
    path = Path(path)
    if not path.exists():
        return VerifyResult(True, 0, None, None, None)
    data = path.read_bytes()
    prev, n = GENESIS_PREV_HASH, 0
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines = lines[:-1]
    for i, line in enumerate(lines):
        try:
            e = json.loads(line)
        except ValueError as ex:
            return VerifyResult(False, n, i, f"invalid JSON: {ex}", None)
        if not isinstance(e, dict):
            return VerifyResult(False, n, i, "entry is not an object", None)
        if e.get("index") != i:
            return VerifyResult(False, n, i, f"index {e.get('index')!r} != position {i}", None)
        if e.get("prev_hash") != prev:
            return VerifyResult(False, n, i, "prev_hash does not match previous entry_hash", None)
        if compute_entry_hash(e) != e.get("entry_hash"):
            return VerifyResult(False, n, i, "entry_hash does not match entry content", None)
        prev, n = e["entry_hash"], n + 1
    if data and not data.endswith(b"\n"):
        return VerifyResult(False, n, max(n - 1, 0), "file does not end with newline (partial write?)", None)
    return VerifyResult(True, n, None, None, prev if n else None)


def read_entries(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text("utf-8").splitlines() if l.strip()]


class IntegrityError(Exception):
    pass


def append(path: Path, payload: dict) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        v = verify(path)
        if not v.ok:
            raise IntegrityError(f"refusing to append: index {v.first_broken_index}: {v.reason}")
        entry = {k: val for k, val in payload.items() if k not in ("entry_hash",)}
        entry["index"] = v.entries
        entry["prev_hash"] = v.head_hash or GENESIS_PREV_HASH
        entry["entry_hash"] = compute_entry_hash(entry)
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, canonical_json(entry) + b"\n")
            os.fsync(fd)
        finally:
            os.close(fd)
    return entry
