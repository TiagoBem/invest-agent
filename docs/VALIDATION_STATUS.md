# Validation status (2026-10-19 ~16:45 Lisbon, methodology m0.2.0)

Command: `.venv/bin/python -m unittest discover -s tests -t . -v`. Result: **88 tests, 0 failures, 0 errors** (log: `reports/test_run_20261019T164533+0100.txt`, local only).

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

## NOT validated (do not rely on)
- **Any real-market result.** The backtest has run on synthetic data only. EXP-0001 says nothing about markets.
- **Prices:** Yahoo is unvalidated and no independent cross-check exists.
- **Non-US equities, ETFs, indices, bonds (prices), commodities, crypto:** there are no adapters or no licence-cleared data.
- **SEC facts through the PIT store:** not migrated yet. Facts use their own `filed ≤ as_of` rule, tested separately.
- **Publication-time conventions** for Treasury and ECB are documented assumptions, not observed timestamps.
- **Bootstrap CI** is iid and ignores autocorrelation. Deflated Sharpe assumes independent trials.
- **Cost model** values are not calibrated to any broker.
- **Assumptions `A:AAPL:v1`** have not been reviewed by Tiago.
- **Legal reading of terms** is informal, not legal advice.
