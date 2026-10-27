# Debate queue (advanced daily sim)

The clock runner writes one folder per NYSE session. It does not call a model and it does not read an API key.

```
studies/historical_sim/debate_queue/<YYYY-MM-DD>/packet.json    # runner writes this
studies/historical_sim/debate_queue/<YYYY-MM-DD>/response.json  # ORQ / executor writes this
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

If `response.json` is still missing when the wait ends (default 30s), the runner logs `debate_timeout`, keeps deterministic M0 for that session, appends a lesson, and advances to the next session. A file that is not the schema is `debate_malformed` and the same fallback. Neither case stops the clock.

Dated folders are gitignored. This README is the contract.

Lessons already written are in `studies/historical_sim/lessons.jsonl`. The paper routine reads them with `agent.learning.hist_sim_lessons.lessons_for_paper(as_of)` and only receives rows whose `available_at` is at or before that cutoff. It does not need the run to be finished, and it does not place orders from them.
