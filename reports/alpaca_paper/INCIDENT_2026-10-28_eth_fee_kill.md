# Incident 2026-10-28 14:27 Lisbon — post-trade reconciliation kill after ALPACA-PAPER-002 submit (OPEN — root cause fixed in code, D-117; ledger backfill + re-arm pending)

- 14:25 dry-run: exit 0, recon OK (28 positions), 28 planned orders.
- 14:27 `--submit` (owner OK, D-116): exit 0, 28 limit orders sent; all 28 **filled** 14:26:18–14:26:59Z (verified read-only ~14:35 Lisbon).
- Post-trade recon: positions match; cash broker 64 048.75 vs ledger 64 052.8658 (diff 4.1158 USD > tol 0.05) → `kill("post-trade reconciliation mismatch")` → `state/BROKER_KILL` written + `cancel_all` (nothing left open; all filled).
- Read-only re-check: `sync_orders()` returns 0 unsynced records; diff persists → not a late-fill timing issue.
- Probable cause: Alpaca crypto fee on the ETH/USD sell (0.706646 × 2322.70 = 1 641.33 USD; 0.25% ≈ 4.10 USD) taken in USD. Ledger models crypto fees only as coin-side `fee_adjust`; cash tolerance includes crypto cost basis only while crypto is held (ETH fully sold → tol 0.05).
- NOT done: kill file not cleared, no ledger record appended. Needs owner/ORQ decision: append a cash fee adjustment (code path) + fix `reconcile()` for USD-side crypto fees, then remove `state/BROKER_KILL`. Until then 16:45 / 19:30 / next-day cycles are blocked.

## Root cause (confirmed 28 Oct ~14:40 Lisbon, read-only)
- Alpaca charges the crypto fee in the asset received. A **buy** ETH/USD pays in ETH (handled: `fee_adjust` on the coin quantity, CFEE posted with `net_amount` 0 on 21 Oct). A **sell** ETH/USD pays in **USD**: broker cash is debited at the fill, the CFEE activity only posts end of day.
- `sync_orders()` booked the sell fill at gross proceeds (0.70664615 × 2 322.70 = 1 641.3270 USD) with no USD fee, so ledger cash stayed 0.25% × 1 641.33 = **4.1033 USD** above broker cash.
- The remaining 0.0125 USD: two posted USD `FEE`/CAT activities never booked by the ledger (22 Oct −0.01, 23 Oct −0.01) plus cent rounding — inside the 0.05 tolerance.
- With ETH flat, the crypto cost-basis slack in `reconcile()` dropped to 0 → tolerance 0.05 → kill. The kill worked as designed; the ledger was wrong, not the broker.

## Fix (code path, D-117)
- Ledger record `cash_fee`: `kind=estimate` (USD-quoted crypto sell, booked at fill time at the tier-1 taker rate 0.25%) and `kind=activity` (posted `CFEE`/`FEE` with non-zero `net_amount`, booked once by activity id; a CFEE settles open estimates of the same symbol filled on/before its date, so nothing is counted twice).
- `Cycle.sync_orders()` writes the estimate with the fill and calls `sync_fees()` (GET `/v2/account/activities?activity_types=CFEE,FEE`). Dry-run keeps both in memory only.
- `reconcile()`: base cash tolerance unchanged (0.05). While an estimate is open, only the maker/taker spread on it is allowed (40% of the estimate: 0.15% vs 0.25%); it returns to 0.05 once the CFEE posts.
- Tests: `tests/test_broker_alpaca.py::UsdCryptoFeeRecon` (taker fill recon OK within 0.05; pre-fix gap reproduced; maker fill then CFEE settlement and idempotence; one-time backfill then CFEE + CAT; dry-run writes nothing).

## Proposed clear steps (only after the owner OK; kill not cleared by the fix)
1. Preview: `.venv/bin/python scripts/alpaca_ledger_fee_backfill.py --cid ia-e6bbb923ca24df4d5c12c4b0f5729` → record `cash_fee` estimate −4.103318 USD; ledger cash after (incl. the two CAT fees in memory) 64 048.7425 vs broker 64 048.75 → recon OK.
2. Apply: same command with `--apply` (appends the one record under the cycle lock; refuses a second time).
3. Re-arm preview: `.venv/bin/python scripts/alpaca_rearm.py --reason "<owner OK text>"` must print `recon.ok: true`.
4. Re-arm: same with `--apply` → appends `rearm` and removes `state/BROKER_KILL`.
5. Next cycle books the CAT activities; the ETH CFEE posts end of day and settles the estimate (check 29 Oct: `open_fee_estimates` 0). If the paper CFEE for a USD sell posts with `net_amount` 0, the estimate stays open (tolerance +1.64 USD on it) — follow-up then.
