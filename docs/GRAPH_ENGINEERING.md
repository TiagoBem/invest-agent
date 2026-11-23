# Graph engineering applied to the project (D-174..D-178)

Source lessons (owner request t582u, 22 Nov 2026): two talks on running many agents and on working with a coding
agent, plus a "graph engineering" guide. What was kept, and where it lives:

| Lesson | Implementation |
|---|---|
| Evals over vibes for repetitive, expensive pipelines | `agent/evaluation/debate_gate.py` (D-174): debate vs scripted vs BASE per target type; routing rule; `config/debate_gate.json` |
| Close the verification loop (outcome -> score -> feedback) | `agent/evaluation/settlement.py` + `bot_board --alpaca-fallback` + `agent/evaluation/feedback.py` (D-175) |
| Short fixed core context, pull the rest on demand | `docs/doctrine/CORE_DOCTRINE.md`, `CORE_DOCTRINE_MAP.md`, `agent/debate/lean_context.py` (D-176) |
| Node contracts (fixed output shapes) | `agent/debate/node_contracts.py` (D-176) |
| Fan-out -> reduce in code -> fresh-context verifier (3 skeptics) -> loop until nothing new, hard cap | `agent/hypotheses/graph.py` (D-177) |
| Plan before execute; procedures as single tested commands | `agent/ops/procedures.py` (D-178) |
| Systematic un-bottlenecking | order of the work: debate cost (D-174, with D-172), settlement (D-175), packet size (D-176) |
| Deterministic mechanics in code, LLM judgment only where it changes decisions | gate routing, settlement, pruning, verifier checks and procedures are all code; bots keep theses, attacks and rulings |

Not adopted: nothing from the generic assistant-features guide (projects, memory, scheduled tasks, skills already
exist in the setup).

## 1. Debate eval gate (D-174)

Evidence, read-only: Westworld key days via `scripts.historical_sim.keyday.scores` (debate p, scripted-host shadow,
BASE); live DAC via `debate/placar/ledger.jsonl` (post-debate p vs the same thesis before challenge, BASE = printed
baseline). Per context x target type: mean Brier of the three, BSS, paired gain `Brier_scripted - Brier_debate`,
Newey-West t, bootstrap 95 % CI (seed 19), wins/losses.

Rule: `full_debate` only when debate beats scripted with n >= 30, t >= 2 and CI > 0, or a promoted (BSS > 0)
direction channel exists for the debated question; else `cheap_path` (compact single round: QNT/MAC blind theses,
JUI check, RSK size, no attack rounds). Contexts are never pooled for routing. Mode per context:
`westworld_keyday: enforce`, `live: shadow` (live keeps the full D-156 tournament and logs the route it would take;
switching live to enforce changes owner doctrine and is not done here).

Measured on 23 Nov 2026 (00:09 Lisbon), `reports/debate_gate/latest.json`:

| Context / type | n | Brier debate | Brier scripted | Brier BASE | t (gain) | 95 % CI gain | Verdict | Route |
|---|---|---|---|---|---|---|---|---|
| westworld_keyday all | 12 | 0.2431 | 0.2397 | 0.2297 | -1.70 | [-0.0092, 0.0023] | not demonstrated | cheap_path |
| keyday:eurusd | 6 | 0.2502 | 0.2450 | 0.2586 | -1.59 | [-0.0151, 0.0054] | not demonstrated | cheap_path |
| keyday:ust10y | 6 | 0.2361 | 0.2345 | 0.2009 | -0.75 | [-0.0060, 0.0023] | not demonstrated | cheap_path |
| live:thesis | 8 | 0.2612 | 0.2746 | 0.2606 | +3.37 | [+0.0038, +0.0229] | not demonstrated (n < 30) | cheap_path (shadow) |

Reading: on key days the debate is slightly worse than the scripted host and both are worse than BASE. Live, the
debate improves on the bots' own pre-challenge p (4 wins, 0 losses, 4 ties), but only back to BASE; n = 8 is far
from the 30 needed. Integration note for the key-day adapter: `docs/proposals/INTEGRATION_debate_gate_keyday_D174.md`.

## 2. Closed learning loop (D-175)

