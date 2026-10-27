# Historical operational-experience simulation (27 Oct 2026)

Not weight training. The system walks an as-of clock from **1979-01-02** to **2026-10-27**, one week at a time, and keeps a ledger of what the deterministic book did with information that was already published. Nothing in this runner updates model weights.

The weekly ledger and `progress.json` stay the baseline. The daily rule_dac_v1 tree is `studies/historical_sim/advanced/`. The lived file-queue pass is `studies/historical_sim/advanced_lived/` (`docs/proposals/HISTORICAL_SIM_ADVANCED_2026-10-27.md`). Neither appends to this ledger. The lived runner refuses to open `ledger.jsonl` and `progress.json`.

Code: `scripts/historical_sim/`. Experience ledger and progress: `studies/historical_sim/`. Raw downloads stay in `data-cache/historical_sim/` (gitignored).

## Clock

Weeks are every 7 days from 1979-01-02 through 2026-10-27 inclusive (the exact count is `week_count()`; it is about 2,496). The decision instant is 21:00 UTC on that date. When a week finishes, the clock jumps to the next date. It does not sleep, and it refuses to move backward.

| Mode | Dates | What is allowed |
|---|---|---|
| reduced | 1979-01-02 .. 2016-12-11 | JKP US market excess, unrevised CPI if fetched, Treasury from 1990, ECB EURUSD from 1999, GDELT only after its release lag |
| full | 2016-12-12 onward | same, plus a single-name IEX lookup is **legal**. No bar file is loaded tonight, so the channel is a gap, not a price |

`single_stock_bar` raises `LeakageError` before 2016-12-12.

## Point-in-time cuts

A number enters the week packet only when its publication time is <= the as-of instant.

| Series | Publication rule | Source |
|---|---|---|
| JKP `usa` / `mkt` monthly excess | calendar day after the month-end date, 00:00 UTC | CC BY-NC 4.0 file already used in this repo. Not a traded price. Not a characteristic factor |
| BLS CPI-U NSA `CUUR0000SA0` | first day of month+2, 00:00 UTC (`assumed_available`) | public domain, unrevised NSA. Other BLS series are revised latest-vintage and are not loaded |
| Treasury 10y par yield | next calendar day 00:00 America/New_York (existing adapter) | public domain. The daily CSV is empty before 1990. FRED is not a substitute |
| ECB EURUSD | rate date 16:00 Europe/Berlin (existing adapter) | ESCB reuse policy. Series starts 1999 |
| GDELT 1.0 | **00:00 UTC on the calendar day after DATEADDED** | local `1979.zip` only in this run |

DATEADDED is not the event date. SQLDATE is stored as the event day and is never the publication time. Rows without DATEADDED are dropped. Before any row is published, the week gap is `gdelt_unpublished` and `gdelt_week_events` is null. A zero is written only after the corpus is visible and that week's event-day window really has no rows.

The orchestrator scores a market month only on the week that month's return is published, and only against the weight that was set before that publication. The weight is then held until the next monthly print. There is no invented weekly equity P&L. Geo calls are scored the next week only if that week has at least 20 published events in the SQL window; otherwise the call is `unscorable_missing_outcome`.

`agent_view(entries, as_of)` returns only week records at or before the clock. Settlements sit on the week they became knowable.

## One week

Discovery (new prints since the previous as-of) → packet → M0 decision or hold → optional debate slot → ledger append → clock advances.

M0, the baseline the debate is supposed to beat:

- trailing 12 **published** monthly US market excess returns
- exploratory half-Kelly from `agent.paper.sizing` (cap 3% of NAV, −20% brake halves size, −30% flattens)
- if a published week has ≥ 20 GDELT events and its conflict share is above the median of earlier published weeks, the new weight is halved
- probability the next month is positive: 0.55 if the weight is long, 0.45 if short, 0.50 if flat
- that probability is labeled `M0_deterministic`

The decision function receives the packet. It does not receive the corpus.

## Debate slot

On the first week of each calendar month the runner asks for a short debate: blind p, one challenger, judge, compare to M0, budget 60 seconds. If the first 12 successful attempts have median latency over 60 seconds, the cadence switches to quarterly (January, April, July, October) plus an extra cycle on shock weeks (corpus release, or a settled month with absolute excess return ≥ 8%).

There is no LLM provider on this box (`NullProvider`). The first attempt fails closed. The cadence becomes `blocked_no_provider`. No transcript is written. A later provider can be passed into `run_batch`; any real model answer is stored with `parametric_leakage_risk: true`, because a 2026 model can know the future even when the packet is clean. Those answers are not clean operational experience.

