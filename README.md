# invest-agent: personal multi-asset investment research platform (development repo)

**New agents: start at `docs/PROJECT_CONTEXT.md`** (single entry point: purpose, DAC team, historical simulation, routines, runtime state, risks), then `docs/NEXT_AGENT_HANDOFF.md` for the verbatim rules. Docs index and reading order: `docs/README.md`.

Research and decision-support tooling for Tiago. **No trading, no broker connections, no paid data, no API keys.** The output is research. Tiago makes every investment decision.

## Why this is a separate repository
The 7-day scheduler pilot (`/workspace/invest-research`) runs unattended every day at 07:30 Lisbon, 20–26 Oct 2026. Its routine executes `./scripts/routine_run.sh` with `--git-commit`, so any edit, new file or branch change in that repo could be swept into its commits or break it. To **protect the pilot's integrity**, product development happens here, in a separate local git repo with its own venv and no remote. The pilot repo is only read. Merging the two (or making this repo consume the pilot's ledger) is deferred until Tiago approves it after the pilot.

Code copied from the pilot (pilot commit `4223a50e7c0a101d528f7adb48a66cbc9fdc38a6`), with provenance noted in each file header:
- `agent/common/fetch.py` ← `collector/fetch.py` (timeouts, limited retries, explicit statuses)
- `agent/common/hashchain.py` ← `collector/ledger.py` (append-only SHA-256 hash chain; generalised, with a file lock)
- `agent/common/timeutil.py` ← `collector/timeutil.py`

## Multi-asset core and evaluation (m0.2.0, 2026-10-19)
- `agent/core/`:
  - instrument model for 9 asset classes, with class-specific required fields;
  - **source contracts with licence controls enforced in code** (storage, redistribution, AI use);
  - observations with observation, publication, effective and retrieval times, and observed vs model-estimate separation;
  - series validation;
  - a point-in-time store whose views refuse future data (`LeakageError`).
- `agent/adapters/`: US Treasury par yield curve (risk-free; replaced FRED, see `docs/adr/ADR-0001-fred-remediation.md`) and ECB euro reference rates.
- `agent/evaluation/metrics.py`: Brier, log loss, calibration bins/ECE, directional accuracy with Wilson CI, interval coverage.
- `agent/agents/`: research agents (Fundamental Analyst, Red Team, Risk Manager, Forecast Auditor, Coordinator) with versioned specs, claim types, deterministic tools, licence + point-in-time packets, output validation, abstention, and providers (null, replay, Grok Bot host-session queue; OpenAI-compatible disabled). CLI: `python -m agent research …`.
- `agent/evaluation/lifecycle.py`: forecast states, scoring vs baseline, error diagnosis, point-in-time memory (synthetic tests only).
- `agent/backtest/`: daily event-driven simulator with next-bar fills, bps cost model, stats (Sharpe/Sortino/drawdown/turnover, bootstrap CI, deflated Sharpe), and an experiment registry that counts every configuration tried. **Validated on synthetic data only.**
- `agent/registry.py`: forecast schema `forecast/2` (information cutoff, baseline, benchmark, outcome definition, scoring method, model/prompt/strategy/code versions) and append-only evaluation records.
- Status: `PROJECT_STATUS.md`. Roadmap: `docs/IMPLEMENTATION_ROADMAP.md`. Evaluation design: `docs/FORECAST_EVALUATION.md`. Agent layer: `docs/AGENT_ARCHITECTURE.md`, `docs/AGENT_ROLES.md`. Learning (exists vs designed): `docs/CONTINUOUS_LEARNING.md`. Decisions: `docs/DECISION_LOG.md`. Risks: `docs/RISK_REGISTER.md`. Experiments: `experiments/EXPERIMENTS.md`. Publication: `PUBLISH_PLAN.md`, `SECURITY.md`.

## Company pipeline (deliverable 1, AAPL is a fixture/example only)
`python -m agent analyze --ticker AAPL --cik 320193 --assumptions config/assumptions_AAPL_v1.json [--register] [--forecast-placeholder]`

1. **Fetch and snapshot** (`agent/snapshots.py`, `agent/sources.py`): SEC companyfacts + submissions, US Treasury 10y par yield (FRED DGS10 until m0.1.0; no longer fetched), Yahoo chart (flagged *unvalidated*), plus price cross-check attempts (Stooq, Nasdaq). Every response is stored gzip-compressed with its sha256, URL, retrieval time (UTC + Lisbon), HTTP status and explicit status, in a hash-chained manifest `data/snapshots/manifest.jsonl`.
2. **Point-in-time facts** (`agent/facts.py`): annual 10-K facts with tag fallbacks, units, period, accession, filed date, the original and latest value (restatements), and split adjustment. Missing data stays missing.
3. **Data quality** (`agent/quality.py`): schema, units, point-in-time filter, fiscal-year continuity, duplicates, signs, accounting identities, split table vs SEC restatements, freshness.
4. **Metrics** (`agent/metrics.py`): deterministic, with formulas documented in the module docstring.
5. **Valuation** (`agent/valuation.py`, `config/assumptions_*.json`): two-stage fade FCF DCF (bear/base/bull), reverse DCF, and multiples against the company's own history. All assumptions are labelled.
6. **Report** (`agent/report.py`, `agent/citations.py`): Markdown. Every number carries a reference that resolves to a fact, metric or other object and its snapshot. A lint step blocks registration if any number is uncited or any URL lacks provenance.
7. **Registry** (`agent/registry.py`): append-only, hash-chained `registry/registry.jsonl` for analyses and forecasts. Revisions are new versions that supersede the old ones, never edits. Null probabilities and intervals require a reason.

