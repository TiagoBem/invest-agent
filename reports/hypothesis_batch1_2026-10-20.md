# Hypothesis batch 1 — rates/duration and FX on official data (2026-10-20)

Generated 2026-10-20T21:46:59+01:00 (Lisbon), code `1ba6040`. Standalone research (studies/); not the daily routine. **No result here is a recommendation**; nothing is invested. Returns are approximations (see method).

## Method (pre-registered: `studies/hypotheses/registry.jsonl`, plan record)

- **plan_id**: BATCH1-2026-10-20
- **development_window**: rates: 1993-05..2024-09; fx: 2004-03..2024-09 (common start after the longest lookback)
- **locked_holdout**: last 24 complete months: 2024-10..2026-09; touched ONLY for hypotheses passing every development gate
- **walk_forward**: expanding train >= 120 months, test blocks 36 months, purge 1 + embargo 1 month; selection by training Sharpe of excess return
- **gates**: ["Romano-Wolf stepdown adjusted p < 0.10 (family = all trials of the asset class, vs benchmark)", "deflated Sharpe of walk-forward active returns >= 0.95 (n_trials = family trials)", "walk-forward active return CI90 lower bound > 0 after base costs", "walk-forward active return > 0 after stress costs"]
- **holdout_pass**: holdout active return > 0 after base costs AND holdout max drawdown not worse than 1.5x development
- **benchmarks**: {"rates_duration": "buy-and-hold 10Y (also reported: cash)", "fx": "EUR cash (zero excess); also equal-weight long basket"}
- **data**: US Treasury par yields 1990–2026 (CC0); ECB reference rates 1999–2026; BIS policy rates (monthly).
- **bond returns**: constant-maturity par-bond approximation `y0·Δt − D·Δy + ½·C·Δy²` (no roll-down, no index); cash = 3M bill.
- **FX returns** (EUR investor): spot change vs ECB fix + policy-rate differential as deposit proxy (assumption-based availability).
- **PIT**: signals for month m use completed returns to m−2 and levels at the second-to-last observation of m−1 (enforced by `View`).
- **costs**: rates 2 bp per unit turnover (stress 10 bp); FX 3 bp (stress 15 bp). No taxes; no financing spread.

## Family `rates_duration` — 13 trials, development 1993-05..2024-09

Benchmark `bh_10y`: ann. return +4.41%, Sharpe 0.29, max DD -26.3%.
White Reality Check p = 0.979; Hansen SPA p (consistent) = 1.000 (lower 1.000, upper 1.000); stationary bootstrap, mean block 6, 2000 draws.

| trial | params | ann. net | Sharpe | active vs bench (ann.) | IR | max DD | turnover/yr | stress active | RW adj. p |
|---|---|---|---|---|---|---|---|---|---|
| H-R1 | {"lookback": 3} | +4.03% | 0.28 | -0.47% | -0.10 | -10.0% | 2.8 | -0.70% | 0.982 |
| H-R1 | {"lookback": 6} | +3.12% | 0.14 | -1.37% | -0.27 | -12.2% | 2.0 | -1.53% | 0.997 |
| H-R1 | {"lookback": 12} | +3.86% | 0.24 | -0.62% | -0.15 | -10.5% | 1.1 | -0.71% | 0.988 |
| H-R2 | {"window": 6} | +3.74% | 0.25 | -0.77% | -0.15 | -11.5% | 2.3 | -0.96% | 0.988 |
| H-R2 | {"window": 12} | +3.84% | 0.26 | -0.67% | -0.13 | -12.9% | 1.6 | -0.79% | 0.986 |
| H-R3 | {"threshold": 0.0} | +3.86% | 0.23 | -0.57% | -0.20 | -24.4% | 0.5 | -0.61% | 0.997 |
| H-R3 | {"threshold": 0.01} | +4.04% | 0.28 | -0.45% | -0.10 | -17.2% | 0.6 | -0.50% | 0.982 |
| H-R4 | {"base": 0.0, "jump": 0.005} | +2.50% | 0.02 | -2.06% | -0.32 | -22.1% | 1.2 | -2.16% | 0.997 |
| H-R4 | {"base": 0.0, "jump": 0.01} | +2.76% | 0.12 | -1.85% | -0.26 | -10.7% | 0.9 | -1.92% | 0.997 |
| H-R5 | {"k": 3} | +3.98% | 0.30 | -0.55% | -0.10 | -11.6% | 2.8 | -0.77% | 0.982 |
| H-R5 | {"k": 6} | +4.21% | 0.32 | -0.31% | -0.06 | -11.4% | 2.0 | -0.47% | 0.964 |
| H-R6 | {"window": 12} | +4.08% | 0.33 | -0.47% | -0.10 | -12.9% | 2.7 | -0.68% | 0.982 |
| H-R6 | {"window": 36} | +3.95% | 0.30 | -0.59% | -0.13 | -13.3% | 1.3 | -0.69% | 0.984 |

