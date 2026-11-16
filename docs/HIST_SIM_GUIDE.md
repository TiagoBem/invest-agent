# Historical operational simulation: the complete guide

Part of the onboarding set; hub: [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md). Written 27 Oct 2026, late evening (Europe/Lisbon, UTC+0). Supersedes nothing: the design notes in `docs/proposals/` remain the per-component records; this page joins them into one story and records what is actually running.

---

## 1. What the simulation is, and what it is not

The simulation is **operational experience, not training.** No model weights change anywhere. A clock walks forward through history; at each step the system sees only information that had been **published** by that instant, makes the same kind of call the live team makes (probability, size, lesson), and is scored later, when the outcome is itself published. The output is a ledger of decisions, scored outcomes and written lessons, which is then distilled into per-role playbooks for the live DAC bots.

The owner's request on 27 Oct 2026 (voice call, evening) set the requirements: start as early as real, free, licensed data allows; force the clock forward after every completed cycle instead of waiting for wall time; zero look-ahead leakage; an external orchestrator scores against actual outcomes; accumulate experience up to 27 Oct 2026; warn about insufficient data rather than invent it. Cost in tokens was explicitly accepted. Those requirements explain every design choice below.

It is **not** a backtest of a strategy with tuned parameters, it is **not** evidence of a live edge (see §9), and it does **not** replace prospective forecasts registered before outcomes.

---

## 2. The three trees, side by side

| | Weekly path | Daily `rule_dac_v1` baseline | Host-lived daily pass |
|---|---|---|---|
| Directory | `studies/historical_sim/` | `studies/historical_sim/advanced/` | `studies/historical_sim/advanced_lived/` |
| Clock | Every 7 days (Tuesdays), 1979-01-02 → 2026-10-27 | US weekdays, 2000-01-03 → 2026-10-27, then `--follow` | Same weekday grid as the baseline |
| Steps | 2,496 weeks | 6,997 days | 6,997 days |
| Brain | M0 deterministic; monthly debate slot blocked (no provider) | Deterministic role functions QNT/MAC/ADV/JUI/RSK + M0 | Grok Bot host answers each day via a file queue; rule draft as fallback after 300 s |
| Leakage | None by construction | None by construction (`parametric_leakage_risk: false`) | Every host day flagged `parametric_leakage_risk: true` |
| Main files | `ledger.jsonl` (hash chain), `progress.json` | `decisions.jsonl`, `lessons.jsonl`, `progress_advanced.json`, `state.json` | same names as the baseline + `host_queue/`, `control/`, `expertise/`, `runner.pid`, `run.log`, `host_responder_status.jsonl` |
| Status 27 Oct ~22:45 | Done (87 s) | History done in ~1 min; `following_live` | Running, ~700/6,997 |
| Code | `scripts/historical_sim/{cli,batch,cycle,clock,corpus,load,prepare,ledger,debate,gdelt_parse}.py` | `scripts/historical_sim/advanced.py`, `advanced_debate_host.py` | same runner with `--out-dir/--host-queue/--host-wait`; helpers `host_peek.py`, `host_answer.py` |
| Design note | `proposals/HISTORICAL_OPERATIONAL_SIM_2026-10-27.md` | `proposals/HIST_SIM_ADVANCED_DAC_M0_2026-10-27.md` | this page + `advanced_lived/control/PAUSE_RESUME.md` |

**Rule of the house: the baseline tree `studies/historical_sim/advanced/` is never touched** — not restarted, not edited, not deleted. It is the leakage-free control against which the lived pass is read, and it keeps following live data.

