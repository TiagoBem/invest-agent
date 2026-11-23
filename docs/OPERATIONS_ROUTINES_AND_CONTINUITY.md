# Operations: routines, quota continuity and publication

Part of the onboarding set; hub: [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md). Written 27 Oct 2026, late evening (Europe/Lisbon, UTC+0; the box clock is set to that zone). This page answers three questions: what runs on its own and when, how long jobs survive quota exhaustion, and how work reaches GitHub.

---

## 1. Principles behind the schedule
- **One owner-facing voice.** Every routine reports to the owner's Grok Bot chat (pt-PT) through ORQ. Bots do not message the owner directly.
- **Files first.** Each routine reads and writes files in the repo; the chat message is a summary of what is on disk.
- **The quiet window 07:15–09:30 Lisbon** belongs to the daily pipeline. Nothing else writes git or debates in it.
- **Fail closed.** A routine that cannot complete records the failure and stops; it never fabricates output to look complete.
- **Routines are registered in the Grok Bot routines system**, not in cron on the box. Their definitions live there; this page is the human-readable inventory. Any change to a routine updates this table in the same session.

---

## 2. Routine inventory (as of 27 Oct 2026 evening; 2 Nov rows marked)

| Lisbon time (US trading days unless noted) | Routine | What it does | Why | Output |
|---|---|---|---|---|
| 07:30 | Daily report | `scripts/daily_routine.sh` (pins data, ten-role report DAG, forecast gate, host-session queue answering, `daily_summary.py`); reads hist-sim lessons with `read_lessons` — **`--root rule` until the lived pass reached ≥ 500 days**, then lived is eligible | Daily research and forecasts; experience lines for the metacognition section | Full report content to the owner's chat; `daily/<date>/` |
| 09:00 (2 Nov) | Pre-DAC | X drop (`x_narrative_drop.py --print-queries` → x connector → `--assemble` → `--check`), `gdelt_prefetch.py --window-minutes 15`, `dac_repack.py` (Fed/ECB RSS, BLS/BEA/Eurostat calendars, packet refresh) | Fresh narrative, news and calendars before the freeze (D-137, D-139) | `scratch/xraw/<date>/`, `data-cache/gdelt/<date>/`, refreshed `00_pacote.json` |
| 09:30 | DAC | Freezes `debate/<date>/00_pacote.json`, runs round 0 → verdict with the six bots, attaches `INJECT_<ROLE>.md` priors, writes `90_veredicto.md` and `orders_intent.json` (or none) | The decision layer (`DAC_OPERATIONS.md`) | Debate files; after the verdict `dac_close_day.py --root debate/<date> --close` (D-138, `DAC_OPERATIONS.md` §10.3); summary in Message 1 |
| 14:00 (15:00 from 2 Nov) | EXE Alpaca | `alpaca_daily_cycle.py --protocol 002 --dry-run`, read the plan, then `--submit`; reconcile | Execution of approved decisions; separation of duties | `reports/alpaca_paper/<date>.md`, ledger; Message 1 |
| 16:45 (17:45 from 2 Nov) | Midday exits | `--protocol 002 --session-phase midday` — exit-only | Stops, targets, daily loss limit | Ledger; note to ORQ |
| 19:30 (20:30 from 2 Nov) | Close | `--protocol 002 --session-phase close --submit` — flatten tactical, marks | Day-trading only; no overnight tactical risk | Message 2 (day close, equity vs SPY) |
| 21:00 daily | GitHub sync | `scripts/sync_github.sh` (gated export + push); unblocked again on 2 Nov (§5.4) | Standing permission to keep the private repo current (D-085) | Push or a refusal reason |
| 21:00–07:00 every 30 min (:00 and :30) | Hist-sim host drain | If requests are pending in `advanced_lived/host_queue/`, answer them (`host_peek` → `host_answer`) in batches; append milestones to `host_responder_status.jsonl`; update `control/status.json` | Keeps the lived pass moving overnight without a human, so the 300 s rule fallback is rarely hit | Status lines; short message only on milestones or problems |
| 1 Nov 2026 00:15 (one-shot) | Quota check only | Read `control/status.json`. If `phase` is `paused_quota`, leave the runner stopped (D-129). Do not set `phase: running` from this job | The hold stays until a person lifts it | One message only if the phase was already `running` |
| Saturday | Weekly review | Scoreboard, matured forecasts, loss post-mortems, objection catalogue | Learning loop | Report section |

