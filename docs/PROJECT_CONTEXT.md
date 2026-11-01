# Project context: the single entry point for a new agent

**Read this page first.** It is the hub of the invest-agent documentation set. It explains what the project is, why it is built the way it is, what is running right now, and where every deeper document lives. An agent that reads this page and the four deep pages linked in §2 should be able to operate the project without asking anyone for background.

Written 27 Oct 2026 (late evening, Europe/Lisbon, UTC+0). Living document: every material change to the simulation, the DAC team, the routines or the publication flow updates this page in the same commit.

Provenance tags follow `docs/README.md`: **[repo]** verified in files or commits, **[chat]** stated by the owner in conversation, **[inference]** an interpretation or proposal.

---

## 1. What the project is, in one page

### 1.1 Purpose
invest-agent is a personal, multi-asset investment research and paper-trading system for one owner (Tiago Bem). The long-term vision, internally called the "Crystal Ball" (`PROJECT_MASTER_PLAN.md`), is a system that:

- analyses markets globally (fundamental, technical, macro, events);
- writes a daily report in European Portuguese that explains its reasoning and teaches;
- registers forecasts **before** outcomes are known and scores them afterwards (Brier, calibration);
- learns continuously without weight updates (lessons, playbooks, scored track records);
- trades **paper only** (Alpaca paper account), as aggressively as the frozen protocol allows, with the stated aim of maximum growth;
- never touches real money. No real-money path exists in the code.

The ambition is maximal; status claims are evidence-only. This tension is deliberate and recorded (K14 in `KNOWN_FAILURES_AND_LESSONS.md`): the owner asked for "a money machine", and the project answers with a system that is ambitious in scope but refuses to call anything an edge until prospective, pre-registered evidence says so.

### 1.2 Hard constraints (non-negotiable)
| Constraint | Detail | Where it is enforced |
|---|---|---|
| Paper only | Alpaca **paper** account `ALPACA-PAPER-001`. Host allow-list and a `PA…` account assertion in the adapter. No live host anywhere | `agent/broker/`, D-101, protocols 001/002 |
| Free data only | No paid vendor without explicit owner approval. Free tiers only (SEC, US Treasury, ECB, BLS, JKP, GDELT metadata, IEX HIST, Alpaca in-memory). FRED excluded, Tiingo forbidden, Alpha Vantage only for technical tests, GDELT metadata only, Alpaca market data in memory only (D-102) | `agent/core/` source contracts, `DATA_SOURCES_AND_LICENSES.md` |
| No On-Demand | Cursor/Grok Bot On-Demand usage stays off. The quota is the real budget, which is why every long job checkpoints to disk and resumes | `COSTS_AND_LIMITS.md`, §6 of this page |
| Secrets | Keys only in `~/.config/invest-agent/*.env` (mode 0600) on the box, or the platform secret store. Never printed, never pasted into bot messages, never in git or commit metadata. The publication gate scans for their **values** | `scripts/build_publication.py`, D-112, `SECURITY.md` |
| Git | Remote is the private repo `TiagoBem/invest-agent` only. Never public, never force-push (one documented exception, D-110). Commits authored as Tiago Bem (GitHub noreply), conventional one-line subjects | `scripts/sync_github.sh`, `.git/hooks/pre-push`, D-110 |
| Language | Conversation with the owner in European Portuguese (pt-PT). Code and code-adjacent docs in English; some living design docs are in pt-PT (`TEAM_ADVERSARIAL_DEBATE.md`, the daily plan) | — |
| Pilot | `/workspace/invest-research` is a separate pilot repo and is never touched | D-001 |
| Quiet window | 07:15–09:30 Lisbon: no syncs, no debate; the daily pipeline runs | `sync_github.sh` refuses inside it |
| Method | Pre-register before looking; never re-tune a rejected spec on the same data; the locked holdout (2024-10..2026-09) opens once under a frozen protocol; baseline p = 0.5; point-in-time values only; abstaining beats inventing | `HYPOTHESIS_FACTORY.md`, `FORECAST_EVALUATION.md` |

The verbatim standing rules from the owner are in `NEXT_AGENT_HANDOFF.md` ("Standing rules"). They override anything on this page if the two ever disagree.