A fourth, **parallel implementation** of a lived pass exists on GitHub only (PR #3); see §6.

---

## 3. Point-in-time rules (shared by all three trees)

The project solved look-ahead by attaching a **publication time** to every observation and filtering on it, rather than trusting observation dates.

| Series | Publication rule | Available from | Licence |
|---|---|---|---|
| JKP `usa`/`mkt` monthly US market excess | 00:00 UTC on the calendar day after month-end | 1926 (file ends 2025-12) | CC BY-NC 4.0 |
| BLS CPI-U NSA `CUUR0000SA0` | first day of month + 2, 00:00 UTC (`assumed_available`); unrevised NSA only | long history | public domain |
| US Treasury 10y par yield | next calendar day 00:00 America/New_York | 1990 (CSV empty before) | public domain; FRED is not a substitute |
| ECB EURUSD reference rate | rate date 16:00 Europe/Berlin | 1999 | ESCB reuse policy |
| GDELT 1.0 | 00:00 UTC the day after **DATEADDED** (never SQLDATE) | local `1979.zip` only; rows added 2013-02-03/06 → visible 2013-02-04/07 | metadata only |
| IEX single-name bars | legal from 2016-12-12 | not loaded | — |

Enforcement in code:
- `scripts/historical_sim/clock.py`: `as_of_dt(day)` = 21:00 UTC on the session day; the clock raises `LeakageError` if it would stall or move backward.
- `corpus.visible_points(...)`: returns only points with publication time ≤ as-of.
- `single_stock_bar` raises `LeakageError` before 2016-12-12.
- `agent_view(entries, as_of)`: the agent sees only ledger records at or before the clock; settlements sit on the week/day they became knowable.
- Outcomes settle **only when the next print is itself published**; a month's equity return is scored on the week it is printed, against the weight set before that print. No invented weekly or daily equity P&L.

### 3.1 Why 1979-01-02
GDELT 1.0 event dates start 1979-01-01 (a Monday and a US holiday), so 1979-01-02 is the first US session after the earliest licensed, free news-event source. Before 1979 there are prices (JKP from 1926) but no licensed news or geopolitics; NYT archives forbid AI use; Yahoo, Stooq, FRED, Tiingo, Ken French and Shiller remain blocked. The decision is locked in `proposals/HIST_SIM_EARLIEST_ANCHOR_CANDIDATES_2026-10-27.md`. Crucially, 1979 is the start of the **clock**, not a claim that a news feed existed then: the 1979 GDELT rows were released in 2013, so the 1979 clock cannot see them.

Modes: **reduced** 1979-01-02 .. 2016-12-11; **full** from 2016-12-12 (single-name IEX lookup becomes legal, but no bars are loaded, so it is recorded as a gap, never a price).

### 3.2 Why the daily passes start in 2000
A daily debate loop with a model answering each day costs real time and quota; starting at 2000-01-03 keeps 26 years of regimes (dot-com bust, 2008, 2020, 2022) while the free daily series (Treasury from 1990, ECB from 1999) are all present.

---

## 4. The weekly path (done)

One week = discovery of new prints since the previous as-of → packet → M0 decision or hold → optional debate slot → ledger append → clock advances.

**M0 on the weekly path:** trailing 12 published monthly US excess returns; exploratory half-Kelly from `agent.paper.sizing` with a 3% NAV cap, −20% brake halving size, −30% flattening; if a published week has ≥ 20 GDELT events and its conflict share is above the median of earlier published weeks, the weight is halved; probability the next month is positive = 0.55 if long, 0.45 if short, 0.50 if flat (`M0_deterministic`).

**Debate slot:** first week of each calendar month (quarterly if median latency exceeds 60 s), plus shock weeks. No LLM provider exists on the box (`NullProvider`), so the first attempt failed closed and the cadence is `blocked_no_provider`. No transcript was fabricated.

**Recorded result** (`progress.json`): 2,496/2,496 weeks, `phase: done`, 87 s wall time; 564 market months scored (1979-01 .. 2025-12); ending NAV 1.041 (the 3% cap on M0, not an edge); hit 0.569, mean Brier 0.246 (what a constant ~0.55 probability gives); 717 weeks with any GDELT row visible; first full-mode week 2016-12-13; 0 LLM debates.

Commands (repo root): `python3 scripts/historical_sim/cli.py prepare|batch|step|status|run`. Tests: `python3 -m unittest tests.test_historical_sim`.

---

## 5. The daily passes: `rule_dac_v1` baseline and host-lived pass

### 5.1 The daily DAC + M0 cycle (same contract in both)
Targets, each settled only when its next print is published:

| Target | Series | Settles |
|---|---|---|
| `ust10y` | US Treasury 10y par, daily | next published print (T+1 00:00 ET) |
| `eurusd` | ECB reference rate | next print (16:00 CET) |
| `us_mkt` | JKP US market excess, monthly | next monthly print; predicted when a new month appears |

The probability is always P(next print of S is above the last visible print). Per target, per day:

1. **M0 pre (BASE):** blind base rate — Laplace up-rate of the last 250 visible prints, stated before any debate.
2. **QNT proposes:** 20-print momentum z-score (12-month momentum for `us_mkt`).
3. **MAC proposes:** CPI-yoy 3-month delta + 5-print reversion (10y); US-10y 20-print z → USD (EURUSD); 10y 3-month change (equity).
4. **ADV attacks:** shrinks each proposer toward 0.5 according to its own scored record (binomial z of hit rate; n < 30 → half; last-20 hit < 0.40 → regime-break discount). Only already-revealed outcomes are used.
5. **JUI:** scorability (target printed within 7 days and its outcome will be published) and a Hedge-weighted verdict (weights = exp(−2·Δ decayed log-loss) over scored outcomes). The verdict is **M0 post**.
6. **RSK:** size = clip(½·(p − 0.5), ±3%); halves when drawdown < −10%; zero when |edge| < 1 pp or unscorable.
7. **Settlement + metacognition:** on reveal, Brier pre vs post, per-role hit stats, P&L (10y: duration-8 proxy; FX: spot return; equity: monthly excess), and a `broken_inference_note` naming which role pushed the wrong way (or "debate beat base").

### 5.2 Files (both daily trees)
- `decisions.jsonl` — one line per day: targets `{m0_before, m0_after, weight, scoreable}`, `brain`, `nav`, leakage flag.
- `lessons.jsonl` — `record_type: day` per day (roles, JUI, m0 before/after, RSK weight, settled outcomes with broken-inference notes, lesson, gaps, leakage flag) and `record_type: consolidated` per month (calibration pre/post, per-role hit / last-50 / Hedge weight, one-line lesson).
- `progress_advanced.json` — `phase` (`running` / `paused` / `following_live` / `done`), days done/total, s/day, ETA, Brier means, NAV, drawdown, `brain_days`, `pid`.
- `state.json` — checkpoint written atomically after **every** day: `last_day`, `pending` (unsettled calls), `stats`, `weights`, `agg`, `nav`, `peak`, `month`. **This file is the source of truth.** On restart, lines in the JSONL files after `last_day` are truncated, then the loop resumes at the next weekday. Nothing already answered is rewritten.

Every line is final once written and uses only data published by its as-of, so readers may use the files **mid-run**.

### 5.3 The `rule_dac_v1` baseline (`advanced/`)
Started 27 Oct ~21:15 Lisbon; the full 2000→2026 history completed in about a minute because the brain is deterministic. It then entered `--follow`: every 6 h it re-runs the free `prepare` (Treasury, ECB, BLS, JKP) and advances day by day into live dates (an as-of never lies in the future). Day 2000-01-03 was answered once by the host as a protocol proof (`brain_days: host 1, rule_dac_v1 6996`).

Recorded figures (6,997 days): Brier post vs pre — eurusd 0.2502 vs 0.2509, ust10y 0.2504 vs 0.2519, us_mkt 0.2449 vs 0.2446; debate helped 6,545 / hurt 6,764; NAV 1.031. Near coin flip: experience, not proof.

Command used: `python3 -m scripts.historical_sim.advanced --follow` (default out dir). Process: PID 200542 at launch. Read-only for everyone else.

### 5.4 The host-lived pass (`advanced_lived/`)
**Why it exists.** The baseline's roles are fixed formulas; they cannot reason about regimes or explain a failure. The owner asked that the team actually "live" the days. With no in-process model provider on the box, the project reused the existing **HostSessionProvider file-queue protocol**: the runner writes a request per day, a Grok Bot host session answers it, and the runner applies the answer. The rule draft is always computed first, so the host can attack or overrule it, and a missing answer falls back to it.

**Launch** (27 Oct ~21:35 Lisbon, PID 206503):
```bash
python3 -m scripts.historical_sim.advanced \
  --out-dir studies/historical_sim/advanced_lived \
  --host-queue studies/historical_sim/advanced_lived/host_queue \
  --host-wait 300 --target 2026-10-27
```
`--out-dir` (commit `1accedb`) is what keeps this pass physically separate from the baseline; the same code with the default directory would write into `advanced/`.

**Queue protocol** (`host_queue/requests/<id>.json` → `host_queue/responses/<id>.json`):
- Request: `role: hist_sim_adv_dac`, `prompt_version: dac-m0-daily-1`, a slim `packet` (day, CPI yoy and 3-month delta, 10y 63-day delta, drawdown, per-series `tail` of the last 30 prints, `last`, `last_obs`, `predict`, `scoreable`, `mom12`), and the `rule_draft` (all roles' numbers). The prompt says: use only the packet, no knowledge after as-of; QNT/MAC propose, ADV attacks, RSK sizes, JUI judges scorability, M0 gives p before/after.
- Response contract: `{targets: {S: {m0_after, weight, roles: {ROLE: {p, why}}, adv_attack}}, lesson}`. The runner clamps `weight` to ±3%, rejects p outside (0,1), stores host roles under `host_<ROLE>`, appends the host's ADV attack to the rule attack, sets `brain: host` and `parametric_leakage_risk: true`, and appends the host lesson to the day lesson (`|| host: …`).
- No response within 300 s, or an unparsable one → the rule draft is used for that day (`brain: rule_dac_v1`). The day is final; this runner has **no** retry mechanism.

**Answering (the host drain):**
```bash
python3 scripts/historical_sim/host_peek.py          # oldest unanswered request, compact; NONE if empty
python3 scripts/historical_sim/host_answer.py < answer.json
#   answer.json = {"id": "<request_id>", "targets": {...}, "lesson": "..."}
#   validates: same target set as the rule draft, 0 < m0_after < 1, |weight| <= 0.03; writes atomically
```
`host_peek` also prints state from `state.json`: NAV, scored counts with Brier pre/post, helped/hurt, and `HIT` per role. Note that the `HIT` counters in `state.json` track the **rule role functions** (`BASE`, `QNT`, `MAC` after ADV shrinkage); host-in-role hit rates are re-derived from `lessons.jsonl` by `export_role_expertise`.

Host drains run in batches (an executor session answering ~100–200 days at a time) and log milestones to `host_responder_status.jsonl` (`days_answered`, `session`, `last_day`, `nav`, Brier post vs base). Throughput with a host answering: ~6–7 s/day of runner time, ~30–40 s/day including the host's reasoning; without a host, each day waits the full 300 s and then falls back to rule (≈ 24 days of wall clock for the whole grid — the reason the pass is paused rather than left to time out when the quota is gone, §7).

**Recorded progress:** 37 host days by ~21:36 Lisbon; 237 by ~22:01; 438 at inject #1; 690 (through 2002-08-23) at inject #2 (~22:42); ~700 (2002-09-06) at 22:43. `brain_days`: host 696, rule 4 at that point. Brier post vs pre at 700 days: eurusd 0.2507 vs 0.2512, ust10y 0.2496 vs 0.2497, us_mkt 0.2534 vs 0.2973 (n = 32 months only). NAV 0.9994.

Early lesson recorded by the host (n still small): on the 10y, QNT momentum ran at ~0.40 hit over the first 30 calls (anti-skill in a choppy regime) while MAC was ~0.60 — a candidate pattern that needs n ≥ 100 before it means anything.

### 5.5 Reading lessons from the routines
```bash
python3 -m scripts.historical_sim.read_lessons --n 5                              # last 5 monthly consolidated (rule file)
python3 -m scripts.historical_sim.read_lessons --n 10 --kind day                  # last 10 daily, lived wins per day
python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced_lived --kind all   # lived tree only
python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced              # rule tree only
```
Since the PR #3 integration (D-134, 2 Nov 2026) the reader is the PR #3 per-day merge: `--root auto` (default) calls
`agent.learning.hist_sim_lessons.lessons_for_paper(root="auto")`, which returns for every simulated day the latest lived
row from `advanced_lived/` and otherwise the `rule_dac_v1` row from `advanced/`; monthly consolidated rows come from the
rule file. Each printed row shows `root=<source_root>`, and the header prints one `# progress <tree>: …` line per tree read.
The pre-merge names `--root lived` and `--root rule` remain accepted aliases of `advanced_lived` and `advanced`, so routine
prompts written before 2 Nov keep working. Quoted lines go into the report's metacognition section, at most three, labelled
"hist-sim experience (… not evidence of live edge)", with leakage flags shown (`DAILY_ROUTINE_RUNBOOK.md` §2b).

---

## 6. Two lived runners in one tree: the PR #3 integration (D-134)

While the host-queue pass was being built on the box, a cloud agent (branch `cursor/advanced-historical-sim-81a2`) shipped
a different lived design, merged on GitHub as **PR #3, `9657de1`** (27 Oct 2026 21:40 Lisbon). It was authored directly
against GitHub `main`, not exported from the private tree. Until 2 Nov 2026 the private `main` lacked its code, so the 21:00
GitHub sync was held: a normal export would have deleted PR #3's files from GitHub.

**Integration (2 Nov 2026, D-134).** The PR #3 diff (`b79705f..9657de1`) was applied to private `main` with a three-way
merge. Resolution, file by file:

| File | Resolution | Why |
|---|---|---|
| `scripts/historical_sim/advanced_batch.py`, `sessions.py`, `lessons.py`, `run_advanced.sh`, `cli.py --mode advanced`, `clock.py`, `cycle.py`, `ledger.py`, `__init__.py` | PR #3 version; `run_advanced` keeps the D-129 `paused_quota` guard that PR #6 added on GitHub and gains the single-writer guard | PR #3 code had no private counterpart; the guard was lost in the local PR #6 merge because `advanced_batch.py` did not exist locally |
| `scripts/historical_sim/debate_file.py`, `agent/learning/hist_sim_lessons.py` | private version (already a superset: PR #6 `roles` schema, `HOST_PROMPT_LINE`, `role_intelligence`) | the only PR #3-only line was the prompt sentence that PR #6 extended |
| `scripts/historical_sim/read_lessons.py` | PR #3 per-day merge reader + legacy `lived`/`rule` aliases + `paused=` tag in the progress header | one reader for both trees; routine prompts unchanged |
| `scripts/historical_sim/advanced.py` | private host-queue runner with `--out-dir` and the raw-hit scoring; gains the `paused_quota` guard and the single-writer guard | the running pass (1,478/6,997 days) is this runner |
| `DECISION_LOG.md` | private D-116 (EXE standing submit) and D-117 (USD-side fees) keep their numbers; PR #3's D-116/D-117 become **D-116H** and **D-117H** | private numbers are cited in code (`agent/broker/*`, tests); the hist-sim rows are kept verbatim with a provenance note |
| `CHANGELOG.md`, `DAILY_ROUTINE_RUNBOOK.md` §2b, `HIST_SIM_ADVANCED_DAC_M0_2026-10-27.md` | both sides kept; PR #3 text translated to English where it was Portuguese | no information dropped |

| | Host-queue runner (private, the active lived pass) | File-queue runner (PR #3) |
|---|---|---|
| Entry point | `python3 -m scripts.historical_sim.advanced --out-dir … --host-queue …` | `HIST_SIM_DEBATE_WAIT=180 bash scripts/historical_sim/run_advanced.sh` (`advanced_batch.py`, `cli.py --mode advanced`) |
| Grid | US weekdays, 6,997 | NYSE sessions (`sessions.py`: holidays + extraordinary closures), 6,742 |
| Queue | `host_queue/requests|responses/<id>.json` (HostSessionProvider) | `debate_queue/<YYYY-MM-DD>/packet.json` → `response.json` (FileDebateProvider) |
| Response fields | `m0_after, weight, roles, adv_attack, lesson` per target | `blind_p, challenger, judge_p, m0_pre, m0_post, change_reason, new_evidence, lesson` (+ optional `roles`, PR #6) |
| M0 | host probability replaces the rule verdict | `agent/debate/m0.py` applied deterministically |
| Ledger | `decisions.jsonl` + `lessons.jsonl` (`record_type` day/consolidated) | `ledger_advanced.jsonl` (hash chain) + `lessons.jsonl` (hash chain, `record_type: lesson`) |
| Timeout | rule fallback, final | `debate_timeout`/`debate_malformed`; `--retry-timeouts` appends a superseding row |
| Pause gate | `control/status.json` `paused_quota` → refuses (D-134) | same file → refuses (D-129) |
| Reader | `read_lessons.py` / `lessons_for_paper(root="auto")` — one reader for both since D-134 | same |

**One directory, one writer.** `scripts/historical_sim/control.py` decides who owns a lived directory from its files:
`state.json` or `decisions.jsonl` → host-queue; `ledger_advanced.jsonl` → file-queue. `assert_single_writer` makes the
other runner raise before writing anything. `studies/historical_sim/advanced_lived/` is owned by the host-queue runner, so
the file-queue runner must be pointed elsewhere, for example
`bash scripts/historical_sim/run_advanced.sh --studies-dir studies/historical_sim/advanced_lived_fq`. The reader merges by
day across `advanced/` and `advanced_lived/`; a separate file-queue directory is not read by `--root auto` until a
decision adds it. `--retry-timeouts` applies to the file-queue runner only; the host-queue runner keeps rule-fallback days
as they are.

**Which runner continues the pass.** The host-queue runner, when a person lifts `paused_quota` (§7). The file-queue runner
stays available for a separate NYSE-calendar pass with the M0 deterministic gate; starting it is a separate decision.

---

## 7. Continuity: pause and resume across quota resets

The authoritative operational file is `studies/historical_sim/advanced_lived/control/PAUSE_RESUME.md`; it is reproduced here because `studies/` is excluded from the GitHub export.

**Goal.** If the Grok Bot weekly quota is exhausted mid-pass, the work looks continuous after renewal: same clock, no invented days, resume from `state.json`.

**Durable state (never delete):** `state.json`, `decisions.jsonl`, `lessons.jsonl`, `progress_advanced.json`, `host_queue/requests|responses`, `control/status.json` (`running` | `paused_quota` | `done`).

**On exhaustion:**
1. Write `control/status.json` with `phase: paused_quota`, `paused_at_lisbon`, `last_day`, `days_done`, `reason: grok_bot_weekly_limit`.
2. Leave the Python runner as is if still alive, or stop it cleanly. Do **not** answer with `rule_dac_v1` just to keep moving during a known quota pause: waiting is better than poisoning host coverage.
3. Disk state is the source of truth; nothing is lost.

**While `phase` is `paused_quota` (hold, including 1 Nov 2026):** do not start the runner and do not drain the host queue. Both runners raise and leave `control/status.json` unchanged: `run_advanced` (file-queue, D-129) and `advanced.run` (host-queue, D-134). Expertise injects can still be regenerated from disk; they do not resume the clock.

**On renewal, only after a person has set `phase` to `running`:**
1. Read `control/status.json` and `state.json`.
2. Start the runner with the same command as §5.4 so it resumes from disk, then drain the host queue.
3. Append a line to `control/resume_log.jsonl`.
4. Send one message to the owner with `days_done`, `last_day` and the fact of the resume.

**Continuity semantics.** The as-of clock is historical and force-advanced, so wall-clock gaps never create holes in the simulated timeline. Answered days stay answered; resume never rewrites them. The only residual gap risk is days that fell to the rule brain during 300 s timeouts while no host was answering (4 so far).

`control/status.json` at 22:42 Lisbon: `phase: running`, `days_done: 690`, `last_day: 2002-08-23`, `brain: {host: 686, rule_dac_v1: 4}`.

### 7.1 Pre-resume enrichment (D-141, 2 Nov 2026)

The resume runs the current code on new days only, so the packet, prompt and fan-in were upgraded while the pass stayed `paused_quota` (1478 days, last day 2005-08-31). Full gap matrix and rationale: [`proposals/HIST_SIM_PRE_RESUME_ENRICHMENT_2026-11-02.md`](proposals/HIST_SIM_PRE_RESUME_ENRICHMENT_2026-11-02.md).

- **Packet v2** (`packet_version: 2`, from the first day after 2005-08-31): `context` blocks for the Treasury curve (3m, 2y, 10y, 30y, slopes), ECB FX crosses (USDJPY, GBPUSD, USDCHF), NY Fed EFFR and the FOMC target, CFTC TFF positioning (from 2006-06, descriptive only), and GDELT when a corpus is loaded; `events_today` (CPI print, JKP month, FOMC target change, COT release, each visible only from its publication time); `coverage` per channel (IN / PARTIAL / STALE / ABSENT / OUT); `gaps` computed, not hardcoded; `evidence_ids`.
- **Corpus:** `python3 -m scripts.historical_sim.prepare_pit` writes `data-cache/historical_sim/agg/pit_ext.json`. Publication times are conservative: next federal business day for NY Fed rates, holiday and shutdown release dates for COT (`us_calendar.py`).
- **Prompt v2** (`dac-m0-daily-2`): asks for the D-126 roles block (QNT, MAC, ADV with three lenses and fresh context, JUI, RSK, EXE) and evidence ids; `host_queue/STANDING_RULES.md` holds the standing rules for every role.
- **Lived fan-in:** every new day records `fan_in` COMPLETE (host answer, valid roles block, packet-only evidence ids), DEGRADED (with the reason), NO_TARGETS (nothing due) or RULE_ONLY (rule tree). A schema-failing roles block no longer throws away the host's targets; the day is DEGRADED instead.
- **Host tools:** `host_peek.py --rules` once per session; `host_peek.py` skips stale requests (the unanswered v1 request for 2005-09-01 written before the pause is one) and prints context, events and gaps; `host_answer.py --require-roles` checks roles and evidence before writing.
- **Unchanged:** the 1478 finished days, `state.json` semantics (new counters are added with defaults), the rule brain, and the PR #3 file-queue runner.

### 7.2 Counterfactual backtest inside the daily passes (D-143)

Backtesting runs inside the simulation, not beside it. When a bet settles, `scripts/historical_sim/backtest.py` scores a fixed menu on the same made-day fields and the same revealed outcome:

| strategy | p | weight |
|---|---|---|
| ACTUAL | the day's M0_after | the day's weight |
| FLAT | 0.5 | 0 |
| BASE_M0 | M0_before | rule RSK (`edge * 0.5`, cap 3%) |
| RULE_INRUN | rule_dac_v1 draft, same day and state | rule weight |
| RULE_CONTROL (offline) | rule tree `advanced/`, same made-day | its weight |
| BLEND_50 | midpoint of M0_before and M0_after | rule RSK |
| ACTUAL_HALF / ACTUAL_RSK / ACTUAL_CAP | M0_after | half / rule RSK / ±3% |
| ROLE_QNT, ROLE_MAC, ROLE_host_QNT, ROLE_host_MAC | one role alone | rule RSK |

- Metrics: Brier, the P&L proxy (`weight * ret`, the settlement `ret`), hit, best strategy by Brier and by P&L. Cumulative paired differences vs ACTUAL with a t statistic; `better` / `worse` need |t| >= 2 and n >= 30, otherwise `not_demonstrated`.
- Where it lands: `settled[].backtest` in each day lesson, a `backtest <series>:` lesson line, `state.agg.backtest`, the monthly consolidated record, `progress_advanced.json` (`backtest`), the host packet (`backtest_so_far`, evidence id `bt:cumulative`, outcomes revealed by the as-of only), `host_peek` (BT and BT-HIST lines), and a per-role section in `INJECT_<ROLE>.md`.
- Offline: `python3 -m scripts.historical_sim.backtest --root lived --control rule` recomputes every scored lived outcome into `advanced_lived/backtest/` (`counterfactual.jsonl`, `summary.json`, `BACKTEST.md`). It reads lessons and decisions and never writes them; run it before `inject_role_expertise`.
- Not a strategy search: the menu is fixed before any outcome, nothing is fitted, and host-derived rows keep the parametric leakage flag. Finished days are not re-run.

### 7.3 Brier minimization tools (D-144, D-145)

- **Recalibration rows.** `ACTUAL_RECAL` and `BASE_M0_RECAL` are D-143 menu rows: a per-series shrunk histogram map fitted only on outcomes settled on or before the made-day, identity below 30 known outcomes, updated after the bet is scored. Maps are in `state.agg.recal`; a tree checkpointed before D-145 re-seeds them from its own lessons at runner start. `promotion_gate` in `backtest.py` (also printed by the CLI and stored in `summary.json`) says whether a row is `better`; promotion to the actual probability needs that verdict and a decision-log entry.
- **Base-rate rule.** The host packet carries `climatology` (`bt:climatology`): PIT share of up outcomes per series plus a running check of base rate vs 0.5. Standing rule `Base rate (D-144)` in `role_rules.py`: without a second channel or a demonstrated edge, p(up) is that base rate, not 0.5.
- **Model-only volatility questions.** `python3 -m scripts.historical_sim.vol_questions --root lived --write` scores `ust10y_vol` and `eurusd_vol` (next |change| above the trailing-250 median) with a fixed online logistic, BSS vs PIT climatology, labels revealed by the tree's clock only; no host tokens. Output `backtest/VOL_QUESTIONS.md`.
- **Decomposition.** `python3 -m scripts.historical_sim.brier_decompose --write` (REL / RES / UNC, BSS per strategy).
- Brier 0.00 on market direction is perfect foresight, not a target; the headline is BSS per question.

### 7.4 Brier levers (D-146)

- `python3 -m scripts.historical_sim.brier_levers --root lived --write` → `backtest/BRIER_LEVERS.md`, `brier_levers.json`. Read-only on lessons, decisions and state.
- **Questions (model-only, no host tokens):** direction 5d/20d, 5-day realized-variance regime, 80% band, FOMC hike / cut within 20 observations (3m bill and 2y vs target), CPI YoY up (base effect). Online logistic with offset logit(PIT climatology), L2 toward it; delayed-label queue (a label enters only once settled on or before the made-day). One BSS per question with HAC t, Holm adjustment, a naive persistence reference and BSS vs 0.5.
- **Combiners over lived rows:** TEMP_BASE_M0 / TEMP_ACTUAL (Platt around climatology), EQ_POOL_LF, BW_POOL_LF / _ALL (Brier-weighted linear pool), STACK_LF / _ALL, GATE_SMS (trailing superior-set gate). `promotable` needs `better` vs climatology and vs ACTUAL (HAC |t| >= 2, n >= 30) and Romano-Wolf p_adj < 0.05, plus a decision-log entry.
- **Conformal:** adaptive conformal inference on the EWMA-scaled change, nominal 80%, coverage reported.
- **Runner (next restart):** host packet `model_questions` (`bt:levers`) with p_model, PIT climatology, p_use and BSS so far; forecasts made strictly before the as-of day. `progress_advanced.json` carries `brier_levers`.

### 7.5 FOMC schedule, GDELT archive and portfolio BSS (D-148)

- `python3 -m scripts.historical_sim.prepare_events --fetch` → `agg/fomc_calendar.json` (scheduled decision days only are features). `--gdelt-zip <GDELT.MASTERREDUCEDV2.1979-2013.zip>` (HTTPS download from data.gdeltproject.org; the plain-HTTP endpoint returns 500) → `agg/gdelt_daily.json` (event date + 1 day publication; research PIT status).
- New questions in `brier_levers.py`: `fed_*_20d_cal`, `fed_*_20d_pool`, `*_vol_5d_cal`, `*_dir_5d_g`, `*_vol_5d_g`. Only the Fed pool is used live; the others are reported.
- `--full` adds `questions_full_corpus` (2000 to the newest label); `portfolio` gives BSS with each question weighted once. The packet block `bt:levers` is unchanged in shape.

---

## 8. From simulation to the live team: expertise distillation and injection

Covered in depth in [`DAC_OPERATIONS.md`](DAC_OPERATIONS.md) §6. In short: `export_role_expertise` and `inject_role_expertise` write `expertise/<ROLE>.md/.json` and a ≤ 800-word `INJECT_<ROLE>.md` for QNT, MAC, ADV, JUI, RSK and EXE, plus `EXPERTISE_INDEX.md`. From D-132 each brief carries the same standing rules (schemas, tool-printed numbers, fresh-context ADV, DEGRADED fan-in, Time Machine seed 19). Lesson lines are quoted from disk. A hit rate is not invented when the file has none. ORQ delivers the briefs; the scripts do not send them and do not start the runner.

---

## 9. Honest limits (what the simulation does not show)

- **Near coin flip.** Daily sign Brier ≈ 0.25 everywhere; small improvements over base on the 10y and EURUSD. The monthly equity series has n ≈ 1 per month; no conclusions before n ≥ 50.
- **Parametric leakage** on every host day. The baseline is the leakage-free control.
- **No news, no single names.** GDELT effectively absent; IEX bars not built. News, technical and portfolio roles get no experience from this pass.
- **Sparse overrides.** Host ADV and RSK overrides are thin (ADV ~20% of days, RSK a handful); their stats are weak.
- **No costs.** The simulation charges no fees or slippage.
- **Host ≠ bots.** Role stats are one host mind playing every role, not each bot's independent record (trade-off in `DAC_OPERATIONS.md` §6.1).

---

## 10. Quick command reference
```bash
cd /workspace/invest-agent
cat studies/historical_sim/advanced_lived/progress_advanced.json
cat studies/historical_sim/advanced_lived/control/status.json
tail -5 studies/historical_sim/advanced_lived/host_responder_status.jsonl
python3 scripts/historical_sim/host_peek.py
python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced_lived --kind all
python3 -m scripts.historical_sim.backtest --root lived          # counterfactual table -> advanced_lived/backtest/ (D-143)
python3 -m scripts.historical_sim.vol_questions --root lived --write   # model-only vol questions, BSS (D-145)
python3 -m scripts.historical_sim.brier_decompose --write        # REL/RES/UNC per strategy (D-144)
python3 -m scripts.historical_sim.inject_role_expertise          # refresh dossiers + briefs (read-only on the run)
cat studies/historical_sim/advanced/progress_advanced.json       # baseline, read only
python3 -m unittest tests.test_historical_sim
```
