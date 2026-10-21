#!/usr/bin/env python3
"""Standalone opportunities research note (NOT the daily routine). Deterministic; reads pinned snapshots in
studies/ and (read-only) a daily run's bundle for the SEC screen.

  --fetch            refresh ECB 90-day FX into studies/ first (Treasury/Eurostat/BIS: see agent.studies.macro_data)
  --daily-bundle P   daily bundle to read the SEC screen from (default: latest daily/<date>/bundle.json)"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.studies import opportunities as O  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--daily-bundle")
    a = p.parse_args(argv)
    if a.fetch:
        e = O.fetch_fx()
        print("ecb fx", e["status"], e["http_status"])
    db = Path(a.daily_bundle) if a.daily_bundle else max((ROOT / "daily").glob("20*/bundle.json"), default=None)
    d = O.build(daily_bundle=db)
    day = d["cutoff_lisbon"][:10]
    out = ROOT / "reports" / f"opportunities_note_{day}"
    out.with_suffix(".md").write_text(O.render(d))
    out.with_suffix(".json").write_text(json.dumps(d, indent=1, sort_keys=True, default=str))
    print(out.with_suffix(".md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