Outputs: `analyses/<TICKER>/<record>/{report.md,bundle.json,refs.json}`.

## Daily intelligence report (20 Oct)
`python -m agent daily [--as-of YYYY-MM-DD] [--provider host_session|null|replay]`: pins inputs (SEC frames + companyfacts
for a 25-issuer universe, Treasury, ECB), builds a precomputed research context, runs the ten-role DAG, registers the
deterministic forecasts that pass the gate, evaluates matured forecasts, writes `daily/<as_of>/{report.md,manifest.json,health.json}`.
Exit 10 = waiting for host-session answers in `daily/queue/`; re-run the same command to resume.

## Alpaca paper, day 1 (28 Oct 2026) — for ORQ

Paper account only. Protocol 002 is opt-in; the default remains protocol 001. There is no live-trading host.
Run from the repo root, dry-run first (writes nothing, including no kill file). Read the printed plan. Only then submit.

```bash
.venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --dry-run
.venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --submit
```

Exit-only later in the US session (tactical sleeve flattens on `close`):

```bash
.venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --session-phase midday --dry-run
.venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --session-phase close --submit
```

Rules: `docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md` (D-113). A missing `debate/<Lisbon date>/orders_intent.json` means no tactical orders. The SEC contact for the morning routine is loaded by `scripts/daily_routine.sh` from `/home/box/.config/invest-agent/env` (D-115); the value is never printed.

## Advanced historical sim (paper experience, not orders)

Separate from the 1979 weekly ledger and from the rule_dac_v1 tree in `studies/historical_sim/advanced/`. The lived pass writes `studies/historical_sim/advanced_lived/`. NYSE sessions from 2000-01-03 through 2026-10-27, one debate per session via files (no API key). Start the runner only together with a responder writing `studies/historical_sim/advanced_lived/debate_queue/<date>/response.json`. For a max-reasoning host set `HIST_SIM_DEBATE_WAIT` to 120–300 (the shell default is 180):

```bash
HIST_SIM_DEBATE_WAIT=180 bash scripts/historical_sim/run_advanced.sh --studies-dir studies/historical_sim/advanced_lived_fq
```

On the private tree `advanced_lived/` belongs to the host-queue runner (`advanced.py --out-dir`), so the file-queue runner needs its own `--studies-dir`; both runners refuse a `paused_quota` status (D-134, `docs/HIST_SIM_GUIDE.md` §6).

About 19 hours if replies take ~10s, about 56 hours at a 30s wait, about 337 hours if every session uses the full 180s. The same command resumes and does not reopen days already debated. `--retry-timeouts` reopens timeout and malformed days by appending a row. Morning read (lived lesson for a day, else the rule lesson): `agent.learning.hist_sim_lessons.lessons_for_paper`. Write-up: `docs/proposals/HISTORICAL_SIM_ADVANCED_2026-10-27.md`.

## Tests
`.venv/bin/python -m unittest discover -s tests -t . -v`. The status of each capability is in `docs/VALIDATION_STATUS.md`.

## Docs
- `docs/PLAN_10_DAYS.md`: the plan for 19–28 Oct, with acceptance criteria.
- `docs/DATA_SOURCES.md`: free sources: what was tested, terms, gaps.
- `docs/ARCHITECTURE.md`: structure and interfaces, including those not yet implemented.
- `docs/VALIDATION_STATUS.md`: what is tested and what is not yet validated.
- `docs/adr/`: decision records. `docs/proposals/`: proposals awaiting approval (incl. pilot FRED remediation).

## Rules this code follows
- Never invent a price, value, probability or citation. If data is insufficient, the value is null and a reason is recorded.
- Methodology changes require a manual bump of `METHODOLOGY_VERSION` and a new assumptions file version. Nothing changes the methodology automatically based on results.
- Registry and manifest are **tamper-evident, not immutable** (same caveat as the pilot). Mitigations: git history, external anchoring of head hashes, off-box backup (not set up).
- Data licences: a source without a contract is refused. Raw data and real-data analyses are never published (`PUBLISH_PLAN.md`).
- The SEC User-Agent uses a placeholder contact (`pilot@example.invalid`). Set `INVEST_AGENT_USER_AGENT` in the git-ignored `config.local.env` to use a real one.

## Publication and branches
GitHub: `TiagoBem/invest-agent` (private). Local `main` holds the full private history and is **never pushed**. The sanitised line `publish/main` (built only by `scripts/build_publication.py`) is what `origin/main` contains. Raw data, real analyses, the registry and test logs are never published. See `PUBLISH_PLAN.md`.
