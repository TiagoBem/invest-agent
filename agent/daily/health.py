"""Health check for a daily run: chains verify, queue state, fetch failures, data staleness, report lint."""
import json
from datetime import date
from pathlib import Path

from ..common import hashchain


def _verify(path):
    p = Path(path)
    if not p.exists():
        return {"path": str(p), "ok": None, "detail": "absent"}
    try:
        r = hashchain.verify(p)
        return {"path": str(p), "ok": r.ok, "detail": r.as_dict()}
    except Exception as e:
        return {"path": str(p), "ok": False, "detail": f"{type(e).__name__}: {e}"}


def check(base, inputs, run_status, pending_ids, queue_dir, lint_problems, latest_dates) -> dict:
    base = Path(base)
    checks = {"chains": [_verify(base / "registry/registry.jsonl"), _verify(base / "learning/learning.jsonl"),
                         _verify(base / "data/snapshots/manifest.jsonl")]}
    q = Path(queue_dir) if queue_dir else None
    unanswered = [r for r in pending_ids if q and not (q / "responses" / f"{r}.json").exists()]
    checks["queue"] = {"pending": pending_ids, "unanswered": unanswered}
    checks["fetch_failures"] = [f["source_key"] for f in inputs["fetch_failures"]]
    stale = {}
    for k, d in latest_dates.items():
        if d is None:
            stale[k] = "no observation"
        elif (date.fromisoformat(inputs["as_of"]) - date.fromisoformat(d)).days > 5:
            stale[k] = f"latest {d}"
    checks["stale"] = stale
    checks["report_lint"] = lint_problems
    failed = any(c["ok"] is False for c in checks["chains"]) or bool(lint_problems)
    degraded = bool(unanswered or checks["fetch_failures"] or stale or run_status != "complete")
    return {"status": "failed" if failed else "degraded" if degraded else "ok", "checks": checks}


def write(path, h):
    Path(path).write_text(json.dumps(h, indent=2, sort_keys=True, default=str))
