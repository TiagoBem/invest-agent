#!/usr/bin/env python3
"""Alpaca PAPER daily cycle (D-101, protocol 002 in D-113). Paper account only; idempotent; safe to re-run.

  .venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --dry-run
  .venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --submit
  .venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --session-phase midday --dry-run
  .venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --session-phase close --submit

Without --submit it behaves as --dry-run (read-only: writes nothing, including no kill file).
Default protocol is 001 (docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md).
Protocol 002 (docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md) is opt-in.
Day 1: dry-run, read the plan, then --submit. There is no live-trading host.
Exit codes: 0 ok, 2 kill switch active or triggered, 3 guard/integrity refusal. Never prints credentials."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.broker import guard  # noqa: E402
from agent.broker.cycle import Cycle  # noqa: E402
from agent.common.hashchain import IntegrityError  # noqa: E402


def main(argv=None):
    a = argparse.ArgumentParser()
    g = a.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="read-only (default)")
    g.add_argument("--submit", action="store_true", help="send limit orders to the Alpaca PAPER account")
    a.add_argument("--json", action="store_true", help="also print the machine-readable result")
    a.add_argument("--protocol", choices=("001", "002"), default="001",
                   help="001 frozen basket (default); 002 aggressive growth")
    a.add_argument("--session-phase", choices=("auto", "open", "midday", "close"), default="auto",
                   help="002 auto: pre_open/open may buy; midday and close are exit-only")
    a.add_argument("--debate-dir", default=None, help="directory with orders_intent.json (default debate/<Lisbon date>)")
    x = a.parse_args(argv)
    try:
        out = Cycle(submit=bool(x.submit), protocol=x.protocol, session_phase=x.session_phase, debate_dir=x.debate_dir).run()
    except (guard.LiveEndpointRefused, guard.BrokerGuardError, IntegrityError) as e:
        print(f"alpaca_daily_cycle: REFUSED: {guard.redact(str(e))}", file=sys.stderr)
        return 3
    print(out["summary_md"])
    if x.json:
        print(json.dumps({k: out[k] for k in ("session", "mode", "equity", "cash", "dd", "benchmark", "results", "blocked", "recon", "log", "killed")},
                         default=str, indent=1))
    return 2 if out.get("killed") else 0


if __name__ == "__main__":
    sys.exit(main())
