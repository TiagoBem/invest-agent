#!/usr/bin/env python3
"""Nightly RF/XGB training for the live model-question channels (D-155).

Run after the US close and the evening data refresh (suggested 23:30 Lisbon, Sun-Thu). Writes
data-cache/ml_channels/<next trading day>.json with the same `channels` block the morning would build. The morning
uses it only when each candidate's made-day equals today's question made-day (agent.evaluation.model_questions.
precomputed_channels); otherwise ML is a labelled gap that morning. No network beyond the PIT cache refresh, no broker.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def next_session(d: date) -> date:
    from scripts.historical_sim.sessions import nyse_holidays
    d += timedelta(days=1)
    while d.weekday() >= 5 or d in nyse_holidays(d.year):
        d += timedelta(days=1)
    return d


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", help="morning date to precompute for (default: next NYSE session)")
    ap.add_argument("--refresh", action="store_true", help="refresh the free PIT cache first")
    a = ap.parse_args(argv)
    from agent.evaluation import model_questions as MQ
    from agent.evaluation.ml_channels import enabled_backends, live_channels
    as_of = a.as_of or next_session(date.today()).isoformat()
    t0 = time.time()
    if a.refresh:
        MQ.main(["--as-of", as_of, "--refresh", "--dry-run"])  # cache refresh; output ignored
    bl = MQ._bl()
    corpus = bl.load_corpus(MQ._cache())
    ch = live_channels(corpus, as_of, enabled_backends(context="live"), context="live", use_walk_cache=True)
    out = MQ.precomputed_dir()
    out.mkdir(parents=True, exist_ok=True)
    doc = {"as_of": as_of, "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "wall_s": round(time.time() - t0, 1), "channels": ch}
    (out / f"{as_of}.json").write_text(json.dumps(doc, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"as_of": as_of, "file": str(out / f"{as_of}.json"), "wall_s": doc["wall_s"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