IEX HIST: `https://iextrading.com/api/1.0/hist` returns HTTP 403 since ~10 Nov (cache ends 2026-11-09). IEX's
market-data page now states that historical PCAP data is not available for direct download (contact
contact listed on the IEX market-data page). The withdrawal is deliberate and is not worked around. Fallback settlement uses Alpaca
market data in memory (D-102), two feeds (SIP and IEX) that must agree on the session date, close (within 50 bp) and
direction (|move| >= 1 bp); only derived values are stored (direction label, returns in bp, feed gap in bp). Multi-day
theses wait for their `target_horizon` session; levels are walked session by session. Every such settle carries
`settle_quality: alpaca_two_feed` and is cross-checked later against SEC FTD official closes where a persisted
reference price exists; a dispute removes the settle from the board (append-only `crosscheck` row).

First real run (23 Nov ~00:05 Lisbon): 11 live equity forecasts settled (IEF, 10 and 16 Nov), 8 Westworld key-day
round-0 forecasts settled from lessons, 11 cross-check rows `not_checkable` (no persisted reference price), chain
OK. Still open: non-equity live theses (UST10Y/EURUSD 5-day, Fed-hike 20-day) and the 16-17 Nov 5-day IEF theses
whose horizon is 23 Nov. Per-bot feedback: `debate/placar/FEEDBACK.json` (bot_feedback/1, ~3 KB per active bot).
The daily wrapper runs `bot_board --base-dir "$BASE" --refresh --alpaca-fallback` and the gate report.

## 3. Lean context (D-176)

| Artifact | Full | Core | Reduction |
|---|---|---|---|
| Live packet 2026-11-10 | 794,888 chars (~199k tokens) | 23,000 (~5.8k) | 97.1 % |
| Live packet 2026-11-16 | 707,470 | 26,517 | 96.3 % |
| Live packet 2026-11-17 | 793,387 | 26,173 | 96.7 % |
| Key-day request packet 2019-07-31 (inline max 1,500) | 40,759 | 8,786 | 78.4 % |
| Doctrine | 8,871 (DAC_DOCTRINE.md) | 3,419 (CORE_DOCTRINE.md) | 61.5 % |

Token figures use 4 characters per token (estimate). The split is lossless (sha256 of the rebuilt packet equals the
original). Bots read `00_core.json` + the core doctrine, then open `ondemand/<key>.json` only when a thesis needs it
(each index entry says when). `CORE_DOCTRINE_MAP.md` lists where every doctrine section went.

## 4. Hypothesis graph (D-177)

`agent/hypotheses/graph.py` orchestrates candidates supplied by factor code (e.g. the ML4T ports; no factor code
here). Pre-registration is enforced (digest ledger; a changed spec under the same id is refused). Verifier skeptics:
correct (statistic recomputed from the series; claims checked), current (data <= cutoff, holdout untouched,
registered before the run), source_real (storage + AI-use licence in `agent.core.contracts`). Majority 2/3, with hard
vetoes for licence failure, touched holdout and lookahead. Loop stops after 2 rounds without a new verified survivor,
when proposals run out, or at max_rounds / max_trials. Multiple testing: Holm over every trial ever logged in
`experiments/hyp_graph/trials.jsonl`, plus Romano-Wolf on the verified set. Survivors enter the simulation as shadow
candidates only.

## 5. Procedures (D-178)

`python -m agent.ops.procedures <cmd>`; plan printed by default, `--apply` executes. Exit codes: 0 done/ready,
10 waiting (bots or time), 20 nothing to do, 2 error, 3 precondition (owner decision), 4 readiness warnings,
5 quota paused.

| Command | Wraps |
|---|---|
| `keyday-step <rid>` | keyday reveal -> keyday_tournament sync + next -> assemble + keyday answer; prints the relay per role |
| `hs-stop --reason R [--after-day D] [--usage-pct X]` | status paused_quota, STOP_DRAIN, `/workspace/hs/keyday_defer_stop.sh`, quota flag (reading or restored backup), override_end |
| `hs-resume --authorized-by ID --usage-pct X --ceiling C` | owner_override log, flag parked (rename), status running, STOP_DRAIN renamed, runner + drain started |
| `monday-check` | venv, quota flag, IEX HIST, Alpaca credentials present, board, gate report, feedback, routine health dir |
| `report-rehearsal [--as-of D]` | `scripts/daily_routine.sh --rehearsal scratch/rehearsal/<D>` |
