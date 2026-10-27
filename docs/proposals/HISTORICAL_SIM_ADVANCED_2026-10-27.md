# Advanced daily operational-experience sim (27 Oct 2026)

Not weight training. This is a second clock on top of `scripts/historical_sim/`. It does not write the weekly baseline (`studies/historical_sim/ledger.jsonl`, `studies/historical_sim/progress.json`).

| | Weekly baseline (already run) | Advanced (this mode) |
|---|---|---|
| Clock | every 7 days from 1979-01-02 | next NYSE session, immediately |
| Start | 1979-01-02 | 2000-01-03 (first session on or after 2000-01-01) |
| End | 2026-10-27 | 2026-10-27 |
| Debate | first week of the month, then blocked with no provider | every session, before the decision is logged |
| Ledger | `ledger.jsonl` | `ledger_advanced.jsonl` |
| Progress | `progress.json` | `progress_advanced.json` |
| Lessons | none | `lessons.jsonl` (append-only, readable mid-run) |

There are **6,742** sessions. The runner does not sleep between them. Wall time is the debate wait:

| Debate latency | Wall time |
|---|---|
| about 10s (response arrives early) | about 19h |
| full 30s wait on every session (timeout or a slow fill) | about 56h |

`progress_advanced.json` records both the planning figures (`eta_plan_seconds_at_10s`, `eta_plan_seconds_at_wait`) and `eta_seconds` from this process. Re-running the same command resumes: finished sessions are not replayed.

## How ORQ starts the overnight loop

From the repo root, in the background, on the box that should hold the queue:

```bash
bash scripts/historical_sim/run_advanced.sh
```

That is:

```bash
python3 scripts/historical_sim/cli.py --mode advanced --from 2000-01-03 --step daily
```

The same flags work on `scripts/historical_sim/advanced_batch.py`. Optional: `--max-days N` (first N sessions only), `--wait-seconds 30`, `--studies-dir`, `--queue-dir`. `HIST_SIM_DEBATE_WAIT` sets the wait for the shell wrapper. `--status` with `--mode advanced` prints `progress_advanced.json`.

While that process is running, ORQ or the executor watches `studies/historical_sim/debate_queue/<YYYY-MM-DD>/`. The contract is `debate_queue/README.md`.

1. The runner writes `packet.json` (point-in-time packet, M0 proposal, gap list, response schema).
2. The executor writes `response.json` in the same folder: `blind_p`, `challenger`, `judge_p`, `m0_pre`, `m0_post`, `change_reason`, `new_evidence`, `lesson`.
3. If the file is there before the wait ends, the runner applies deterministic M0 (`agent/debate/m0.py`) and logs the decision. A rise in probability with no new evidence id scales a **newly set** weight by `pre/post` and scores the pre-debate probability. Weight does not change between monthly prints. There is no invented daily equity P&L.
4. If the wait ends with no file, the session is `debate_timeout`. If the file is not the schema, it is `debate_malformed`. Both keep deterministic M0, append an honest lesson, and advance.
5. Each session appends one row to `lessons.jsonl` and updates `progress_advanced.json` before the next session starts.

There is no in-process model call. `NullProvider` is what blocked the weekly debates; this mode does not use it. No API key is read, and no paid tier is turned on. A model that fills `response.json` is marked `parametric_leakage_risk` because a 2026 model can know later events even when the packet is clean. Those rows are experience with that label, not clean pre-2000 knowledge.

Stop the process and start the same command again to resume. Do not delete `ledger_advanced.jsonl` or `lessons.jsonl`.

## What the paper routine reads

```python
from datetime import datetime, timezone
from agent.learning.hist_sim_lessons import lessons_for_paper

rows = lessons_for_paper(datetime.now(timezone.utc))
```

`available_at` is the session as-of, not the wall clock. A cutoff hides lessons that the clock has not reached. Rows already on disk are usable before `phase` is `done`. The reader does not place orders.

## Point-in-time and gaps

The packet is built by the same `build_packet` as the weekly path. Publication rules are unchanged (JKP day after month-end, CPI month+2, Treasury next New York day, ECB 16:00 Berlin, GDELT the calendar day after DATEADDED). `single_stock_bar` still raises before 2016-12-12.

| Gap code | When |
|---|---|
| `gdelt_unpublished` | no GDELT row has a publication time at or before as-of |
| `gdelt_corpus_has_no_events_this_week` | the corpus is visible and this week's event window is empty |
| `iex_bars_not_loaded` | full mode (from 2016-12-12) and no bar file is loaded |
| `mkt`, `cpi`, `ust_10y`, `eurusd` | that series has nothing published yet |

`debate_timeout`, `debate_malformed`, `debate_unavailable`, and `m0_gate_rejected` are debate statuses on the day record and in the lesson. They are not filled prices.

The session calendar is `scripts/historical_sim/sessions.py` (not named `calendar.py`, so it cannot hide the stdlib). Weekdays minus NYSE full-day holidays, plus the extraordinary closures (2001-09-11..14, 2004-06-11, 2007-01-02, 2012-10-29..30, 2018-12-05, 2025-01-09). Early closes stay in the grid. Juneteenth is closed from 2022; 2021-06-18 was an NYSE session.

## This PR does not start the 6,742-session loop

A launch with nobody filling `response.json` would record `debate_timeout` for every finished session, and resume would not go back to debate those days. Start it when an executor is actually writing responses. Tests cover the grid, the force-advance (Friday jumps to Monday with no wall-clock sleep), the file round-trip, lesson append and resume, and a packet that cannot see a return published later.
