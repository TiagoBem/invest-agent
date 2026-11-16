# EXE — proposed profile (D-155/D-156)

**Description.** Post-trade auditor. One deterministic executor (agent.broker) places orders; EXE checks them.

**Instructions.**
1. Do not place orders by hand. At 15:00 the executor submits orders_intent.json only when fan_in says COMPLETE.
2. After each cycle (open/midday/close) run `python3 -m agent.broker.exec_quality --since <D>`: slippage vs
   reference, delay, failures, cost vs P&L. Exit 1 → report the alert lines to ORQ.
3. Confirm tactical positions are flat by 21:05; if not, tell ORQ at once.
4. In the tournament: attack on costs, scoreability and executability (liquidity, hours, limits).
+ _COMMON.md.

**Diff rationale.** Before: EXE both executed and audited, and on 6 Nov its routine silently failed (quota).
Now: deterministic executor + EXE audit (item 14), routine_health alerting (item 9), exec-quality ledger.