## Family `fx` — 12 trials, development 2004-03..2024-09

Benchmark `fx_none`: ann. return +1.32%, Sharpe n/a, max DD +0.0%.
White Reality Check p = 0.233; Hansen SPA p (consistent) = 0.598 (lower 0.383, upper 0.598); stationary bootstrap, mean block 6, 2000 draws.

| trial | params | ann. net | Sharpe | active vs bench (ann.) | IR | max DD | turnover/yr | stress active | RW adj. p |
|---|---|---|---|---|---|---|---|---|---|
| H-F1 | {"lookback": 3} | +1.00% | -0.07 | -0.24% | -0.07 | -18.9% | 6.8 | -1.06% | 1.000 |
| H-F1 | {"lookback": 12} | +0.73% | -0.13 | -0.51% | -0.13 | -15.1% | 3.4 | -0.91% | 1.000 |
| H-F2 | {"n": 2} | +2.90% | 0.30 | +1.72% | 0.30 | -20.4% | 0.5 | +1.65% | 0.592 |
| H-F2 | {"n": 3} | +1.97% | 0.17 | +0.73% | 0.17 | -16.3% | 0.6 | +0.66% | 0.927 |
| H-F3 | {"lookback": 1, "n": 2} | +0.71% | -0.10 | -0.48% | -0.10 | -19.4% | 18.6 | -2.72% | 1.000 |
| H-F3 | {"lookback": 1, "n": 3} | +1.18% | -0.02 | -0.06% | -0.02 | -16.0% | 15.8 | -1.96% | 0.998 |
| H-F3 | {"lookback": 3, "n": 2} | +1.78% | 0.12 | +0.57% | 0.12 | -15.3% | 11.2 | -0.77% | 0.942 |
| H-F3 | {"lookback": 3, "n": 3} | +1.64% | 0.10 | +0.40% | 0.10 | -11.9% | 9.1 | -0.69% | 0.956 |
| H-F4 | {"lookback": 3, "n": 3} | +0.28% | -0.23 | -0.95% | -0.23 | -24.5% | 9.1 | -2.04% | 1.000 |
| H-F4 | {"lookback": 12, "n": 3} | +0.25% | -0.26 | -0.99% | -0.26 | -21.4% | 5.2 | -1.62% | 1.000 |
| H-F5 | {"lookback": 36, "n": 3} | +0.87% | -0.10 | -0.38% | -0.10 | -12.2% | 3.0 | -0.73% | 1.000 |
| H-F5 | {"lookback": 60, "n": 3} | +0.78% | -0.13 | -0.47% | -0.13 | -12.2% | 2.0 | -0.71% | 1.000 |

## Walk-forward out-of-sample (development period) and gates

