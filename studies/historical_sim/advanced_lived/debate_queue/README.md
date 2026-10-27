# Debate queue (lived daily sim)

The lived clock runner writes one folder per NYSE session. It does not call a model and it does not read an API key. It does not write `studies/historical_sim/advanced/` (the rule_dac_v1 baseline) or the 1979 weekly `ledger.jsonl` / `progress.json`.

Start `scripts/historical_sim/run_advanced.sh` only while a responder is writing `response.json` in the folder the runner is waiting on. For a max-reasoning host set `HIST_SIM_DEBATE_WAIT` to 120–300 seconds (the shell default is 180).

```
studies/historical_sim/advanced_lived/debate_queue/<YYYY-MM-DD>/packet.json    # runner writes this
studies/historical_sim/advanced_lived/debate_queue/<YYYY-MM-DD>/response.json  # ORQ / executor writes this
```

`packet.json` is the only input. It is point-in-time. Channels listed in `packet.gaps` are missing (`gdelt_unpublished`, `iex_bars_not_loaded`, and the macro gaps). Do not invent a price, a news row, or a GDELT count.

`response.json` fields:

| Field | Meaning |
|---|---|
| `blind_p` | Probability the next published JKP US market excess month is positive, written before the challenger. Alias `blind_p_up`. |
| `challenger` | One material objection that cites this packet only. |
| `judge_p` | Judge probability after the challenger. Alias `judge_p_up`. |
| `m0_pre` | Metacognition probability before the debate. Alias `pre_debate_p`. |
| `m0_post` | Metacognition probability after the debate. Alias `post_debate_p`. |
| `change_reason` | Required when `m0_pre` and `m0_post` differ. |
| `new_evidence` | Ids that already occur in this packet. Empty means no new evidence. A rise with an empty list does not increase size (`agent/debate/m0.py`). |
| `lesson` | One sentence the live paper routine may read. No date after `as_of`. |

If `response.json` is still missing when the wait ends, the runner logs `debate_timeout`, keeps deterministic M0 for that session, appends a lesson, and advances to the next session. A file that is not the schema is `debate_malformed` and the same fallback. Neither case stops the clock.

A later run does not reopen a day whose latest status is `ok` or `m0_gate_rejected`. `--retry-timeouts` reopens `debate_timeout`, `debate_malformed`, and `debate_unavailable` by appending a new ledger row and a new lesson. Replace `response.json` for that date first.

Dated folders are gitignored. This README is the contract.

Lived lessons are `studies/historical_sim/advanced_lived/lessons.jsonl`. Rule lessons stay in `studies/historical_sim/advanced/lessons.jsonl`. The paper routine reads both with `agent.learning.hist_sim_lessons.lessons_for_paper(as_of)` (`root="auto"`): the latest lived lesson for a day wins, otherwise the rule lesson. It only receives rows whose `available_at` is at or before the cutoff. It does not need either run to be finished, and it does not place orders.
