# Project status (2026-10-20 ~16:00, Europe/Lisbon)

> Since 21 Oct 2026 the verified state summary is `docs/CURRENT_STATE.md` (status ladder) and new agents start at `docs/NEXT_AGENT_HANDOFF.md`. This file remains the dated progress log.

> **26 Oct 2026:** multi-bot team + Debate Adversarial até ao Consenso (DAC) documented in `docs/TEAM_ADVERSARIAL_DEBATE.md` (D-106..D-108); bots not yet created.

Single status page (kept at the root, see `docs/DECISION_LOG.md` D-009). Roadmap and gates: `docs/IMPLEMENTATION_ROADMAP.md`.
Capability-by-capability status: `docs/CAPABILITY_MATRIX.md` (generated; 69 entries).

## Repos
| Repo | Role | State |
|---|---|---|
| `/workspace/invest-research` (pilot) | 7-day collection pilot; routine 07:30 Lisbon, 20–26 Oct | HEAD `01aca85` ("data: run 55c8210c ok", the routine's day-1 commit). Working tree shows the routine's own log file modified (`logs/run_20261020T063856Z_55c8210c.log`), same pattern as `4223a50`. **Read-only; untouched by the agent** |
| `/workspace/invest-agent` (this) | Product | Local `main` is ahead of `publish/main` = `origin/main` = `05ebb65`. **Nothing pushed** |

## Milestones
- **M0 done**, **M1 slice done** (AAPL agent run, 19 Oct).
- **M2 learning loop implemented** (`agent/learning/`: maturity, scoring vs baselines, diagnosis, pre-registered experiments, promotion/activation/rollback, monitor, PIT memory). It is wired into `research` and `daily`. Nothing has matured yet, so there is **no evidence of learning**.
- **Backtest correctness** (invariants, block bootstrap, benchmarks, survivorship check) and **portfolio research tools** (exposure, VaR/ES, constraints, sizing; no orders): synthetic tests only.
- **Daily intelligence report** (`python -m agent daily`). First real run `daily/2026-10-20/report.md` uses SEC, Treasury and ECB data, ten roles in a DAG, and two deterministic forecasts registered. No actionable conclusion: no validated prices, news or holdings.

## Status per asset class
| Class | Data (licence-cleared) | Model | Adapter | Evaluation-ready? |
|---|---|---|---|---|
| Equity, US | Fundamentals ✅ (SEC); prices ❌ (Yahoo unvalidated; excluded from agents) | ✅ | SEC ✅, Yahoo (flagged) | No (prices) |
| Equity, EU | ESEF terms ✅, mapping untested | ✅ | — | No |
| ETF / Index | ❌ | ✅ | — | No |
| Govt bond | Rates ✅ (Treasury par curve); prices ❌ | ✅ | Treasury ✅ | Rates only |
| Corp bond / Commodity | ❌ | ✅ | — | No |
| FX | ✅ ECB reference rates (information-only) | ✅ | ECB ✅ | Partly |
| Crypto | ❓ (exchange terms not read) | ✅ | — | No |
| Cash | ✅ T-bill points as proxy | ✅ | Treasury ✅ | Not wired |

## Open decisions for Tiago
0. **Price source** (recommendation in `docs/DATA_SOURCES.md`): Alpha Vantage free key (needs your sign-up) or a paid vendor; and an **open-licence AI-use policy** (unlocks ECB/Eurostat/World Bank/BIS/OECD/IMF for agents); **GDELT** news integration go-ahead; real SEC contact User-Agent; holdings (optional, local only).
1. **FRED history** (ADR-0001 options; pilot proposal 1a/2a/3b recommended).
2. **Prices:** supply quotes manually (M3) or approve a sign-up API; and whether Yahoo prices may enter agent packets (`--allow-ai-use`).
3. **Assumptions `A:AAPL:v2`** review (draft; same numbers as v1).
4. **LLM:** confirm the Cursor on-demand limit is $0; approve the two small experiments (Usage delta for one run; one unattended automation run); any paid key stays off unless he approves a spend cap.
5. **Push** of the new sanitised commit to `origin/main` (built only on request).
6. **Crypto** terms reading; code licence (none so far).

## Next
See the next tasks with acceptance criteria in `docs/IMPLEMENTATION_ROADMAP.md` (M2 wiring, M3 prices, M4 SEC→PIT).

## Update 2026-10-20 ~20:55 Lisbon (t10u checkpoint)

- Daily routine for the unattended test (21–27 Oct ≈08:30 Lisbon): `docs/DAILY_ROUTINE_RUNBOOK.md`,
  `scripts/daily_routine.sh`, `scripts/host_answer.py`, `scripts/daily_summary.py` committed; manifest v2 (resources,
  invocations, LLM/network counts, responder provenance), per-date lock (exit 11), exceptions recorded (exit 2).
  Rehearsals r1–r3 in scratch bases passed (answers written by the interactive session). **Unattended completion is
  UNVERIFIED until the first run.**
- SEC: `SEC_CONTACT_EMAIL` unset → SEC requests fail closed; daily uses labelled pinned SEC snapshots.
- Licences: ECB reference rates cleared for AI use from 2026-10-20T20:45 (ESCB reuse policy; dated change, replays
  unchanged). Eurostat/BIS allowed (no adapters), OECD conditional, World Bank/IMF blocked, FRED excluded.
- New: GDELT metadata adapter (real snapshots; not in daily during the test), Alpha Vantage candidate adapter
  (blocked for storage/AI pending provider answer; draft query in DATA_SOURCES.md), corporate actions / PIT FX /
  walk-forward + purged k-fold (fixtures), rate scenarios + labelled model mandates (real Treasury data,
  `reports/rates_scenarios_2026-10-20.md`), pre-registered real-registry experiments (`python -m agent learning status`).
- Suite: 177 tests OK (`reports/test_run_20261020T2100.txt`); publication dry run: gitleaks clean, export tests OK.
- Capability matrix now M0–M7 with per-level columns (`docs/CAPABILITY_MATRIX.md`).

## Update 2026-10-20 ~21:20 Lisbon (t11u: test-week-safe research work)
- Daily path frozen for the 21–27 Oct unattended test: no change under `agent/daily`, `agent/agents`, `agent/cli.py`, daily scripts, runbook, config, registry; contracts changed only in two `decision` text fields (Eurostat, BIS). Proof: `tests/test_daily_replay.py`, `tests/test_daily_neutrality.py` (2026-10-20 bundle rebuilt byte-identical).
- New, standalone (base `studies/`, `scripts/studies_verify.py`): Eurostat + BIS adapters with real pinned vintages; multi-currency simulator wrapper; purged-CV experiment harness + Treasury-direction study (no skill); GDELT news-role run + note (metadata, not read content); opportunities note.
- Outputs: `reports/study_rates_direction_cv_2026-10-20.md`, `reports/news_metadata_note_2026-10-20.md`, `reports/opportunities_note_2026-10-20.md`.

## Update 2026-10-20 ~22:05 Lisbon (t11u alpha search; standalone, daily path unchanged)
- Settings: `~/.config/invest-agent/env` (SEC contact; 0600) + platform secret store (Alpha Vantage key). Live SEC in the daily run only after 27 Oct with a rehearsal (D-037).
- Hypothesis factory `agent/hypotheses/` (D-039): batch 1 on Treasury 1990–2026, ECB FX 1999–2026, BIS policy rates → 0/11 hypotheses (25 trials) pass; decision **WAIT / do not invest**.
- BLS adapter (public domain) for US CPI/labour (D-041). Source comparison in `docs/DATA_SOURCES.md`: no free, no-sign-up, cleared equity price history; Tiingo is the candidate needing an owner decision; Nasdaq Data Link excluded (cloud clause).
