#!/usr/bin/env python3
"""Print the end-of-run summary for one daily date (the content of the routine's message to Tiago).

usage: scripts/daily_summary.py --as-of YYYY-MM-DD [--base-dir DIR] [--json]
Reads only <base>/daily/<date>/manifest.json; never edits anything."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def summary(base: Path, as_of: str) -> dict:
    rd = base / "daily" / as_of
    mp = rd / "manifest.json"
    if not mp.exists():
        return {"as_of": as_of, "status": "no_manifest", "exit_code": None, "errors": [f"missing {mp}"]}
    m = json.loads(mp.read_text())
    inv = m.get("invocations", [])
    last = inv[-1] if inv else {}
    t = lambda s: datetime.fromisoformat(s) if s else None  # noqa: E731
    first_start, last_end = (t(inv[0]["started_at_lisbon"]), t(last["finished_at_lisbon"])) if inv else (None, None)
    pipeline_s = round(sum(i.get("wall_s") or 0 for i in inv), 1)
    span_s = round((last_end - first_start).total_seconds(), 1) if inv else None
    llm = m.get("llm") or {}
    fc = next((s for s in m.get("stages", []) if s["stage"] == "forecasts"), {})
    reg = [r for r in fc.get("results", []) if r[1] == "registered"]
    errs = []
    for i in inv:                                     # errors from every invocation, not only the last
        errs += [f"[invocation {i.get('n')}] {e}" for e in (i.get("errors") or []) if e]
    errs = errs[-5:]
    return {
        "as_of": as_of, "status": m.get("status"), "exit_code": last.get("exit_code"), "health": m.get("health"),
        "first_start_lisbon": inv[0]["started_at_lisbon"] if inv else None,
        "last_end_lisbon": last.get("finished_at_lisbon"), "invocations": len(inv),
        "duration_span_s": span_s, "pipeline_wall_s": pipeline_s,
        "host_answering_s": round(span_s - pipeline_s, 1) if span_s is not None else None,
        "cpu_s": round(sum(i.get("cpu_s") or 0 for i in inv), 2),
        "peak_rss_mb": max((i.get("peak_rss_mb") or 0 for i in inv), default=None),
        "network_requests": sum(((i.get("network") or {}).get("requests") or 0) for i in inv),
        "llm_requests_written": llm.get("requests_written"), "answered_by": llm.get("answered_by"),
        "system_abstentions": llm.get("system_abstentions"), "pending": llm.get("pending"),
        "rejected": llm.get("rejected"),
        "forecasts_registered_this_run": [r[2] for r in reg],
        "forecasts_already_registered": [r[2] for r in fc.get("results", []) if r[1] != "registered"],
        "analysis_record": m.get("analysis_record"), "sec_status": m.get("sec_status"),
        "report": str(rd / "report.md") if (rd / "report.md").exists() else None, "manifest": str(mp),
        "errors": errs, "tokens": "not measurable from the box; Usage % readable only by Tiago",
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--base-dir", default=str(ROOT))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    s = summary(Path(a.base_dir).resolve(), a.as_of)
    if a.json:
        print(json.dumps(s, indent=2, default=str))
    else:
        for k, v in s.items():
            print(f"{k}: {v}")
    return 0 if s["status"] != "no_manifest" else 1


if __name__ == "__main__":
    sys.exit(main())
