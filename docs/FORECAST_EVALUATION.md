# Forecast evaluation (formerly EVALUATION_PLAN.md; renamed 19 Oct, see DECISION_LOG D-008)

## Principles
1. **Pre-registration.** Every forecast (`forecast/2`) fixes, before the outcome is known:
   - question and outcome definition;
   - horizon and evaluation date;
   - information cutoff;
   - baseline and benchmark;
   - scoring method;
   - code, methodology, model, prompt and strategy versions.
   The registry rejects inputs retrieved after the cutoff.
2. **Append-only.** Evaluations are new records. Forecasts are never edited. A missing outcome is recorded with `missing_outcome_reason`, not dropped (survivorship).
3. **Honest sample sizes.** Every metric is reported with `n`. Rates come with a Wilson 95% CI, and Sharpe with a bootstrap CI. With fewer than about 30 scored forecasts per question type, results are labelled *inconclusive*.
4. **Baselines first.** A method only counts as better if it beats its pre-registered baseline:
   - probability forecasts: the base rate or p = 0.5;
   - direction: the sign of the trailing return, or always-up;
   - valuation: the market price itself, i.e. a random-walk benchmark;
   - strategies: buy-and-hold of the benchmark, after costs.

## Metrics (implemented in `agent/evaluation/metrics.py`)
| Forecast type | Metrics |
|---|---|
| Binary probability | Brier, log loss, calibration bins + ECE |
| Direction | Directional accuracy + Wilson CI, with zero returns excluded and counted |
| Interval | Coverage vs nominal + Wilson CI (is the nominal level inside the CI?) |
| Strategy (backtest) | Total return, CAGR, annualised vol, Sharpe, Sortino, max drawdown, turnover, costs, information ratio vs benchmark, bootstrap Sharpe CI, deflated Sharpe with the disclosed number of trials |

## Backtest protocol (framework v0 in `agent/backtest/`)
1. Declare the experiment in `experiments/experiments.jsonl` (hypothesis, acceptance rule, in-sample and out-of-sample windows) before running anything.
2. Data flows only through the `PointInTimeStore`. Strategies receive `view(t)`, and future data raises `LeakageError`.
3. Fills happen at the next bar's close. Costs come from an explicit `CostModel` (default zero; the chosen values are recorded per run).
4. Every configuration tried is recorded. The deflated Sharpe uses `n_trials` and the cross-trial Sharpe variance.
5. Out-of-sample runs happen once. Any later in-sample run on the same experiment is refused.
6. An edge is claimed only if the declared acceptance rule passes **out of sample**, after costs, against the benchmark.

## Controlled version comparison (design; not implemented)
1. Freeze baseline version B and candidate C, i.e. code commit, methodology and assumption set.
2. Pick frozen cases: the same snapshot ids and as-of dates.
3. Pre-register a metric and threshold.
4. Run both and report deltas with CIs.
5. Adoption is a manual decision recorded in an ADR. Nothing switches automatically.

## Validation so far
- Metric and simulator correctness is checked against hand calculations and synthetic known answers (`tests/test_eval_metrics.py`, `tests/test_backtest.py`).
- EXP-0001 (synthetic) exercised the multiple-testing disclosure.
- **No real forecast has been scored. No real strategy has been tested.**

## Agent-layer forecasts (M1)
- The Forecast Auditor reviews proposals, but the decision is the deterministic `forecast_gate`: every field defined (question, outcome definition, horizon, evaluation date, baseline, benchmark, scoring method, outcome source) **and** an outcome source that is validated and storable.
- Gate abstains → `forecast_abstention` record with reasons, linked to the run's `research_core_sha256`. Real example: `FCA:AAPL:agent_research:v1` (outcome source Yahoo unvalidated; benchmark undefined as an instrument; no probability).
- Gate passes → forecast/2 registration (not yet exercised on real data, because no validated price source exists).