### 1.3 The three layers that exist today
1. **Research and daily report pipeline** (`agent/`, `scripts/daily_routine.sh`): pins free data, runs a ten-role in-report agent DAG (`AGENT_ROLES.md`), registers forecasts through a deterministic gate, writes `daily/<date>/report.md`.
2. **Paper execution** (`scripts/alpaca_daily_cycle.py`, `agent/broker/`, `agent/paper/`): runs protocol ALPACA-PAPER-001 by default and ALPACA-PAPER-002 with `--protocol 002`, with a hash-chained broker ledger `studies/paper/broker_ALPACA-PAPER-001.jsonl`.
3. **Decision layer: the DAC team** (seven separate Grok Bot agents debating over files in `debate/<date>/`), plus the **historical operational simulation** that gives those roles accumulated "lived" experience before they decide live.

---

## 2. Documentation map

### 2.1 The four deep pages written for onboarding (read in this order)
| Page | What it covers |
|---|---|
| [`DAC_OPERATIONS.md`](DAC_OPERATIONS.md) | The adversarial team ORQ/ADV/RSK/QNT/MAC/JUI/EXE in operation: roles, debate-to-consensus philosophy, daily flow from 28 Oct, protocols 002, M0 and the brakes, expertise distillation and injection, bot ids, messaging conventions |
| [`HIST_SIM_GUIDE.md`](HIST_SIM_GUIDE.md) | The historical simulation end to end: weekly 1979 path, the `rule_dac_v1` daily baseline, the host-lived daily pass, the parallel file-queue implementation from PR #3, point-in-time rules, gaps, files, commands, numbers, leakage |
| [`OPERATIONS_ROUTINES_AND_CONTINUITY.md`](OPERATIONS_ROUTINES_AND_CONTINUITY.md) | Every scheduled routine (what fires, when, why, where it reports), quota pause/resume semantics, the overnight host drain, GitHub publication mechanics and merge history |
| This page, §7–§9 | Boot sequence for a new agent, runtime state pointers, open risks and what is not evidence |

### 2.2 Pre-existing documents these pages build on (not duplicated)
| Topic | Authoritative document |
|---|---|
| Rules verbatim, mission, paths, open questions | `NEXT_AGENT_HANDOFF.md` |
| What is real today (status ladder, test counts) | `CURRENT_STATE.md` |
| Vision, phases | `PROJECT_MASTER_PLAN.md` |
| DAC design rationale, literature, briefs, bot ids | `TEAM_ADVERSARIAL_DEBATE.md` (pt-PT, D-106..D-109, §4.8 = M0) |
| Daily plan from 28 Oct (calendar, sleeves, M0+, arena, snowball learning) | `proposals/PLAN_DAILY_ROUTINE_FROM_2026-10-28.md` (pt-PT) |
| Metacognition research and M0 rationale | `proposals/METACOGNITION_DAC_LEARNING_2026-10-27.md` |
| Paper protocols | `protocols/ALPACA_PAPER_001_BASKET_SUBSET.md` (frozen), `protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md` (frozen, D-113) |
| Weekly hist-sim design and recorded run | `proposals/HISTORICAL_OPERATIONAL_SIM_2026-10-27.md` |
| Earliest-anchor decision (1979-01-02) | `proposals/HIST_SIM_EARLIEST_ANCHOR_CANDIDATES_2026-10-27.md` |
| Daily `rule_dac_v1` design | `proposals/HIST_SIM_ADVANCED_DAC_M0_2026-10-27.md` |
| PR #3 file-queue lived design (remote only, see §8.3) | `proposals/HISTORICAL_SIM_ADVANCED_2026-10-27.md` |
| Expertise distill + inject | `proposals/DAC_EXPERTISE_INJECTION_2026-10-27.md` |
| Daily pipeline procedure (exit codes, queue answering, §2b lessons, §2c expertise hook) | `DAILY_ROUTINE_RUNBOOK.md` |
| Every decision with owner and reason | `DECISION_LOG.md` (D-001..D-115 locally; D-116/D-117 exist on the remote, see §8.3) |
| Mistakes already made | `KNOWN_FAILURES_AND_LESSONS.md` (K1..K20) |
| Publication rules | `PUBLISH_PLAN.md`, `SECURITY.md`, D-085, D-110, D-112 |

---

## 3. Why the project is shaped this way (the reasoning, not only the result)

