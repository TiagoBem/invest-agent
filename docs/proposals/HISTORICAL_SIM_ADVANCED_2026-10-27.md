# Advanced daily operational-experience sim (27 Oct 2026)

> **Private-tree integration note (2 Nov 2026, D-134).** `studies/historical_sim/advanced_lived/` is owned by the host-queue runner (`scripts/historical_sim/advanced.py --out-dir … --host-queue …`, 1,478 lived days, `paused_quota`). The file-queue runner below refuses that directory (`control.assert_single_writer`) and refuses any directory whose `control/status.json` is `paused_quota`. To run it, pass its own directory, e.g. `--studies-dir studies/historical_sim/advanced_lived_fq`; `read_lessons --root auto` does not read that directory. Decisions D-116/D-117H of this document are D-116H/D-117H in the private log. See `docs/HIST_SIM_GUIDE.md` §6.

Not weight training. Two daily trees sit beside the weekly baseline. Neither daily runner writes `studies/historical_sim/ledger.jsonl` or `progress.json`. The lived runner also refuses to open `studies/historical_sim/advanced/`.

| | Weekly baseline (already run) | rule_dac_v1 (already on disk, mid-run) | Lived file-queue pass |
|---|---|---|---|
| Clock | every 7 days from 1979-01-02 | weekdays, force-advance | next NYSE session, immediately |
| Start | 1979-01-02 | 2000-01-03 | 2000-01-03 (first session on or after 2000-01-01) |
| End | 2026-10-27 | 2026-10-27 | 2026-10-27 |
| Debate | first week of the month, then blocked with no provider | deterministic QNT/MAC/ADV/RSK/JUI, optional host | every session, `response.json` before the decision is logged |
| Directory | `studies/historical_sim/` | `studies/historical_sim/advanced/` | `studies/historical_sim/advanced_lived/` |
| Ledger | `ledger.jsonl` | `decisions.jsonl` (plain JSONL) | `ledger_advanced.jsonl` (hash chain) |
| Progress | `progress.json` | `progress_advanced.json`, `state.json` | `progress_advanced.json` |
| Lessons | none | `lessons.jsonl` (`record_type` day or consolidated) | `lessons.jsonl` (hash chain, `record_type` lesson) |

Do not delete or overwrite the rule tree. Its gap strings (`gdelt_not_loaded_locally`, `single_stock_bars_not_loaded`, `no_daily_equity_before_iex`) stay as that runner wrote them. The lived packet uses `gdelt_unpublished` and `iex_bars_not_loaded` and does not invent a price or a news row to fill either code.

There are **6,742** NYSE sessions in the lived grid. The runner does not sleep between them, including Friday to Monday. Wall time is the debate wait:

| Debate latency | Wall time |
|---|---|
| about 10s (response arrives early) | about 19h |
| full 30s wait on every session | about 56h |
| 120s (low end of the max-reasoning range) | about 225h |
| 180s (shell default, `HIST_SIM_DEBATE_WAIT`) | about 337h |
| 300s (high end of the max-reasoning range) | about 562h |

`progress_advanced.json` in the lived tree records both the planning figures (`eta_plan_seconds_at_10s`, `eta_plan_seconds_at_wait`) and `eta_seconds` from this process. Re-running the same command resumes. Days whose latest status is `ok` or `m0_gate_rejected` are not replayed. `debate_timeout`, `debate_malformed`, and `debate_unavailable` stay closed unless the process is started with `--retry-timeouts`, which appends a new ledger row and a new lesson. A later frozen day keeps the snapshot it recorded.

## How ORQ starts the lived pass

Start the runner **only together with a responder** that writes `response.json` for the date the runner is waiting on. A launch with nobody filling the queue records `debate_timeout` for every finished session. The default resume does not go back to those days.

From the repo root, on the box that should hold the queue. Two processes:

```bash
# 1. Responder: watch the queue and write response.json (blind_p, challenger,
#    judge_p, m0_pre, m0_post, change_reason, new_evidence, lesson).
#    No API key belongs in the repo. No paid tier is turned on here.

# 2. Clock, in the same window, after the responder is up:
HIST_SIM_DEBATE_WAIT=180 bash scripts/historical_sim/run_advanced.sh
```

