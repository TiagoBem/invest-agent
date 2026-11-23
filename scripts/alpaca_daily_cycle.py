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
D-169: every dry-run saves its plan to state/alpaca_plans/<date>_<protocol>_<phase>.json (runtime, gitignored).
--submit refuses any new order that the latest same-phase dry-run (<= 45 min old, clean) did not show, or whose
qty is more than 10% above the shown qty. Refused orders are listed as blocked; the cycle is then not marked
complete, so dry-run again and re-submit. Kill handling, sync, reconciliation and marks are never gated.
Exit codes: 0 ok, 2 kill switch active or triggered, 3 guard/integrity refusal, 4 submit refused unplanned orders.
Never prints credentials."""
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
    a.add_argument("--plan-dir", default=str(ROOT / "state" / "alpaca_plans"),
                   help="D-169 dry-run plan store (dry-run writes, submit checks)")
    x = a.parse_args(argv)
    try:
        out = Cycle(submit=bool(x.submit), protocol=x.protocol, session_phase=x.session_phase, debate_dir=x.debate_dir,
                    plan_dir=x.plan_dir).run()
    except (guard.LiveEndpointRefused, guard.BrokerGuardError, IntegrityError) as e:
        print(f"alpaca_daily_cycle: REFUSED: {guard.redact(str(e))}", file=sys.stderr)
        return 3
    print(out["summary_md"])
    if x.json:
        print(json.dumps({k: out[k] for k in ("session", "mode", "equity", "cash", "dd", "benchmark", "results", "blocked", "recon", "log", "killed")},
                         default=str, indent=1))
    if out.get("killed"):
        return 2
    if any(str(b.get("reason", "")).startswith("D-169 plan guard") for b in out.get("blocked") or []):
        print("alpaca_daily_cycle: D-169 plan guard refused orders not shown by the dry-run; "
              "run --dry-run again, read the plan, then --submit", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