**Most ideas fail, so the system is built to reject.** By 27 Oct 2026 the hypothesis factory had rejected 61 hypotheses in development; factor timing scored 0/9 with PBO 0.94; COT signals 0/38 (`EXPERIMENT_LEDGER.md`, D-091). The dominant risk is believing a bad idea, not missing a good one. Every structural choice follows from that: pre-registration with hashes, a locked holdout, red teams with placebos, and a dedicated attacker bot (ADV) in the decision layer.

**One mind arguing with itself is not a debate.** Before 26 Oct, the challenger and risk officer inside the daily report read the same packet in the same run as the analysts. The DAC team (D-106/D-107) moves those roles into separate agents with separate memories, so objections can be genuinely independent, a separate judge (JUI) scores against the market instead of against the other bots, and the executor (EXE) never decides what to buy. Independence is still partial because every bot runs on the same base model; the blind round 0, role-specific packets and the measurement hypothesis H-DAC-1 exist because of that.

**Confidence must not grow without evidence.** LLM debate tends toward conformity and escalating confidence. Metacognition M0 (D-114) makes this mechanical: every bet records a blind pre-debate probability and a post-debate probability; if confidence rises without a new evidence id, size is computed from the pre-debate number. The gate is deterministic code (`agent/debate/m0.py`), never a model.

**Experience without leakage.** The owner wanted the team to arrive at day 1 with "decades of experience". Weights cannot be trained, so the project built an **operational simulation**: a clock that walks forward through history, only ever showing data whose publication time is at or before the as-of instant, scoring every call when the outcome is later published, and writing lessons. The experience is then distilled into per-role playbooks and injected into each bot's memory. Every place where a 2026 model could know the future is labelled `parametric_leakage_risk`.

**The quota is the budget, so everything resumes from disk.** On-Demand stays off. Long jobs (the lived pass, debates) checkpoint after every unit of work; a quota pause is a wall-clock gap, never a hole in the simulated calendar.

**Only one writer to git.** ORQ alone commits and pushes, through a gated script, to avoid conflicts and accidental secrets. The GitHub repo receives a sanitised export line, never the private history (§8 of the operations page).

---

## 4. The DAC team at a glance
Full detail in [`DAC_OPERATIONS.md`](DAC_OPERATIONS.md) and `TEAM_ADVERSARIAL_DEBATE.md`.

| Code | Name | Teammate id | Job in one line |
|---|---|---|---|
| ORQ | Financial Orchestrator (the main Grok Bot) | `eefec209-7ed6-46a6-b689-f36f8c40b89b` | Convenes, synthesises, decides within rules (only toward less risk on overrule), reports to the owner, sole git writer |
| ADV | Advogado do Diabo | `d406e9f3-e7fd-4d77-b3d6-da95ac703a42` | Attacks every thesis with material, falsifiable objections; never proposes trades |
| RSK | Guardião de Risco | `6537f2c2-0f5c-44eb-812e-0dfcdc4d2ccc` | Sizes (≤ ½ Kelly, protocol caps), defines exit before entry, holds a veto only the owner can override |
| QNT | Quant & Investigação | `be23245e-adee-4bb1-8e87-a17534f9bb06` | Proposes data-backed theses; runs the hypothesis factory |
| MAC | Macro & Eventos | `f2962d39-7cf0-4e3e-86b5-349448025fb8` | Rates, FX, calendar, 8-K/earnings, news metadata; context and event theses |
| JUI | Juiz de Calibração | `6b3e9aa8-4e38-4d2b-a2b5-5001b5153853` | Does not debate; checks scorability, registers forecasts, scores Brier/calibration, keeps the per-bot scoreboard |
| EXE | Executor Paper | `f36e9726-0090-461d-8076-57dd06964802` | Runs the Alpaca paper cycle (dry-run → submit), reconciles, reports; never chooses assets or sizes |

Short message prefixes between bots: `ORQ →`, `EXE:`, `JUI → ORQ:` and so on. A bot that does not answer in time is skipped (Leve mode); its position is never invented.

---

## 5. The historical simulation at a glance
Full detail in [`HIST_SIM_GUIDE.md`](HIST_SIM_GUIDE.md).

