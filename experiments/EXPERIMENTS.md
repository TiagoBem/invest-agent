# Experiments

Structured log: `experiments/experiments.jsonl`. It is hash-chained (`agent.backtest.experiments`). Verify it with `python -m agent verify`, or with `ExperimentRegistry(path).verify()`.

Rules:
- Declare the experiment (hypothesis, acceptance rule, windows) **before** any run.
- Record every configuration tried. `n_trials` feeds the deflated Sharpe ratio.
- No in-sample tuning after the out-of-sample look. A new idea needs a new experiment id.

## EXP-0001: multiple-testing demonstration (SYNTHETIC)
- **Data:** zero-drift random walk, σ 1%/day, seed 20261019. There are 500 in-sample and 250 out-of-sample steps.
- **Trials:** 20 random long/flat signals (seeds 1000–1019). Costs are 10 bps per trade (5 commission + 2 half-spread + 3 slippage); these are not calibrated.
- **Acceptance rule (declared before running):** an edge needs best in-sample deflated Sharpe > 0.95 **and** a positive out-of-sample Sharpe.
- **Result (run 2026-10-19 ~16:40 Lisbon):**
  - n_trials disclosed: 21 (20 in-sample + 1 out-of-sample).
  - Best in-sample annualised Sharpe: −0.20 (seed 1011).
  - Deflated Sharpe: 0.08.
  - Out-of-sample Sharpe: −1.06.
  - **Edge claimed: no.**
- **Note on the hypothesis:** its secondary expectation was that "the best trial will look good by chance". That did **not** happen here, because costs plus this particular path made every trial negative. The unit test `test_multiple_testing_on_pure_noise` (no costs, different seed) shows the positive-by-chance case.
- **Provenance caveat:** the run records code commit `0f89175`. The driver script `scripts/synthetic_validation.py` was not yet committed at run time; it was committed unchanged in the next commit.
- **Not evidence about any real strategy or market.**
