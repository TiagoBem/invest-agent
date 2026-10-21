# Architecture (methodology m0.2.0)

Entry point. Target design and invariants: `TARGET_ARCHITECTURE.md`; agent/role DAG: `AGENT_ARCHITECTURE.md`, `AGENT_ROLES.md`; learning loop: `CONTINUOUS_LEARNING.md`; ideal end state: `PROJECT_MASTER_PLAN.md` §4; status: `CURRENT_STATE.md`. The diagram below is the implemented core.

```
                       ┌───────────────────────── agent/core ─────────────────────────┐
 contracts.py ──gate──▶│ SnapshotStore.fetch_and_store  (refuses storage per licence)  │
 (licence per source)  │ instruments.py  9 asset classes, class-specific validation    │
                       │ observations.py time semantics, observed vs model_estimate    │
                       │ validation.py   duplicates/conflicts/missing/units/gaps       │
                       │ pit.py          PointInTimeStore → view(t) raises LeakageError│
                       └──────────────┬────────────────────────────────────────────────┘
 adapters/ (treasury, ecb_fx) ──Observations──┘
 sources.py + facts.py (SEC, Yahoo) ──▶ pipeline.analyze ──▶ report + citation lint ──▶ registry (analysis)
 registry.py: forecast/1, forecast/2, evaluation records (hash chain)
 evaluation/metrics.py: Brier, log loss, calibration, directional, coverage
 backtest/: simulator (next-bar fills, costs) → stats (Sharpe, Sortino, DD, turnover, bootstrap CI, PSR/DSR)
            experiments.py (declare-before-run; every trial counted)
```

## Invariants (each one has tests)
| Invariant | Where | Test |
|---|---|---|
| A source without a contract is refused. A forbidden storage permission cannot be overridden | `core/contracts.py`, `snapshots.py` | `test_core.Licence` |
| FRED is never requested | `pipeline.fetch_inputs` | `test_adapters.test_no_fred_url_is_ever_requested` |
| Observed values never carry a model version; estimates must | `core/observations.py` | `test_core.Observations` |
| Missing → null + reason; NaN rejected | observations, adapters | `test_core`, `test_adapters` |
| No data with publication_time > t is visible at t, including revisions (vintages) | `core/pit.py` | `test_core.PointInTime` |
| Simulator fills on the next bar; strategies cannot see the fill price | `backtest/simulator.py` | `test_backtest.Simulator` |
| Forecast inputs retrieved after the information cutoff are rejected | `registry._check_v2` | `test_registry_v2` |
| Evaluations are appended, never edit forecasts, and are not allowed before the evaluation date | `registry.register_evaluation` | `test_registry_v2` |
| Experiments are declared before runs; no in-sample runs after the OOS look | `backtest/experiments.py` | `test_backtest.Experiments` |
| Every number in a report is cited | `citations.py` | `test_report_citations` |
| Re-analysis from the same snapshots gives the same hash | `pipeline.bundle_core_hash` | `test_real_snapshot`, `test_report_citations` |

## Implemented vs not
| Component | Status |
|---|---|
| Core model, contracts, observations, validation, PIT store | Implemented, unit-tested |
| Treasury, ECB adapters | Implemented, tested on real excerpts; one live fetch each |
| SEC company pipeline (annual) | Implemented (m0.1 work). Not yet migrated to `Observation`/PIT (facts use their own `filed ≤ as_of` rule) |
| Evaluation metrics; forecast/2; evaluation records | Implemented, tested |
| Backtest simulator v0 + stats + experiment registry | Implemented, **synthetic validation only** |
| Automatic evaluation of due forecasts (`evaluation.evaluate_due_forecasts`) | **Not implemented** (needs validated prices) |
| Benchmarks with total return | **Not implemented** (needs a price + dividend source) |
| Controlled version comparison (`evaluation.compare_versions`) | **Not implemented** (design in `docs/FORECAST_EVALUATION.md`) |
| Vintages for macro data, block bootstrap, short-borrow costs, FX conversion of multi-currency portfolios | **Not implemented** |
| LLM layer (research agents, prompts) | **None.** The `allowed_ai_use` gate exists so no source can enter one silently |

There is **no continuous-improvement loop**. Methodology changes are manual and versioned.
