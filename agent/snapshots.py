"""Raw snapshot store with a hash-chained manifest.

Every external response the pipeline uses is stored byte-for-byte (gzip) under
data/snapshots/<source_key>/ and described by one manifest entry
(data/snapshots/manifest.jsonl): snapshot_id, source_key, url, retrieval time
(UTC + Lisbon), HTTP status, explicit status, sha256 of the uncompressed bytes,
size, path, error, licence decision. Writing is refused (LicenceError) for
sources whose contract does not permit storage (agent.core.contracts). Analyses reference snapshots by snapshot_id; loading
re-verifies the sha256.
"""
import gzip
import re
from pathlib import Path

from .common import hashchain
from .core import contracts as C
from .common.fetch import FetchResult, fetch as default_fetch
from .common.timeutil import iso_lisbon, iso_utc, now_utc


class SnapshotError(Exception):
    pass


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)


class SnapshotStore:
    def __init__(self, base: Path):
        self.base = Path(base)
        self.root = self.base / "data" / "snapshots"
        self.manifest = self.root / "manifest.jsonl"

    def fetch_and_store(self, source_key: str, url: str, ext: str, fetcher=default_fetch,
                        headers: dict | None = None, batch_id: str | None = None,
                        licence_override: str | None = None, **fetch_kwargs) -> dict:
        # Licence control: refuse BEFORE any network access if storage is not permitted.
        decision = C.require(C.source_id_for_key(source_key), "storage", licence_override)
        t = now_utc()
        try:
            fr: FetchResult = fetcher(url, headers=headers, **fetch_kwargs)
        except Exception as e:  # fetcher must never crash the pipeline
            fr = FetchResult(url, "network_error", None, None, f"fetcher crashed: {e}", 0, 0)
        rec = {
            "record_type": "snapshot", "source_key": source_key, "url": url,
            "retrieved_at_utc": iso_utc(t), "retrieved_at_lisbon": iso_lisbon(t),
            "http_status": fr.http_status, "status": fr.status, "error": fr.error,
            "attempts": fr.attempts, "elapsed_ms": fr.elapsed_ms,
            "sha256": None, "bytes": None, "path": None, "snapshot_id": None,
        }
        if batch_id:
            rec["batch_id"] = batch_id
        rec["licence_decision"] = decision
        if fr.body is not None:
            sha = hashchain.sha256_hex(fr.body)
            rel = Path("data/snapshots") / _safe(source_key) / f"{t.strftime('%Y%m%dT%H%M%SZ')}_{sha[:12]}.{ext}.gz"
            dest = self.base / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with gzip.GzipFile(dest, "wb", mtime=0) as gz:
                gz.write(fr.body)
            rec.update(sha256=sha, bytes=len(fr.body), path=str(rel),
                       snapshot_id=f"S:{_safe(source_key)}:{sha[:16]}")
        return hashchain.append(self.manifest, rec)

    def entries(self) -> list[dict]:
        return hashchain.read_entries(self.manifest)

    def get(self, snapshot_id: str) -> dict:
        """Identical bytes re-fetched later get the same snapshot_id; return the FIRST entry so that resolving an id is
        stable over time (reproducibility of pinned analyses)."""
        for e in self.entries():
            if e.get("snapshot_id") == snapshot_id:
                return e
        raise SnapshotError(f"unknown snapshot {snapshot_id}")

    def latest_ok(self, source_key: str) -> dict | None:
        for e in reversed(self.entries()):
            if e["source_key"] == source_key and e["status"] == "ok" and e.get("snapshot_id"):
                return e
        return None

    def load_bytes(self, entry: dict) -> bytes:
        p = self.base / entry["path"]
        if not p.exists():
            raise SnapshotError(f"snapshot file missing: {p}")
        b = gzip.decompress(p.read_bytes())
        if hashchain.sha256_hex(b) != entry["sha256"]:
            raise SnapshotError(f"sha256 mismatch for {entry['snapshot_id']}")
        return b

    def verify(self):
        return hashchain.verify(self.manifest)
