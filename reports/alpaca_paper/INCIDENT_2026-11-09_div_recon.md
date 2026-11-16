# INCIDENT 2026-11-09 — reconciliation cash Δ ≈ +0.25 USD (COKE DIV + late FEE)

**When:** 9 Nov 2026 ~15:06 Lisbon. EXE paper cycle `--protocol 002` dry-run exited rc 2.
**Account:** Alpaca PAPER only. No orders submitted. `state/BROKER_KILL` was not written (dry-run never writes it).

## Symptom

Dry-run reconciliation reported broker cash 44667.97 USD vs ledger cash ≈ 44667.72 USD (diff ≈ +0.25, tol 0.05, 28 positions). The dry-run path already applied unbooked `FEE` activities in memory via `sync_fees`, so the residual was the missing credit.

## Cause (evidence from GET `/v2/account/activities`)

| date (NY) | type | id | net_amount | booked before fix? |
|-----------|------|----|------------|--------------------|
| 2026-11-02 | FEE / REG | `20261102000000000::17c0ccde-3ffe-41f7-85c0-e438b15a6267` | −0.02 | no (no submit cycle after post) |
| 2026-11-02 | FEE / CAT | `20261102000000000::b38e949f-a4c7-4ec4-9221-d1ffc40ea035` | −0.01 | no |
| 2026-11-06 | DIV / CDIV COKE | `20261106000000000::50392140-e1f5-4ee2-88c0-7b4ceb402a83` | +0.24 | no — `FEE_ACTIVITY_TYPES` was only `CFEE,FEE` |

Net of the three = +0.21 USD. With the two FEEs applied in memory, broker − ledger ≈ +0.2477 USD (the reported ~0.25). Last submit cycle was 2 Nov close; the REG/CAT for that session and the 6 Nov dividend posted afterwards and were never written.

## Fix (D-158)

1. Extend `FEE_ACTIVITY_TYPES` to `CFEE,FEE,DIV,INT` and book them once per activity id as `cash_fee` kind=activity (DIV/INT are credits; no estimate to settle).
2. Append the three activities to the broker ledger via `Cycle.sync_fees(submit=True)` (no `--submit`, kill untouched).
3. Unit test `test_cash_dividend_and_late_fee_close_recon_gap` locks the regression.

## Non-fixes (rejected)

- Widening the 0.05 cash tolerance.
- Hand-editing cash to force a match without an activity id.
- Clearing or writing `state/BROKER_KILL` from this incident.
