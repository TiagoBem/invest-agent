# Incident 2026-11-16 17:38 Lisbon — midday `--submit` placed a CARG trim the dry-run had not shown

**Symptom.** The exits-only cycle (`scripts/alpaca_daily_cycle.py --protocol 002 --session-phase midday`) was run as
dry-run, which was reported to plan no orders, and then as `--submit`, which planned and sent one order: sell
0.708105 CARG, limit 35.17 (ledger index 577 intent, 578 submit, 579 ack, 580 fill at 35.278, 581 order_end;
cycle record 584: `n_planned 1`, `n_submitted 1`, `status complete`). Paper account only. Proceeds about 24.98 USD,
modelled cost 0.06 USD. The order is a legitimate protocol-002 midday action (sells and stop-limits are allowed,
buys are not). The defect is that the operating rule "EXE submits only after a clean dry-run" was not enforced.

**Evidence (from `studies/paper/broker_ALPACA-PAPER-001.jsonl`, chain verifies).**

| Field | Value |
|---|---|
| tier / thesis | `dev_supported` / H-EV3M basket member, `weight_target` 0.004 (0.40% of equity) |
| held_qty / pending | 11.805962 / 0 buy, 0 sell |
| ref_price | 35.34 (`IEX dailyBar close 2026-11-16`, i.e. the latest intraday print) |
| implied equity at submit | about 98 050 USD (target qty 11.097857) |
| trim notional at ref | 0.708105 × 35.34 = **25.02 USD** |
| band for this lot | `min_trade_usd` = **25.00 USD** (protocol 002 core/dev_supported use the floor only) |

The lot cleared the floor by 0.02 USD. Holding equity fixed, the trim appears only when CARG trades at or above
about 35.338 (`(25 + 0.004 × equity) / held_qty`), 0.006% below the submit-time print. Any slightly lower CARG print,
or slightly different equity, at dry-run time gives `|delta| × ref < 25` and no order.

**Root cause.** Dry-run and submit are two independent recomputations from live quotes. Nothing tied the submit to
the plan the operator had read, and the dry-run plan was not persisted anywhere (dry-run writes nothing), so the
drift could not even be detected. A lot on the `min_trade_usd` edge therefore flips between "no order" and "order"
from one minute to the next.

**Ruled out.**
- *Mode-dependent code path.* In `_plan_and_submit` the lot size uses broker positions and broker open orders in
  both modes. The mode-dependent inputs (`orders_today`, `turnover` are 0 in dry-run; ledger replay of pending
  fills) can only make a dry-run plan *larger*, never smaller, and do not touch the CARG band arithmetic.
- *Uncommitted D-167 change.* `agent/broker/cycle.py` and `agent/broker/risk.py` carried the uncommitted D-167
  no-transaction band (`agent/broker/nt_band.py`, `core_rebalance_band`, default 0). With the band at 0 the dollar
  band is `max(25, 0 × equity) = 25` for a held core/dev_supported name, identical to the committed formula, so the
  change is behaviour-neutral and did not cause the trim.
- *WING fill sync.* The open-cycle WING buy (filled 15:16) was only booked at the midday submit (index 575-576).
  It concerns WING, not CARG, and dry-run already replays such fills in memory (K20).

**Exact dry-run numbers: not recoverable.** The 16 Nov midday dry-run output was not saved by the cycle and no
routine log on the box holds it. The finding above rests on the submit-time ledger record and the arithmetic, not
on the dry-run's own figures.

**Fix (D-169).** `agent/broker/plan_guard.py`, wired in `Cycle` and on by default in the script:
- every dry-run saves its plan to `state/alpaca_plans/<date>_<protocol>_<phase>.json` (runtime, gitignored;
  the ledger and the kill file are still never written by a dry-run);
- `--submit` loads the latest same-date, same-phase, same-protocol plan (at most 45 min old, from a clean dry-run:
  no kill, reconciliation OK) and refuses every new order whose (symbol, side, order type) is not in it or whose
  quantity exceeds the shown quantity by more than 10%. A missing, stale or unclean plan refuses every new order;
- refused orders are listed as blocked (`D-169 plan guard: ...`), the cycle record gets
  `status: refused_unplanned` plus a `plan_guard` block, and the script exits 4. Because the phase is not marked
  `complete`, a fresh dry-run followed by `--submit` can still trade it once the operator has seen the order;
- kill-switch handling, cancels, sync, reconciliation and marks are not gated.

Recomputing the plan at submit time and comparing it with itself would not have caught this incident, because the
submit run *is* the recomputation; the guard compares against the plan the operator saw. On the 16 Nov inputs
the CARG sell is refused. Test: `tests/test_plan_guard_d169.py` reproduces the shape (a QQQ trim inside the floor at
the dry-run price, outside it three minutes later at submit).

**Not changed.** The 16 Nov intent, fill and cycle records stay as booked. No reversing trade was placed: the trim
is within protocol and its effect is about 25 USD of a 0.40% basket name.

**Open question for the owner.** Whether lots this close to the floor should trade at all (a hysteresis or a higher
floor for dev_supported rebalances). The D-167 backtest found no band clearly better than 0 and kept it OFF; the
guard above does not change sizing.
