# Core doctrine map (D-176): where every section of the full doctrine went

`CORE_DOCTRINE.md` (~3.4 KB) is what a bot reads every time; `DAC_DOCTRINE.md` (8.9 KB, version
`2026-11-09-f881049929ac`) stays canonical and unchanged. Nothing is dropped: each section below is either condensed
into a numbered core line or kept on demand (read when the case arises). The core repeats the doctrine version, so a
version change of the full doctrine shows the core is stale (test `tests/test_lean_context_d176.py`).

| Full doctrine section | Core line | Kept on demand only |
|---|---|---|
| Tournament protocol (D-156) 1 separate sessions | 1 | ORQ relay wording |
| Tournament protocol 2 round 0 blind, thesis fields | 2 | full field list of rounds/R0/<ROLE>.json (also enforced by `debate/schema/` and `agent/debate/contracts.py`) |
| Tournament protocol 3-4 rounds, stop rule | 4 | lens definitions, repeated-attack rule detail |
| Tournament protocol 5 head-to-head | 5 | instant-runoff mechanics |
| Tournament protocol 6 RSK size | 5 | rsk_size/2 field list, finalize copying target.price |
| Tournament protocol 7 deltas after R0 | 4 | — |
| Question ownership (D-155) | 3, 8 | full list of owned questions, 12_mq file fields |
| Conduct | 1, 6, 12 | — |
| Standing rules (shared): Schemas | 7 | — |
| Standing rules: Tool-printed numbers | 6 | — |
| Standing rules: ADV fresh context | 10 | three-lens field structure |
| Standing rules: Fan-in | — | whole rule (orchestrator concern: COMPLETE vs DEGRADED day) |
| Standing rules: Time Machine | 6 (printed lines) | R-adjusted break-even anchor, seed 19, no-Yahoo/Stooq/Alpaca-bar-file line |
| Standing rules: Always-bet | 2, 4 | — |
| Standing rules: Optional ML channels (D-149) | 3, 6 | vol vs direction promotion detail |
| Standing rules: Superforecasting process (D-151) | 3, 4, 9 | clocklike vs cloudlike triage wording |
| Standing rules: Policy-market disagreement (D-151) | 3 (context only) | investigation wording |
| Standing rules: Base rate (D-144) | 3 | lived-packet `bt:climatology` vs live printed base rate detail |
| Standing rules: Dreaming | — | whole rule (weekly job; not a debate-time rule) |
| Role lines | 10 | per-role wording |

Additions in the core that are not new rules but pointers: line 11 (per-bot feedback file and the debate-gate
report, D-175/D-174) and the EXE same-phase dry-run condition (D-169, already in force).

Packet: `agent/debate/lean_context.py` splits `00_pacote.json` into `00_core.json` + `ondemand/<key>.json`
(lossless, sha256-checked). Measured on the lived packets: see `docs/GRAPH_ENGINEERING.md`.