D-169: every EXE slot runs `--dry-run` first and then `--submit` within 45 minutes with the same `--session-phase`; the submit sends only orders the dry-run showed (exit 4 = refused unplanned orders; re-run the dry-run, read it, then submit). D-170: `scripts/ensure_venv.sh --check` verifies the project venv; `daily_routine.sh` and `sync_github.sh` repair it once if it is missing.

The US-hour shift (14:00 → 15:00 etc.) is because Europe left summer time on 25 Oct 2026 while the US leaves on 1 Nov 2026; the US open is 13:30 Lisbon during 26–30 Oct and 14:30 from 2 Nov, and the US close is 21:00 Lisbon from 2 Nov (checked 2 Nov: close at 20:30 = 30 min before the bell; midday 17:45 = 11:45 ET; both Lisbon and New York stay on standard time until 29 Mar / 8 Mar 2027, so the next shift is 8 Mar 2027, when US hours move one hour earlier in Lisbon for three weeks). The 07:30, 09:00 and 09:30 slots do not depend on US time.

Routines that existed before and have ended: the 7-day pilot (20–26 Oct, `/workspace/invest-research`, never touched) and the unattended daily-report test week (21–27 Oct). Their history is in `CHANGELOG.md` and `DAILY_ROUTINE_RUNBOOK.md`.

---

## 3. Quota and continuity

### 3.1 Two meters, one budget
The owner's spending panel shows separate bars: **Grok Bot** (this bot, its routines, the six DAC teammates, the host drain — the lived pass draws on this one) and **Cursor Models** (cloud agents and coding sessions). An "Other Models" bar at 100% with On-Demand off blocks heavy cloud-agent work. The same job therefore costs quota from whichever product runs it: a host drain in a Grok Bot session hits the Grok Bot bar; a cloud coding agent hits Cursor Models. No tool on the box can read these meters; figures come only from screenshots the owner shares, and are never estimated in reports. On 27 Oct ~22:40 the Grok Bot bar was at about 41%.

### 3.2 The design rule
Every long job writes its state to disk after each unit of work and can be restarted with the same command. A quota pause is a wall-clock event only: the simulated calendar, the debate rounds and the paper book continue exactly where they stopped, as if no pause had happened.

| Job | Checkpoint | Resume |
|---|---|---|
| Lived hist-sim | `advanced_lived/state.json` after every day; `control/status.json` | Same runner command; truncates JSONL after `last_day`, continues |
| Rule baseline | `advanced/state.json` | Its own `--follow` loop; untouched |
| Daily report | `daily/<date>/manifest.json`, per-date lock, queue files | Re-run the same command (exit 10 → answer → resume) |
| DAC | One file per round in `debate/<date>/` | Resume at the last round with a file; past the deadline → default hold |
| Alpaca cycle | Hash-chained ledger; idempotent per date and phase | Dry-run first; never repeat `--submit` without reading the ledger |

### 3.3 Lived-pass pause/resume protocol
(Authoritative copy: `studies/historical_sim/advanced_lived/control/PAUSE_RESUME.md`; full text also in `HIST_SIM_GUIDE.md` §7.)
- **On exhaustion:** set `control/status.json` → `phase: paused_quota`, `paused_at_lisbon`, `last_day`, `days_done`, `reason: grok_bot_weekly_limit`. Leave the runner alone or stop it cleanly. Never answer with the rule brain just to keep moving.
- **On renewal:** read `status.json` and `state.json`. While `phase` is `paused_quota`, do not start the runner and do not clear the file. `run_advanced` refuses that phase and does not write the status (D-129). After a person sets `phase` to `running`, the same runner command resumes from disk.
- The overnight host drain does not clear `paused_quota`.

---

## 4. Box hygiene
- The box is one persistent Linux machine shared by all of the owner's agents; each agent has its own desktop. Files, installed tools and logins persist; processes may live in a different shell namespace than the one an executor sees.
- K19: the box once restored folders and wiped `.venv`. Every routine checks `ls .venv/bin/python` before running and recreates the venv without touching data if needed.
- Secrets live in `/home/box/.config/invest-agent/*.env` (0600): `alpaca_paper.env`, `env` (SEC contact), `eodhd.env` and others. Values are never printed; scripts report only the origin of a value.
- `scratch/`, `data-cache/`, `exports/`, `*.log`, `state/` are git-ignored.

