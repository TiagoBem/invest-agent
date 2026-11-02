# Incident 2026-11-02 20:36 Lisbon — close phase did not flatten the UUP tactical sleeve (resolved by hand)

**Symptom.** `alpaca_daily_cycle.py --protocol 002 --session-phase close --submit` placed only MSCI; UUP (5.980128, tactical, SLEEVE-2026-11-02-UUP-long) stayed open.

**Root cause.** `agent/broker/cycle.py` close phase sets tactical weight 0, but the open midday stop-limit sell (stop 28.82, limit 28.68) is counted in `pend[...]["sell"]`, so `held - ps <= 1e-9` and the symbol is skipped. A protective stop is not an exit at close.

**Fix applied (paper).** Cancelled the UUP stop-limit; re-ran close dry-run (still no order planned, likely cancel not yet visible); submitted a day limit sell 5.980128 @ 28.90 (cid `orq-close-flatten-UUP-20261102`), filled 28.96 at 20:38:00 Lisbon. Booked intent/submit/ack/fill/order_end in the broker ledger (chain verifies), ran `sync_orders()` (cancel recorded); close dry-run reconciliation OK (28 positions).

**Result.** UUP buy 28.93, sell 28.96: about +0.18 USD before costs.

**Follow-up (code, not done here).** In close phase, cancel open protective stop-limit orders on tactical symbols before computing pending sells, then sell the full held qty.

**Code fix.** D-147 (`agent/broker/cycle.py` `_clear_close_stops`): the close phase now cancels protective stops on symbols that must flatten, confirms the cancel, then sells the full held qty.
