#!/usr/bin/env python3
"""ALPACA-PAPER-001 daily cycle (D-101). Paper account only; idempotent; safe to re-run.

  .venv/bin/python scripts/alpaca_daily_cycle.py --dry-run     # read-only: shows the plan, writes nothing
  .venv/bin/python scripts/alpaca_daily_cycle.py --submit      # rebalance the PAPER account within the rules

Without a flag it behaves as --dry-run. Reads the newest report-v3 decisions (PAPER-v3-001 ledger, read-only),
rebalances within the pre-registered rules (docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md), reconciles fills and
writes a short pt-PT summary to reports/alpaca_paper/<Lisbon date>.md (submit mode) and stdout.
A second run for the same trading date and session phase only syncs fills / reconciles / marks (no new orders).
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
    x = a.parse_args(argv)
    try:
        out = Cycle(submit=bool(x.submit)).run()
    except (guard.LiveEndpointRefused, guard.BrokerGuardError, IntegrityError) as e:
        print(f"alpaca_daily_cycle: REFUSED: {guard.redact(str(e))}", file=sys.stderr)
        return 3
    print(out["summary_md"])
    if x.json:
        print(json.dumps({k: out[k] for k in ("session", "mode", "equity", "cash", "dd", "results", "blocked", "recon", "log", "killed")},
                         default=str, indent=1))
    return 2 if out.get("killed") else 0


if __name__ == "__main__":
    sys.exit(main())