| Tree | What | Clock | Status at 27 Oct 2026 ~22:45 Lisbon |
|---|---|---|---|
| `studies/historical_sim/` (`ledger.jsonl`, `progress.json`) | Weekly deterministic path, M0 sizing, monthly debate slot (blocked: no provider) | Every 7 days, 1979-01-02 → 2026-10-27, 2,496 weeks | `done` (87 s wall time). 0 LLM debates |
| `studies/historical_sim/advanced/` | Daily `rule_dac_v1` baseline: deterministic QNT/MAC/ADV/JUI/RSK + M0 every weekday | 6,997 weekdays 2000-01-03 → 2026-10-27, then `--follow` | History done; `following_live` (PID 200542 in the runner's process namespace). **Never touch** |
| `studies/historical_sim/advanced_lived/` | Host-lived daily pass: the same packets answered by a Grok Bot host via a file queue; rule fallback after 300 s | Same 6,997 weekdays | Running (PID 206503): ~700/6,997 days, last day ≈ 2002-09, host brain on all but 4 days |

Expertise injections from the lived pass: **#1** at 438 days (through 2001-09-05), **#2** at 690 days (through 2002-08-23), confirmed by all six bots on 27 Oct 2026 ~22:45 Lisbon. Next re-syncs at 1,000 / 2,500 / 5,000 / 6,997 days.

---

## 6. Quota, pause and resume at a glance
Full detail in [`OPERATIONS_ROUTINES_AND_CONTINUITY.md`](OPERATIONS_ROUTINES_AND_CONTINUITY.md) §3.

- Two separate meters exist in the owner's spending panel: **Grok Bot** usage (the lived pass, the DAC bots and routines draw on this one) and **Cursor Models** (cloud agents and coding). An "Other Models" bar at 100% with On-Demand off blocks heavy cloud-agent work. No tool on the box can read these meters; figures come only from screenshots the owner shares.
- If the Grok Bot quota runs out mid-pass, `studies/historical_sim/advanced_lived/control/status.json` is set to `phase: paused_quota`. Days are **not** filled with the rule brain just to move forward.
- While that phase is `paused_quota`, the runner stays stopped. `run_advanced` refuses to start and does not rewrite the status file (D-129). A person sets `phase` to `running` before any resume. Wall-clock gaps do not create holes in the simulated calendar once the runner is allowed to continue.

---

## 7. How a new agent boots (ordered)

1. **Read**, in order: this page → `NEXT_AGENT_HANDOFF.md` (rules verbatim) → `CURRENT_STATE.md` → `KNOWN_FAILURES_AND_LESSONS.md` → `DAC_OPERATIONS.md` → `HIST_SIM_GUIDE.md` → `OPERATIONS_ROUTINES_AND_CONTINUITY.md`. Then the topic document for the task at hand (§2.2).
2. **Check the environment** (the box restored folders and wiped `.venv` once, K19):
   ```bash
   cd /workspace/invest-agent
   git status --short && git log --oneline -5
   ls .venv/bin/python
   date   # the box clock is Europe/Lisbon
   ```
3. **Check runtime state without touching it** (§8). Read files; do not restart, kill or edit runners.
4. **Know what is forbidden before doing anything**: real money, paid services, On-Demand, printing keys, force-push, touching the pilot, touching `studies/historical_sim/advanced/`, deleting simulation state, re-tuning rejected specs, opening the holdout, inventing data.
5. **When the task changes the system**, update the living docs in the same commit (this page first), append a line to `CHANGELOG.md`, record a `D-xxx` in `DECISION_LOG.md` if a decision was taken, and publish through the gated flow (`OPERATIONS_ROUTINES_AND_CONTINUITY.md` §5).

### 7.1 Never invent data
If a channel is missing, the value is null with a reason, the gap code is written, or the role abstains. This applies to prices, news counts, probabilities, citations, quota percentages and bot positions. The simulation's gap codes (`gdelt_unpublished`, `iex_bars_not_loaded`, `ust_10y`, `eurusd`, …) are part of the record, not errors to paper over.

---

## 8. Current runtime state: where to look

| Question | Look at | Notes |
|---|---|---|
| Is the lived pass running, and where is it? | `studies/historical_sim/advanced_lived/progress_advanced.json`, `control/status.json`, `run.log`, `runner.pid` | `phase`, `days_done`, `last_day`, `brain_days`, Brier pre/post |
| Next unanswered host request | `python3 scripts/historical_sim/host_peek.py` | Prints `NONE` when the queue is empty |
| Host drain progress | `studies/historical_sim/advanced_lived/host_responder_status.jsonl` | One line per drain milestone |
| Rule baseline | `studies/historical_sim/advanced/progress_advanced.json` | `following_live`; read only |
| Latest lessons | `python3 -m scripts.historical_sim.read_lessons --n 5 [--root lived|rule]` | Morning routine uses `--root rule` until lived ≥ 500 days (now passed; switching is an ORQ decision) |
| Expertise dossiers and inject briefs | `studies/historical_sim/advanced_lived/expertise/` (`EXPERTISE_INDEX.md`, `<ROLE>.md/.json`, `INJECT_<ROLE>.md`) | Regenerated by `inject_role_expertise` |
| Paper account | `studies/paper/broker_ALPACA-PAPER-001.jsonl`, `reports/alpaca_paper/<date>.md` | Never edit the ledger |
| Today's debate | `debate/<Lisbon date>/` (`90_veredicto.md`, `orders_intent.json`) | No `orders_intent.json` = no tactical orders |
| Kill switch | `state/BROKER_KILL` | Exists = trading stopped; re-arm only on the owner's explicit message |

### 8.1 Processes that must not be killed
| PID (27 Oct 2026) | Command | Why |
|---|---|---|
| 200542 | `python3 -m scripts.historical_sim.advanced --follow` (default out dir `advanced/`) | Rule baseline following live data every 6 h |
| 206503 | `python3 -m scripts.historical_sim.advanced --out-dir studies/historical_sim/advanced_lived --host-queue studies/historical_sim/advanced_lived/host_queue --host-wait 300 --target 2026-10-27` | The lived pass |

PIDs can change after a restart; `runner.pid` and `progress_advanced.json` (`pid`) are the current source. Executor shells may run in a separate process namespace and therefore not see these PIDs in `ps`; absence from `ps` in one shell is **not** proof that a runner died. Check `progress_advanced.json` `updated_utc` and the request/response timestamps instead.

### 8.2 The working tree is shared with live runners
`studies/historical_sim/advanced_lived/` is currently **untracked** in git and is written continuously. Commits made while runners are live stage explicit paths only (docs, code), never `git add -A`. `scripts/historical_sim/host_peek.py` carries a small uncommitted output-format change made by the host drain; leave it to the drain owner.

### 8.3 Divergence between the private tree and GitHub (important)
GitHub `main` is ahead of the box's sanitised `publish/main` by PR #3 (`9657de1`, "lived daily hist-sim beside the rule_dac baseline"), produced by a cloud agent on branch `cursor/advanced-historical-sim-81a2`. That PR adds a **different implementation** of a lived pass (`advanced_batch.py`, `debate_file.py`/`FileDebateProvider`, `sessions.py`, `run_advanced.sh`, `agent/learning/hist_sim_lessons.py`, `--retry-timeouts`, D-116/D-117) that is **not present in the private `main`** on the box. The run actually executing on the box is the local `advanced.py --out-dir … --host-queue …` path. Consequences:

- **Hold `scripts/sync_github.sh` (including the 21:00 routine) until the private `main` integrates PR #3.** The 27 Oct docs publication (`de7c979`) fast-forwarded local `publish/main` onto GitHub `main`, so the script's ancestry check now passes; an export built from the current private HEAD would therefore add a commit that deletes PR #3's files from GitHub (no force involved, but a real regression). Before PR #3 was integrated locally the script refused with "diverged"; that guard no longer applies.
- Both implementations target `studies/historical_sim/advanced_lived/` and both write a file called `lessons.jsonl` with **different schemas**. Do not start `run_advanced.sh` against the same directory while the host-queue runner owns it. Details: `HIST_SIM_GUIDE.md` §6.
- `--retry-timeouts` exists only in the PR #3 path. The running host-queue runner has no such flag; days that fell back to `rule_dac_v1` stay rule.

---

## 9. Open risks, known gaps, and what is NOT evidence

### 9.1 Not evidence of a live edge
- **Coin-flip statistics.** Hist-sim Brier scores sit around 0.25 on daily signs (the coin-flip value). Lived pass at 690 days: QNT hit 52.8%, MAC 50.8%, JUI 48.5%, RSK sign-right 46.9%, ADV 52.4% on n = 84. Rule baseline over 6,997 days: debate "helped" 6,545 times and "hurt" 6,764 times. The weekly path's 0.569 hit rate and NAV 1.041 are what a constant ~0.55 probability and a 3% cap produce. None of this is skill.
- **Parametric leakage.** Every host-answered day is flagged `parametric_leakage_risk: true`: a 2026 model may "remember" 2000–2026 outcomes even when the packet is clean. Lived-pass numbers are experience with that label, not clean out-of-sample results. Only the `rule_dac_v1` baseline is leakage-free by construction.
- **Paper P&L** (Alpaca or simulated NAV) is never statistical evidence (protocol 002 §1). The simulation charges no fees or slippage; EXE P&L there is gross.
- **"Unrefuted" is not "validated."** A thesis that survives the DAC is a candidate at exploratory size. Only prospective, pre-registered, JUI-scored forecasts raise its tier.
- **Distilled ≠ debated.** The expertise briefs are the host brain's performance *in each role*, not each bot's own track record. The real bots did not take part day by day (honest trade-off in `DAC_OPERATIONS.md` §6).

### 9.2 Known gaps
| Gap | Effect | Status |
|---|---|---|
| GDELT: only the local 1979 sample, visible from 2013-02-04 (DATEADDED + 1 day) | No news channel in practice | Full corpus not aggregated |
| IEX single-name bars from 2016-12-12 not built | Single-name lookups legal but empty (`iex_bars_not_loaded`) | Multi-GB pcaps per day |
| Treasury 10y from 1990, EURUSD from 1999, JKP ends 2025-12 | Reduced mode before those dates; last JKP month unscored | — |
| 0 LLM debates on the weekly path | `blocked_no_provider` | By design without a provider |
| Lived pass: 4 rule-fallback days (timeouts) | Those days stay rule in the host-queue runner | No retry flag in this runner |
| Role stats inside `state.json` (shown by `host_peek` as `HIT`) track the rule role functions | Host-in-role stats are re-derived from lessons by `export_role_expertise` | Read both with that in mind |
| Private tree vs GitHub divergence (§8.3) | Sync refused until integrated | Needs an integration commit |
| Same base model for all bots | Partial independence only | Blind round 0, H-DAC-1 |
| Numbering drift: the pt-PT daily plan calls metacognition "D-115" and protocol 002 "D-114"; `DECISION_LOG.md` is canonical: D-113 = protocol 002, D-114 = M0, D-115 = SEC box env | Confusing references | The log wins |

### 9.3 Open risks
Over-trading under the "maximum growth" goal (mitigated by RSK veto, turnover caps and the default "hold"); confidence escalation (M0); quota exhaustion mid-debate (default hold by 12:45/13:45, checkpoints); box resets wiping the venv (K19); stale broker ledger after late fills (K20, dry-run reconciliation fix); history rewrites on GitHub (forbidden; pre-push hook).

---

## 10. Glossary
| Term | Meaning |
|---|---|
| **As-of** | The simulated decision instant (21:00 UTC on the session day). Data is visible only if its publication time ≤ as-of |
| **PIT** | Point-in-time: using values as they were published then, not as revised later |
| **DAC** | Debate Adversarial até ao Consenso — adversarial debate-to-consensus; informally "Tribunal de Teses" |
| **M0** | Deterministic metacognition gate: pre/post probabilities, change reason, new-evidence ids; anti-escalation sizing |
| **M0+** | The plan's extension: forensic post-mortem of the exact step that broke an inference |
| **rule_dac_v1** | Deterministic role functions used as the leakage-free brain and as the fallback |
| **host brain** | A Grok Bot session answering the hist-sim request queue in all roles at once |
| **lived pass** | The daily simulation answered by the host brain (`advanced_lived/`) |
| **inject** | A ≤ 800-word per-role brief (`INJECT_<ROLE>.md`) placed in a bot's memory, replacing the previous one |
| **paused_quota** | `control/status.json` phase while the Grok Bot quota is exhausted |
| **publish/main** | Local branch holding only sanitised export commits; the only thing ever pushed to GitHub `main` |
| **Completo / Leve / Nenhum** | Full (≤ 3 rounds, all bots), light (author + ADV + RSK, 1 round), none |