Shock flags are still written on the week record so a later quarterly pass can find them.

## How to run

From the repo root:

```bash
python3 scripts/historical_sim/cli.py prepare   # local 1979 GDELT zip + JKP; BLS, Treasury, ECB if the network works
python3 scripts/historical_sim/cli.py batch     # every remaining week through 2026-10-27
python3 scripts/historical_sim/cli.py step      # exactly one new week (resume)
python3 scripts/historical_sim/cli.py status    # progress.json
python3 scripts/historical_sim/cli.py run       # prepare, then batch
```

`studies/historical_sim/progress.json` is the monitor: start date, weeks completed, last as-of, ETA, mode switches, decade coverage, and whether the weekly path can finish before 07:30 Lisbon on 28 Oct 2026. The ledger is `studies/historical_sim/ledger.jsonl` (hash-chained). Re-running `batch` resumes; it does not rewrite finished weeks.

`prepare` does not download GDELT. It parses `data-cache/historical_sim/raw/gdelt/1979.zip` if that file is present. Later years stay empty until a separate aggregation is added. The weekly path does not wait on the 6.5 GB master extract.

## This run (recorded)

`studies/historical_sim/progress.json` and `ledger.jsonl` are the run, not a forecast of a run.

| Fact | Value |
|---|---|
| Clock | 1979-01-02T21:00:00Z through 2026-10-27T21:00:00Z |
| Weeks | 2,496 / 2,496 (`phase: done`) |
| Wall time for the weekly path | 87 seconds on this box, after the corpus was on disk |
| 2000 checkpoint | first week on or after 2000-01-01 is 2000-01-04 (the grid is every Tuesday) |
| First full-mode week | 2016-12-13. 2016-12-12 was a Monday, so it is not itself a decision date. Single-name lookup is legal from 2016-12-12 and is still a gap: no IEX bars were loaded |
| GDELT sample | 430,941 rows kept from local `1979.zip`. SQLDATE 1979-01-01 .. 1979-12-31. DATEADDED 2013-02-03 and 2013-02-06. First publication 2013-02-04. First decision week that can see them: 2013-02-05 (365 buckets). That week is a shock `gdelt_corpus_release`. Event count for the 2013-02-05 SQL window is 0, with gap `gdelt_corpus_has_no_events_this_week` |
| Weeks with any GDELT row visible | 717. The 1979-01-02 packet's gaps include `gdelt_unpublished` |
| Market months scored by the orchestrator | 564: every JKP month from 1979-01 through 2025-12. The file ends 2025-12, so 2026-01 is still `earns` at the last week and is not scored |
| Ending book NAV | 1.041. That is the 3% exploratory cap applied to M0, not a claim of edge |
| Hit rate / mean Brier | 0.569 / 0.246 on those 564 months. A constant probability near 0.55 produces a Brier in that neighbourhood. Do not read it as skill |
| LLM | 1 attempt, then `blocked_no_provider`. 0 debates completed. No transcript |
| Before 07:30 Lisbon on 28 Oct 2026 | Weekly path: already finished. Full GDELT corpus and the monthly LLM debates: not done, and not claimed |

1979-01-02 gaps on the real corpus: `ust_10y`, `eurusd`, `gdelt_unpublished`. CPI-U NSA is present (BLS fetch, month+2). Treasury starts 1990 (9,211 daily 10y points through 2026-10-27). EURUSD starts 1999 (7,123 points). The decade table in `progress.json` is measured from those files. `gdelt_event_days` in the 1970s is 365 and `gdelt_buckets_published` in the 1970s is 0: the events are dated 1979 and the release is dated 2013.

## What is done tonight vs what is not

| Piece | Tonight |
|---|---|
| Weekly deterministic path across the full grid | Runs in one process, no wall-clock idle. Minutes, not days |
| Point-in-time gate, sizing, brakes, external score, experience ledger | Yes, on the series that actually loaded |
| 1979 GDELT sample | Yes, with DATEADDED + 1 day |
| Full GDELT history (master + daily files through 2026-10-26) | Not loaded. News after the 1979 event days is a gap |
| IEX daily bars from 2016-12-12 | Not built (multi-GB pcaps per day). Full mode records the gap |
| Monthly LLM debates through 2026 | Not run. No provider. Fail closed |
| "Decades of experience" as a finished claim | Only after `progress.json` says `phase: done`. The ledger then holds one row per week that was actually stepped, including abstentions |

Tests: `python3 -m unittest tests.test_historical_sim`.