| hypothesis | WF window | active ann. (CI90) | stress active | Sharpe | IR | DSR | RW p | hit 1m/3m/12m | rising / falling-rate regime active | survivor |
|---|---|---|---|---|---|---|---|---|---|---|
| H-R1 | 2003-05..2024-09 | -0.52% (-1.95%, +1.29%) | -0.77% | 0.18 | -0.11 | 0.135 | 0.982 | 0.34/0.34/0.45 | -0.34% / -0.71% | no |
| H-R2 | 2003-05..2024-09 | -1.35% (-3.12%, +0.87%) | -1.55% | 0.05 | -0.25 | 0.039 | 0.986 | 0.38/0.32/0.38 | -0.27% / -2.51% | no |
| H-R3 | 2003-05..2024-09 | -0.96% (-2.39%, +0.61%) | -1.00% | 0.10 | -0.24 | 0.042 | 0.982 | 0.47/0.34/0.25 | -0.24% / -1.74% | no |
| H-R4 | 2003-05..2024-09 | -1.77% (-4.07%, +0.60%) | -1.87% | -0.04 | -0.27 | 0.031 | 0.997 | 0.44/0.44/0.45 | +0.36% / -4.04% | no |
| H-R5 | 2003-05..2024-09 | -0.54% (-2.46%, +1.47%) | -0.75% | 0.20 | -0.10 | 0.149 | 0.964 | 0.40/0.38/0.33 | -0.14% / -0.97% | no |
| H-R6 | 2003-05..2024-09 | -1.08% (-2.94%, +0.71%) | -1.22% | 0.10 | -0.23 | 0.051 | 0.982 | 0.44/0.34/0.39 | +0.07% / -2.30% | no |
| H-F1 | 2014-03..2024-09 | -0.80% (-2.47%, +0.96%) | -1.70% | -0.24 | -0.24 | 0.050 | 1.000 | 0.46/0.50/0.60 | +0.14% / -2.29% | no |
| H-F2 | 2014-03..2024-09 | +1.55% (+0.05%, +3.03%) | +1.43% | 0.43 | 0.43 | 0.693 | 0.592 | 0.57/0.62/0.70 | +2.34% / +0.30% | no |
| H-F3 | 2014-03..2024-09 | +1.63% (-0.11%, +3.30%) | +0.30% | 0.43 | 0.43 | 0.698 | 0.942 | 0.58/0.57/0.60 | +1.86% / +1.26% | no |
| H-F4 | 2014-03..2024-09 | -1.92% (-3.45%, -0.27%) | -3.09% | -0.58 | -0.58 | 0.004 | 1.000 | 0.46/0.38/0.40 | -2.23% / -1.42% | no |
| H-F5 | 2014-03..2024-09 | -0.65% (-2.05%, +0.61%) | -0.93% | -0.22 | -0.22 | 0.058 | 1.000 | 0.49/0.38/0.40 | -1.12% / +0.09% | no |

Locked-holdout touches: 0 (none — no hypothesis passed the development gates).


## Decision engine

**WAIT / DO NOT INVEST: no candidate passed every evidence gate**

| rank | candidate | decision | expected active ann. CI90 | 12m scenario p5 / p50 / p95 | ES 5% (monthly) | max DD | data quality | failed gates |
|---|---|---|---|---|---|---|---|---|
| 1 | H-F2 | wait / do not invest | +0.05% … +3.03% | -3.54% / +1.75% / +6.43% | -2.31% | -7.6% | 0.7 | multiple_testing, deflated_sharpe, holdout_passed |
| 2 | H-F3 | wait / do not invest | -0.11% … +3.30% | -3.72% / +1.37% / +7.58% | -2.24% | -6.5% | 0.7 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, holdout_passed |
| 3 | H-R1 | wait / do not invest | -1.95% … +1.29% | -7.28% / -0.72% / +7.92% | -4.01% | -10.0% | 1.0 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 4 | H-R3 | wait / do not invest | -2.39% … +0.61% | -9.07% / +0.00% / +4.75% | -4.72% | -23.9% | 1.0 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 5 | H-R5 | wait / do not invest | -2.46% … +1.47% | -8.45% / -1.07% / +9.85% | -3.53% | -11.6% | 1.0 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 6 | H-F5 | wait / do not invest | -2.05% … +0.61% | -4.85% / -0.72% / +3.47% | -1.86% | -8.1% | 0.7 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 7 | H-F1 | wait / do not invest | -2.47% … +0.96% | -6.83% / -0.33% / +4.11% | -2.23% | -16.1% | 0.7 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 8 | H-R6 | wait / do not invest | -2.94% … +0.71% | -8.86% / -0.99% / +7.74% | -3.69% | -12.9% | 1.0 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 9 | H-R2 | wait / do not invest | -3.12% … +0.87% | -9.20% / -1.41% / +9.21% | -3.87% | -11.5% | 1.0 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 10 | H-R4 | wait / do not invest | -4.07% … +0.60% | -12.35% / -0.71% / +8.36% | -3.31% | -22.1% | 1.0 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |
| 11 | H-F4 | wait / do not invest | -3.45% … -0.27% | -6.94% / -1.80% / +3.20% | -1.95% | -21.4% | 0.7 | multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed |

Ranges are bootstrap scenario ranges of past active returns, not forecasts or targets.

## Blocked hypotheses (specs registered, not run)

- H-E1: Cross-sectional equity momentum 12-1 (Jegadeesh-Titman) — blocked by data_source (Alpha Vantage free tier: TIME_SERIES_DAILY compact = last 100 bars, full/adjusted are premium; storage terms unclear)
- H-E2: Quality: high FCF margin / ROIC firms outperform after costs — blocked by data_source (validated prices missing)
