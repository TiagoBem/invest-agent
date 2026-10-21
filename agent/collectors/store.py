"""Append-only vintage store (JSON Lines), one directory per source:
    records.jsonl  every distinct (record_key, content_hash) ever seen, in collection order. Never rewritten.
                   A changed payload for an existing key is appended as a NEW vintage with `vintage` n+1 and
                   `supersedes` = previous content hash (retroactive revision); identical payloads are skipped.
    events.jsonl   run summaries, revisions, disappearances, format changes, validation failures (append-only)
    state.json     derived index (latest hash per key, fingerprints, last snapshot keys) - rebuildable from records
Writes are serialised with an fcntl lock."""
import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path


def default_base() -> Path:
    return Path(os.environ.get("INVEST_AGENT_COLLECT_DIR") or Path.home() / ".local/share/invest-agent/collections")


class VintageStore:
    def __init__(self, base: Path | None = None):
        self.base = Path(base or default_base())

    def _dir(self, source_id):
        d = self.base / source_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    @contextmanager
    def _locked(self, source_id):
        d = self._dir(source_id)
        with open(d / ".lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                yield d
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)

    def state(self, source_id):
        p = self._dir(source_id) / "state.json"
        return json.loads(p.read_text()) if p.exists() else {"latest": {}, "fingerprints": {}, "snapshot_keys": {}}

    def rebuild_state(self, source_id):
        st = {"latest": {}, "fingerprints": self.state(source_id).get("fingerprints", {}),
              "snapshot_keys": self.state(source_id).get("snapshot_keys", {})}
        for r in self.records(source_id):
            st["latest"][r["record_key"]] = {"hash": r["content_hash"], "vintage": r["vintage"]}
        return st

    def records(self, source_id):
        p = self._dir(source_id) / "records.jsonl"
        if not p.exists():
            return []
        return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]

    def events(self, source_id):
        p = self._dir(source_id) / "events.jsonl"
        return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []

    def check_fingerprint(self, source_id, endpoint, fp, detail, now):
        """-> None if unchanged/first seen, else the change event (also logged)."""
        with self._locked(source_id) as d:
            st = self.state(source_id)
            old = st["fingerprints"].get(endpoint)
            ev = None
            if old and old["fp"] != fp:
                added = sorted(set(detail) - set(old.get("detail", [])))[:50]
                removed = sorted(set(old.get("detail", [])) - set(detail))[:50]
                ev = {"type": "format_change", "endpoint": endpoint, "old": old["fp"], "new": fp,
                      "added": added, "removed": removed, "at_utc": now}
                self._append(d / "events.jsonl", [ev])
            st["fingerprints"][endpoint] = {"fp": fp, "detail": list(detail)[:500], "seen_utc": now}
            self._write_state(d, st)
            return ev

    def append(self, source_id, records, run_meta, snapshot_scope=None, now=None):
        """records: list of Record.to_dict(). snapshot_scope: if set, the records are a complete snapshot of that
        scope (e.g. a calendar); keys present last time but absent now are logged as 'disappeared'."""
        with self._locked(source_id) as d:
            st = self.state(source_id)
            new, revised, dup, out, evs = 0, 0, 0, [], []
            seen_batch = set()
            for r in records:
                k, h = r["record_key"], r["content_hash"]
                if (k, h) in seen_batch:
                    dup += 1; continue
                seen_batch.add((k, h))
                prev = st["latest"].get(k)
                if prev and prev["hash"] == h:
                    dup += 1; continue
                r = dict(r)
                r["vintage"] = (prev["vintage"] + 1) if prev else 1
                r["supersedes"] = prev["hash"] if prev else None
                if prev:
                    revised += 1
                    evs.append({"type": "revision", "record_key": k, "old": prev["hash"], "new": h,
                                "vintage": r["vintage"], "at_utc": r["collected_at_utc"]})
                else:
                    new += 1
                st["latest"][k] = {"hash": h, "vintage": r["vintage"]}
                out.append(r)
            disappeared = []
            if snapshot_scope:
                now_keys = sorted({r["record_key"] for r in records})
                before = set(st["snapshot_keys"].get(snapshot_scope, []))
                disappeared = sorted(before - set(now_keys))
                for k in disappeared:
                    evs.append({"type": "disappeared", "scope": snapshot_scope, "record_key": k, "at_utc": now})
                st["snapshot_keys"][snapshot_scope] = now_keys
            self._append(d / "records.jsonl", out)
            summary = {"type": "run", **run_meta, "new": new, "revised": revised, "duplicates_skipped": dup,
                       "disappeared": len(disappeared)}
            self._append(d / "events.jsonl", evs + [summary])
            self._write_state(d, st)
            return summary

    def log_event(self, source_id, ev):
        with self._locked(source_id) as d:
            self._append(d / "events.jsonl", [ev])

    @staticmethod
    def _append(p, rows):
        if not rows:
            return
        with open(p, "a") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
            f.flush(); os.fsync(f.fileno())

    @staticmethod
    def _write_state(d, st):
        tmp = d / "state.json.tmp"
        tmp.write_text(json.dumps(st, ensure_ascii=False))
        os.replace(tmp, d / "state.json")
