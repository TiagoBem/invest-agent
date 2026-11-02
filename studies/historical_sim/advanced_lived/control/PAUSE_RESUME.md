# Lived hist-sim — pause / resume (quota)

Goal: if Grok Bot weekly quota is exhausted mid-pass, the work looks continuous after renewal: same clock, no invented days, resume from `state.json`.

## Durable state (never delete)
- `studies/historical_sim/advanced_lived/state.json` — last_day, pending, agg
- `decisions.jsonl`, `lessons.jsonl`, `progress_advanced.json`
- `host_queue/requests|responses`
- `control/status.json` — `running` | `paused_quota` | `done`

## On quota exhaustion
1. Write `control/status.json` with `phase: paused_quota`, `paused_at_lisbon`, `last_day`, `days_done`, `reason: grok_bot_weekly_limit`.
2. Leave the Python runner as-is if still alive, or stop it cleanly; **do not** answer with rule_dac just to keep moving during a known quota pause (better wait than poison host coverage).
3. Disk state is the source of truth — nothing is lost.

## On quota renewal
1. Read `control/status.json` and `state.json`.
2. While `phase` is `paused_quota`, do not start the runner. Both runners refuse that phase and do not rewrite `status.json`: the host-queue runner that owns this directory (`scripts/historical_sim/advanced.py --out-dir studies/historical_sim/advanced_lived`, D-134) and the PR #3 file-queue runner (`advanced_batch.py` / `run_advanced`, D-129). A person sets `phase` to `running` only when the hold is lifted. The dreaming job and the fan-in close do not clear this hold.
3. After the phase is `running`, the same runner command resumes from disk: `python3 -m scripts.historical_sim.advanced --out-dir studies/historical_sim/advanced_lived --host-queue studies/historical_sim/advanced_lived/host_queue --host-wait 300 --target 2026-10-27`, then drain the host queue (`host_peek` → `host_answer`). Answered days stay answered. This directory has one writer (D-134, `control.assert_single_writer`); the file-queue runner needs its own `--studies-dir`.
4. Append a line to `control/resume_log.jsonl` when a resume actually starts.

## Pre-resume enrichment (D-141, 2 Nov 2026)
Done while the hold stayed in place; `status.json` was not modified. Before the first resumed day:
1. Refresh the extra channels: `python3 -m scripts.historical_sim.prepare_pit` (Treasury curve, ECB crosses, NY Fed EFFR/target, CFTC TFF → `data-cache/historical_sim/agg/pit_ext.json`; four sources should report `ok`).
2. The runner writes packet v2 and prompt `dac-m0-daily-2` for new days only, and `host_queue/STANDING_RULES.md` on start.
3. Host drain: `host_peek.py --rules` once per host session, then `host_peek.py` → answer with targets (with `evidence` ids), the D-126 `roles` block and `lesson` → `host_answer.py --require-roles`. The unanswered v1 request for 2005-09-01 is stale and is skipped, not deleted.
4. Each new day carries `fan_in` (COMPLETE / DEGRADED / NO_TARGETS). `progress_advanced.json` shows the tally.
Details: `docs/HIST_SIM_GUIDE.md` §7.1 and `docs/proposals/HIST_SIM_PRE_RESUME_ENRICHMENT_2026-11-02.md`.

## Continuity semantics
- As-of clock is historical (force-advance); wall-clock gaps do **not** create holes in the simulated timeline.
- Days already answered stay answered; resume never rewrites them.
- Code paths for schema checks, tool-printed numbers, fresh-context ADV and the Time Machine are loaded by the host prompt and by `inject_role_expertise` whether or not the runner is moving.
