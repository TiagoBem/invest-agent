#!/usr/bin/env python3
"""Re-arm the Alpaca PAPER kill switch after an owner OK (docs/NEXT_AGENT_HANDOFF.md: remove the file and append a
`rearm` record with the reason). Refuses unless a read-only reconciliation (late fills and posted fees applied in
memory) is clean. Never submits orders.

  .venv/bin/python scripts/alpaca_rearm.py --reason "..."            # preview: recon only
  .venv/bin/python scripts/alpaca_rearm.py --reason "..." --apply    # append rearm + remove state/BROKER_KILL
Exit 0 ok, 3 refusal."""
import argparse
import fcntl
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.broker import guard  # noqa: E402
from agent.broker.cycle import Cycle  # noqa: E402
from agent.broker.ledger import BrokerLedger  # noqa: E402


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--reason", required=True, help="owner authorisation + cause, e.g. 'Tiago OK 28 Oct: D-117 fee fix'")
    a.add_argument("--apply", action="store_true")
    x = a.parse_args(argv)
    led = BrokerLedger()
    if not led.verify().ok:
        print("refused: broker ledger hash chain broken", file=sys.stderr)
        return 3
    cyc = Cycle(ledger=led, submit=False)
    acct = cyc.broker.account()
    rec = cyc.reconcile(acct, extra=cyc.sync_orders())
    st = led.state()
    print(json.dumps({"recon": rec, "kill_file": guard.kill_active(), "ledger_killed": st["killed"]}, indent=1, default=str))
    if not rec["ok"]:
        print("refused: reconciliation not clean; kill stays", file=sys.stderr)
        return 3
    if not x.apply:
        print("preview only; nothing written", file=sys.stderr)
        return 0
    with open(ROOT / "state" / "alpaca_cycle.lock", "w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("refused: an alpaca cycle is running", file=sys.stderr)
            return 3
        if st["killed"]:
            led.append({"record_type": "rearm", "reason": x.reason, "previous": st["killed"]})
        if guard.KILL_FILE.exists():
            guard.KILL_FILE.unlink()
    print("re-armed: rearm record appended, state/BROKER_KILL removed", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
