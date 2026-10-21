"""Error-learning statistics: failure rates per module / source / signal family / forecast type, computed from the
project's own append-only records (real data as it accrues; tests use labelled synthetic records)."""
import json
from collections import Counter, defaultdict
from pathlib import Path

from ..common import hashchain


def _read(p):
    p = Path(p)
    return hashchain.read_entries(p) if p.exists() else []


def source_failures(manifests: list) -> dict:
    out = defaultdict(Counter)
    for m in manifests:
        for e in _read(m):
            if e.get("record_type") != "snapshot":
                continue
            src = e["source_key"].split(":")[0]
            out[src]["requests"] += 1
            if e.get("status") != "ok":
                out[src][f"fail:{e.get('status')}:{e.get('http_status')}"] += 1
    return {k: dict(v) for k, v in out.items()}


def hypothesis_outcomes(registry_path) -> dict:
    es = _read(registry_path)
    fam = {e["hypothesis_id"]: e["family"] for e in es if e["record_type"] == "hypothesis"}
    out = defaultdict(Counter)
    for e in es:
        f = fam.get(e.get("hypothesis_id"), "?")
        if e["record_type"] == "hypothesis":
            out[f]["registered"] += 1
        elif e["record_type"] == "trial":
            out[f]["trials"] += 1
        elif e["record_type"] == "verdict":
            out[f][f"verdict:{e['verdict']}"] += 1
            for g in e["detail"].get("failed_gates", []):
                out[f][f"failed:{g}"] += 1
        elif e["record_type"] == "holdout_result":
            out[f]["holdout_pass" if e["passed"] else "holdout_fail"] += 1
    return {k: dict(v) for k, v in out.items()}


def forecast_outcomes(learning_log) -> dict:
    out = defaultdict(Counter)
    for e in _read(learning_log):
        rt = e.get("record_type", "?")
        key = e.get("forecast_type") or e.get("experiment_id") or e.get("kind") or "?"
        out[rt][str(key)[:40]] += 1
    return {k: dict(v) for k, v in out.items()}


def daily_failures(daily_dir) -> dict:
    out = Counter()
    for m in sorted(Path(daily_dir).glob("20*/manifest.json")):
        d = json.loads(m.read_text())
        for inv in d.get("invocations", []):
            out[f"exit:{inv.get('exit_code')}"] += 1
        for k, v in (d.get("stages") or {}).items():
            if isinstance(v, dict) and v.get("status") not in (None, "ok", "complete"):
                out[f"stage:{k}:{v.get('status')}"] += 1
    return dict(out)


def table(root: Path) -> dict:
    return {"sources": source_failures([root / "data/snapshots/manifest.jsonl", root / "studies/data/snapshots/manifest.jsonl"]),
            "hypotheses": hypothesis_outcomes(root / "studies/hypotheses/registry.jsonl"),
            "learning": forecast_outcomes(root / "learning/learning.jsonl"),
            "daily": daily_failures(root / "daily")}
