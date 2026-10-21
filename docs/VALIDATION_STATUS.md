# Validation status (updated 2026-10-20 ~16:00 Lisbon, methodology m0.2.0)

Command: `.venv/bin/python -m unittest discover -s tests -t . -v`. Latest result: **113 tests, 0 failures, 0 errors, 0 skipped** (log: `reports/test_run_20261019T233248+0100.txt`, local only). Earlier: 88 tests (`reports/test_run_20261019T164533+0100.txt`).

Inside the sanitised export the result is 84 pass + 4 skipped, because the real-snapshot tests need the excluded `data/` and `registry/`.

## Validated by automated tests
| Area | Module (count) | What is checked |
|---|---|---|
| Licence controls | test_core.Licence (3) | Permission matrix. A forbidden permission cannot be overridden. An unknown source is refused. FRED/Yahoo storage is refused **before any network call**. Contracts are complete |
| Instruments | test_core (1) | Class-specific required fields (bond maturity, corporate coupon, commodity unit, FX/crypto pair) |
| Observations & validation | test_core (2) | Missing value needs a reason. NaN rejected. Naive timestamps rejected. Publication before observation rejected. Observed vs estimate separation. Duplicates, conflicts, unit mixes, gaps |
| Point in time | test_core.PointInTime (2) | Future data raises LeakageError. Revisions are only visible after their publication time |
| Adapters | test_adapters (7) | Treasury and ECB parsers on real excerpts. Blanks → missing. Malformed input raises. Pipeline uses the Treasury 10y point-in-time. FRED is never requested |
| SEC facts / quality / metrics / valuation | test_facts 9, test_quality 6, test_metrics 9, test_valuation 8 | As before (m0.1): point-in-time annual facts, splits, quality checks, hand-checked metrics, DCF and reverse DCF |
| Sources / failures | test_sources 5, test_pipeline_failures 3 | Parsers; nulls with reasons when price or rates are missing; snapshot tamper detection |
| Registry | test_registry 3, test_registry_v2 1 | Tamper detection. Versioning. forecast/1 null reasons. forecast/2 cutoff, leakage, scoring-method, baseline and version rules. Append-only evaluations |
| Reports | test_report_citations 6, test_real_snapshot 4 | Citations. Reproducible core hash, incl. the real AAPL v1 with its legacy FRED snapshot |
| Evaluation metrics | test_eval_metrics 4, test_evaluation 4 | Brier, log loss, ECE, Wilson CI (known values), directional accuracy, coverage |
| Backtesting | test_backtest 11 | Known-answer buy-and-hold with costs. Next-bar fills. Look-ahead refused. Rebalance turnover. Gross limit. Drawdown, Sharpe, Sortino. Expected max Sharpe (known value), PSR/DSR. Multiple testing on noise. Benchmark/CI. Experiment registry rules |

| Agent layer | test_agents (18) | Specs/schema; licence gate in packets (Yahoo excluded by default, override recorded, FRED never even with override); PIT filter + leakage guard; malformed output and prohibited language rejected; excluded items uncitable; conflicts must be surfaced; auditor cannot override the gate; NullProvider/timeout → abstention; missing required evidence → no LLM call; abstention vs invention; host-session queue → replay identical; OpenAI-compatible disabled |
| Real agent run | test_research_replay (1; skips without local artifacts) | Offline replay of `RUN-20261019-host` reproduces the core exactly; gate abstains; one conflict |
| M2 lifecycle | test_lifecycle (6) | States, Brier skill and directional accuracy vs baseline (hand-checked), n < 30 inconclusive, diagnosis categories and bias, PIT memory |

Added 20 Oct (tests pass; see `docs/CAPABILITY_MATRIX.md` for real-data evidence per item):
- Daily pipeline on fixtures: full run, idempotent re-run, host-queue resume, licence gate on proposals, outcome resolver, hand-checked spreads/changes and rank percentiles (`tests/test_daily.py`); offline replay of the real 20 Oct run (`tests/test_daily_replay.py`).
- Learning loop, DAG orchestration, backtest invariants/bootstrap/benchmarks, portfolio tools: synthetic tests only.

## NOT validated (do not rely on)
- Quality of agent claims (host-session answers are not evaluated against outcomes).
- Screening/ranking as anything beyond a description of reported fundamentals; DF-RATES/1 and DF-FX/1 skill (none claimed).
- **Agent reasoning quality.** The validator checks structure, citations and rules, not whether an interpretation is right. One real run only; answered by the Grok Bot session by hand.
- **Unattended host-session mode** (no automation has answered a queue).
- **M2 functions on real forecasts** (none exist); memory is not fed into packets.
- **Any real-market result.** The backtest has run on synthetic data only. EXP-0001 says nothing about markets.
- **Prices:** Yahoo is unvalidated and no independent cross-check exists.
- **Non-US equities, ETFs, indices, bonds (prices), commodities, crypto:** there are no adapters or no licence-cleared data.
- **SEC facts through the PIT store:** not migrated yet. Facts use their own `filed ≤ as_of` rule, tested separately.
- **Publication-time conventions** for Treasury and ECB are documented assumptions, not observed timestamps.
- **Bootstrap CI** is iid and ignores autocorrelation. Deflated Sharpe assumes independent trials.
- **Cost model** values are not calibrated to any broker.
- **Assumptions `A:AAPL:v1`** have not been reviewed by Tiago.
- **Legal reading of terms** is informal, not legal advice.

