# Incident 2026-10-26 01:06 Lisbon — ALPACA-PAPER-001 dry-run reconciliation mismatch (resolved)

**Symptom.** Executor Paper ran `scripts/alpaca_daily_cycle.py --dry-run` at 01:06 Lisbon (market closed, pre_open 2026-10-26):
exit 2, `killed = reconciliation mismatch`. Broker held KROS 18.144975 and YELP 9.909532 with ledger_qty 0; broker cash
87 314.87 vs ledger cash 87 716.03 (diff 401.16 USD); 28 broker positions vs 26 in the ledger. No `state/BROKER_KILL`
(dry-run never writes, so no kill record was persisted either).

**Root cause.** The 23/10 in-session `--submit` cycle (ledger idx 152-197) placed 9 limit orders. Its post-trade
re-sync ran at 14:02:29-30Z; KROS (order d76fae3d…, limit 11.06) filled at 14:05:16Z and YELP (37bdd467…, limit 20.26)
at 14:04:37Z — i.e. 1-3 minutes *after* the cycle finished. No `--submit` cycle has run since (weekend), and in
`--dry-run` `Cycle._rec()` is a no-op, so `sync_orders()` sees the fills but cannot add them to the replayed ledger
state; `reconcile()` then compares the broker against a stale ledger and flags a false mismatch. Not a broker fault,
not data loss; the next `--submit` cycle would have synced them itself before reconciling.

**Fix (append-only, no history rewritten, no orders sent).** At 01:08 Lisbon, under the cycle lock and after
`guard.check_environment()`, ran only `Cycle(submit=True).sync_orders()` (broker calls: GET /v2/orders/{id} only).
Appended via the standard code path, using broker fill data:

| idx | record | symbol | qty | price (broker filled_avg_price) | broker filled_at (UTC) |
|---|---|---|---|---|---|
| 198 | fill | KROS | 18.144975 | 11.06 | 2026-10-23T14:05:16Z |
| 199 | order_end filled | KROS | | | |
| 200 | fill | YELP | 9.909532 | 20.23 | 2026-10-23T14:04:37Z |
| 201 | order_end filled | YELP | | | |

Cash check: 87 716.027 − 200.683 − 200.470 = 87 314.874 = broker cash. Chain verifies; head
`ae6e32a55b33c7ef8c8fa5839538287e51d556646af25c89f6ed913b0c9a2ecc` (idx 201).
Re-run `--dry-run` at 01:08 Lisbon: exit 0, reconciliation OK (28 positions), no orders planned, equity 99 800.96 USD.

**Follow-up (code, not done here).** Make `--dry-run` reconcile against ledger state *plus* in-memory unsynced fills
(or report "unsynced broker fills" as a warning instead of a kill), so a read-only run after late fills cannot raise a
false kill. Optionally add a short delayed final re-sync to the submit cycle.