---

## 5. Publication to GitHub

### 5.1 Two histories, by design
| Branch | Where | Content | Rule |
|---|---|---|---|
| `main` (local) | box only | Full private history: raw data snapshots, real analyses, registry, studies, logs | **Never pushed** |
| `publish/main` (local) | box | Sanitised export commits only (orphan lineage) | Updated by `scripts/build_publication.py --make-branch publish/main` |
| `origin/main` | GitHub `TiagoBem/invest-agent`, private | = `publish/main` | Fast-forward push of `publish/main:main` only |

Why: early private commits contain third-party data whose licences forbid redistribution (FRED, Yahoo, Stooq), and studies contain restricted-source values and Alpaca series. Rewriting the private history would destroy the audit trail; publishing a separate sanitised line keeps both. The export **drops** `data/`, `analyses/`, `registry/`, `research/`, `learning/`, `daily/`, `studies/`, `reports/`, `scratch/`, `exports/` and the AAPL assumption files. Consequence for documentation: anything that must be readable on GitHub lives under `docs/` (this is why the pause/resume protocol is copied out of `studies/`).

### 5.2 Gates (all fail closed; nothing is pushed on any failure)
`scripts/sync_github.sh`: quiet-window refusal; daily lock check; commits completed daily outputs; optional `-m` commit of pending work (only when no other worker has uncommitted changes — never while hist-sim runners write untracked files); full test suite in a clean worktree; `docs_ledger.py --check`; remote must be private and owned by user TiagoBem; `origin/main` must be an ancestor of `publish/main`; export build with licence redaction, email scan, secret-**value** scan of every key in `~/.config/invest-agent/*.env`, gitleaks, tests inside the export; fast-forward push through a one-shot credential helper reading `GITHUB_INVEST_AGENT_TOKEN` from the environment (never written to config or URL); post-push verification. A local `pre-push` hook refuses any ref other than `publish/main → main` and any `publish/main` sharing history with private `main`.

Commit identity: author and committer "Tiago Bem" with the GitHub noreply address (D-110); subjects are conventional one-liners (`feat:`, `fix:`, `docs:`, `chore:`), never "Sanitised export of …". Personal emails and secrets never appear in messages or metadata (D-112).

### 5.3 Merge history highlights
| Commit on GitHub `main` | What | Notes |
|---|---|---|
| `cb62ae7` | docs: multi-bot DAC design Phase 0 (D-106..D-108) | 26 Oct |
| `e736b05` | feat: DAC Phase 1 bots, Alpaca fill sync, DECK rehearsal | 26 Oct |
| `976a0a4` | fix(publish): author Tiago Bem and conventional subjects (D-110) | the one approved history rewrite (force-with-lease once) |
| `798412b` | **PR #1** feat: ALPACA-PAPER-002 paper cycle, M0 gate, SEC box env | D-113/D-114/D-115; merged 27 Oct ~20:27; dry-run OK |
| `c356544` | **PR #2** feat: historical operational sim 1979-01-02 → 2026-10-27 (weekly) | conflicts with main were resolved by a cloud agent before merge |
| `b79705f` | chore(daily): run outputs 2026-10-27 | regular export |
| `9657de1` | **PR #3** feat: lived daily hist-sim beside the rule_dac baseline | file-queue design from a cloud agent; not in the private tree; see `HIST_SIM_GUIDE.md` §6 |

### 5.4 Divergence resolved (2 Nov 2026, D-134/D-136)
Private `main` integrated PR #3 in `2bf6b52` (D-134). The first full export after it fast-forwarded GitHub `main` from `4a7bac6` to `1fb6de5` at 17:47 Lisbon on 2 Nov, with no file deleted relative to the remote (D-136). The 21:00 sync no longer needs to be held: it runs the normal gated export. If an export ever reports deletions relative to `origin/main` that are not intended, stop and investigate before pushing; never force-push.

| Commit on GitHub `main` | What | Notes |
|---|---|---|
| `1fb6de5` | export of private `main` with PR #3 integrated, D-133..D-136 | 2 Nov 17:47 Lisbon; fast-forward |

Documentation-only publications, when needed between full exports, are added as a fast-forward commit on top of `origin/main` containing only `docs/`/`README.md` changes, authored per D-110, passing gitleaks and the email/secret scans, and pushed as `publish/main:main`.