`HIST_SIM_DEBATE_WAIT` should be **120–300** seconds for a max-reasoning host. The shell default is **180**. The queue is `studies/historical_sim/advanced_lived/debate_queue/<YYYY-MM-DD>/`. The contract is `studies/historical_sim/advanced_lived/debate_queue/README.md` (the older `studies/historical_sim/debate_queue/README.md` points here).

That shell command is:

```bash
python3 scripts/historical_sim/cli.py --mode advanced --from 2000-01-03 --step daily --wait-seconds 180
```

The same flags work on `scripts/historical_sim/advanced_batch.py`. Optional: `--max-days N` (first N sessions only), `--wait-seconds`, `--studies-dir` (do not point this at `studies/historical_sim/` or `studies/historical_sim/advanced/`), `--queue-dir`, `--retry-timeouts`. `--status` with `--mode advanced` prints the lived `progress_advanced.json`.

A later pass that should debate days left on `debate_timeout` or `debate_malformed` replaces `response.json` for those dates and starts:

```bash
bash scripts/historical_sim/run_advanced.sh --retry-timeouts
```

That still refuses to reopen `ok` and `m0_gate_rejected`. It appends. It does not rewrite the rule_dac_v1 files.

While that process is running, ORQ or the executor watches `studies/historical_sim/advanced_lived/debate_queue/<YYYY-MM-DD>/`.

1. The runner writes `packet.json` (point-in-time packet, M0 proposal, gap list, response schema).
2. The executor writes `response.json` in the same folder: `blind_p`, `challenger`, `judge_p`, `m0_pre`, `m0_post`, `change_reason`, `new_evidence`, `lesson`.
3. If the file is there before the wait ends, the runner applies deterministic M0 (`agent/debate/m0.py`) and logs the decision. A rise in probability with no new evidence id scales a **newly set** weight by `pre/post` and scores the pre-debate probability. Weight does not change between monthly prints. There is no invented daily equity P&L.
4. If the wait ends with no file, the session is `debate_timeout`. If the file is not the schema, it is `debate_malformed`. Both keep deterministic M0, append an honest lesson, and advance.
5. Each session appends one row to `studies/historical_sim/advanced_lived/lessons.jsonl` and updates `progress_advanced.json` in that same directory before the next session starts. A retry appends another row for the same as-of (`supersede`). The morning reader keeps the latest row per day.

There is no in-process model call. `NullProvider` is what blocked the weekly debates; this mode does not use it. No API key is read, and no paid tier is turned on. A model that fills `response.json` is marked `parametric_leakage_risk` because a 2026 model can know later events even when the packet is clean. Those rows are experience with that label, not clean pre-2000 knowledge.

Stop the process and start the same command again to resume. Do not delete `advanced_lived/ledger_advanced.jsonl` or `advanced_lived/lessons.jsonl`. Do not delete `advanced/decisions.jsonl`, `advanced/lessons.jsonl`, `advanced/progress_advanced.json`, or `advanced/state.json`.

## What the paper routine reads

`--root auto` is enough. It is the default of both readers. For each day the latest lived lesson wins; otherwise the rule day lesson is used. Consolidated rows stay on the rule file unless the lived file has some. `source_root` is `advanced_lived` or `advanced`.

```python
from datetime import datetime, timezone
from agent.learning.hist_sim_lessons import lessons_for_paper

rows = lessons_for_paper(datetime.now(timezone.utc))  # root="auto"
```

```bash
python3 -m scripts.historical_sim.read_lessons --n 10 --kind day --root auto
python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced          # rule consolidated
python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced_lived --kind lesson
```

`available_at` is the session as-of, not the wall clock (the rule file's `as_of` when it has no `available_at`). A cutoff hides lessons the clock has not reached. Rows already on disk are usable before `phase` is `done`. The reader does not place orders and does not import either runner.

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

A launch with nobody filling `response.json` would record `debate_timeout` for every finished session. Start the shell script only when a responder is writing those files. `--retry-timeouts` is how a later pass reopens timeout, malformed, and unavailable days without touching days that already have a real debate. Tests cover the separate trees, the dual read, that flag, the Friday-to-Monday force-advance with no weekend wait, and a packet that cannot see a return published later.