## Daily routine rehearsal (20 Oct 2026, ~20:29–20:34 Lisbon)

Mechanics only. Answers were written by the interactive executor session (validated answers re-used from the
20 Oct real run, provenance `rehearsal: executor simulating unattended routine turn`). **Unattended completion by a
routine turn is UNVERIFIED until the first scheduled run (21 Oct ≈08:30 Lisbon).**

| Check | Result | Evidence |
|---|---|---|
| r1 (`scratch/rehearsal/r1`, as_of 2026-10-20, copy of real registry): start → 4 resumes → complete | exit 10,10,10,10,0 | `scratch/rehearsal/r1/daily/2026-10-20/manifest.json` (invocations) |
| re-run after completion | exit 0, registry unchanged (8 → 8 entries) | same manifest, invocation 6 |
| exception path (report renderer bug introduced while editing) | exit 2, error recorded in manifest, fixed in code by the maintainer session | invocation 7 |
| r2 (`scratch/rehearsal/r2`, as_of 2026-10-21) following the runbook commands verbatim | exit 10×4 then 0; forecasts `FC:UST10Y:above_latest:2026-10-21:v1`, `FC:EURUSD:interval80:2026-10-21:v1`, `DAILY:2026-10-21:v1` registered in the scratch registry; all four chains verify | `scripts/daily_summary.py --base-dir scratch/rehearsal/r2 --as-of 2026-10-21` |
| r3 (`scratch/rehearsal/r3`, as_of 2026-10-22, cutoff 20:45 after the ECB AI-use change): a FRESH macro answer using ECB values (claims `MAC-8`..`MAC-10`) validated; auditor proposal unredacted; complete with 2 forecasts registered in the scratch registry | exit 10×4 then 0 | `scripts/daily_summary.py --base-dir scratch/rehearsal/r3 --as-of 2026-10-22` |
| concurrent second run | exit 11, nothing done | `/tmp/a.log` (transient) |
| SEC fail-closed with env unset | 0 SEC requests, 27 pinned fallbacks labelled in report and manifest | r1/r2 manifests `sources`, `sec_status` |
| real registry untouched | `git status` clean for registry/, learning/, data/ | — |
| tests | `tests/test_daily.py` (SEC fallback, manifest v2/lock, host_answer refuse/abstain, failure recorded) | full suite OK |

## Standalone studies (20 Oct 2026, ~21:00–21:15 Lisbon; not part of the daily routine)

Real data, pinned in `studies/data/snapshots` (chains: `scripts/studies_verify.py`):
- Eurostat HICP EA (`prc_hicp_minr`) and unemployment EA21/EU27 (`une_rt_m`); BIS WS_CBPOL daily (US, XM, GB, JP, CH): fetched, parsed, loaded into the PIT store. Values NOT cross-checked against a second source.
- US Treasury par yields 2016–2026; ECB 90-day reference rates.
- GDELT ArtList metadata, 3 queries (two needed one 429 back-off).

What these runs show (technical): adapters parse real responses; the multi-currency wrapper runs on real Treasury + ECB vintages (and its PIT guard caught a construction leak during development); the news roles produce packet-valid outputs on real metadata; the purged-CV harness runs end to end.
What they do NOT show: any predictive value. The retrospective Treasury-direction study (purged 5-fold + forward hold-out, 4 trials) accepted no model. Notes are descriptive; no prices, valuations or recommendations.

## Credentials, hypothesis factory, BLS (20 Oct 2026, ~21:35–22:05 Lisbon; standalone, not the daily routine)
- SEC live (studies only): 2 real requests HTTP 200 with the real contact User-Agent (`reports/sec_check_20261020T203525Z.json`). The daily run still uses pinned SEC snapshots (D-037).
- Alpha Vantage: 1 real request HTTP 200, schema ok, key redacted, body not stored (`reports/av_check_20261020T203835Z.json`); leak check 0 unexpected hits (`reports/key_leak_check_20261020T2140.txt`).
- BLS v1: 4 real POST requests HTTP 200, 5 series × 477 months 1987-01..2026-09; 2025-10 missing in 4 series (not published). Not cross-checked against a second source.
- Hypothesis batch 1 (`reports/hypothesis_batch1_2026-10-20.md`): 25 trials, all recorded; 0 survivors; 0 holdout touches; WAIT. Demonstrates the harness runs end-to-end on real data and rejects; it does NOT show predictive value of anything, and bond returns are approximations.
