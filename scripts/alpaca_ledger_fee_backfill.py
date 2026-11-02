#!/usr/bin/env python3
"""One-time backfill of a USD-side crypto fee estimate for a fill booked before D-117 (Alpaca PAPER only).

Why: before D-117 a USD-quoted crypto SELL fill was booked without the fee Alpaca takes in USD, so ledger cash
stays above broker cash by ~0.25% of the notional until corrected (28 Oct ETH/USD sell, Δ≈4.12 USD -> BROKER_KILL).
The record appended is the same `cash_fee` estimate the cycle now writes at fill time; the posted CFEE activity
settles it later (no double count). This script NEVER touches state/BROKER_KILL and never submits orders.

  .venv/bin/python scripts/alpaca_ledger_fee_backfill.py --cid ia-e6bbb923ca24df4d5c12c4b0f5729            # preview
  .venv/bin/python scripts/alpaca_ledger_fee_backfill.py --cid ia-e6bbb923ca24df4d5c12c4b0f5729 --apply    # append

Preview is read-only (paper GET account/positions/activities). Exit 0 ok, 3 refusal."""
import argparse
import fcntl
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.broker import guard  # noqa: E402
from agent.broker.cycle import Cycle, fee_estimate_record  # noqa: E402
from agent.broker.ledger import BrokerLedger  # noqa: E402


def build(ledger: BrokerLedger, cid: str) -> dict:
    st = ledger.state()
    if cid in st["fee_estimate_cids"]:
        raise SystemExit(f"refused: a cash_fee estimate for {cid} is already in the ledger")
    fills = [e for e in ledger.entries() if e["record_type"] == "fill" and e["cid"] == cid]
    if not fills:
        raise SystemExit(f"refused: no fill for {cid}")
    f0 = fills[0]
    if f0["side"] != "sell" or not f0["symbol"].upper().endswith("/USD"):
        raise SystemExit(f"refused: {cid} is not a USD-quoted crypto sell ({f0['symbol']} {f0['side']})")
    notional = sum(e["qty"] * e["price"] for e in fills)
    rec = fee_estimate_record(cid, f0["symbol"], notional, f0.get("broker_filled_at"), source="backfill D-117")
    rec["note"] = "one-time backfill: fill booked before D-117 without the USD-side Alpaca crypto fee"
    return rec


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--cid", required=True)
    a.add_argument("--apply", action="store_true", help="append the record (default: preview only)")
    x = a.parse_args(argv)
    led = BrokerLedger()
    if not led.verify().ok:
        print("refused: broker ledger hash chain broken", file=sys.stderr)
        return 3
    rec = build(led, x.cid)
    before = led.state()["cash"]
    cyc = Cycle(ledger=led, submit=False)                 # read-only: _rec is a no-op
    acct = cyc.broker.account()                           # asserts paper account
    fees = cyc.sync_fees([rec])                           # posted CFEE/FEE not yet booked (in memory)
    recon = cyc.reconcile(acct, extra=[rec] + fees)
    after = led.state([rec] + fees)["cash"]
    print(json.dumps({"record": rec, "pending_fee_activities": fees, "ledger_cash_before": round(before, 4),
                      "ledger_cash_after": round(after, 4), "broker_cash": float(acct["cash"]),
                      "recon_after": recon, "kill_file_present": guard.KILL_FILE.exists()}, indent=1, default=str))
    if not x.apply:
        print("preview only; nothing written", file=sys.stderr)
        return 0
    if not recon["ok"]:
        print("refused: reconciliation would still fail after the backfill; nothing written", file=sys.stderr)
        return 3
    lockp = ROOT / "state" / "alpaca_cycle.lock"
    with open(lockp, "w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("refused: an alpaca cycle is running", file=sys.stderr)
            return 3
        rec = build(led, x.cid)                           # re-check under the lock
        led.append(rec)
    print(f"appended cash_fee estimate {rec['amount_usd']} USD for {x.cid}; state/BROKER_KILL untouched", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
