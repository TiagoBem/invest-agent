# Batch 1-R — corrected re-run of batch 1 (2026-10-20)

Generated 2026-10-20T22:22:56+01:00 (Lisbon), code `515b433`. References batch 1 (records untouched). Audit: `reports/batch1_audit_2026-10-20.md`.
**Rates results are a rate-movement study on synthetic constant-maturity bonds, not investable returns.** Holdout vault NOT touched.
PIT assertions: 3412487 checks, 0 violations in audited runs.

## rates_duration: 13 counted trials (dev 1993-05..2024-09, sealed at 2024-09)
Benchmark ann +5.00%; White RC p=0.988; SPA p_c=1.000

| trial | params | ann net | active ann | stress active | RW p |
|---|---|---|---|---|---|
| H-R1R | {"lookback": 3} | +4.01% | -1.05% | -1.29% | 0.998 |
| H-R1R | {"lookback": 6} | +3.79% | -1.27% | -1.43% | 0.998 |
| H-R1R | {"lookback": 12} | +4.59% | -0.47% | -0.54% | 0.982 |
| H-R2R | {"window": 6} | +4.05% | -1.03% | -1.22% | 0.994 |
| H-R2R | {"window": 12} | +4.19% | -0.90% | -1.03% | 0.992 |
| H-R3R | {"threshold": 0.0} | +4.45% | -0.56% | -0.60% | 0.998 |
| H-R3R | {"threshold": 0.01} | +4.61% | -0.46% | -0.52% | 0.982 |
| H-R4R | {"base": 0.0, "jump": 0.005} | +2.59% | -2.53% | -2.63% | 0.998 |
| H-R4R | {"base": 0.0, "jump": 0.01} | +2.78% | -2.38% | -2.45% | 0.998 |
| H-R5R | {"k": 3} | +4.32% | -0.79% | -1.01% | 0.986 |
| H-R5R | {"k": 6} | +4.58% | -0.52% | -0.68% | 0.982 |
| H-R6R | {"window": 12} | +4.61% | -0.52% | -0.73% | 0.982 |
| H-R6R | {"window": 36} | +4.49% | -0.63% | -0.73% | 0.985 |

| hypothesis | WF active (CI90) | stress | DSR | RW p | eligible |
|---|---|---|---|---|---|
| H-R1R | -0.88% (-2.31%, +0.99%) | -0.71% | 0.062 | 0.982 | no |
| H-R2R | -1.71% (-3.47%, +0.50%) | -1.90% | 0.015 | 0.992 | no |
| H-R3R | -0.47% (-2.04%, +1.35%) | -1.06% | 0.117 | 0.982 | no |
| H-R4R | -2.38% (-4.69%, -0.02%) | -2.48% | 0.007 | 0.998 | no |
| H-R5R | -0.89% (-2.81%, +1.13%) | -0.75% | 0.076 | 0.982 | no |
| H-R6R | -1.27% (-3.17%, +0.54%) | -1.41% | 0.028 | 0.982 | no |

## fx: 16 counted trials (dev 2004-03..2024-09, sealed at 2024-09)
Benchmark ann +1.34%; White RC p=0.235; SPA p_c=0.509

| trial | params | ann net | active ann | stress active | RW p |
|---|---|---|---|---|---|
| H-F1R | {"lookback": 3} | +0.96% | -0.31% | -1.30% | 1.000 |
| H-F1R | {"lookback": 12} | +0.69% | -0.57% | -1.15% | 1.000 |
| H-F2R | {"n": 2} | +2.92% | +1.72% | +1.47% | 0.520 |
| H-F2R | {"n": 3} | +2.08% | +0.82% | +0.57% | 0.867 |
| H-F3R | {"lookback": 1, "n": 2} | +0.67% | -0.54% | -2.96% | 1.000 |
| H-F3R | {"lookback": 1, "n": 3} | +1.14% | -0.12% | -2.20% | 1.000 |
| H-F3R | {"lookback": 3, "n": 2} | +1.72% | +0.49% | -1.03% | 0.967 |
| H-F3R | {"lookback": 3, "n": 3} | +1.60% | +0.34% | -0.93% | 0.972 |
| H-F4R | {"lookback": 3, "n": 3} | +0.24% | -1.01% | -2.28% | 1.000 |
| H-F4R | {"lookback": 12, "n": 3} | +0.21% | -1.05% | -1.86% | 1.000 |
| H-F5R | {"lookback": 36, "n": 3} | +0.83% | -0.43% | -0.97% | 1.000 |
| H-F5R | {"lookback": 60, "n": 3} | +0.79% | -0.47% | -0.89% | 1.000 |

| hypothesis | WF active (CI90) | stress | DSR | RW p | eligible |
|---|---|---|---|---|---|
| H-F1R | -0.85% (-2.53%, +0.90%) | -1.92% | 0.035 | 1.000 | no |
| H-F2R | +1.54% (+0.01%, +3.02%) | +1.24% | 0.659 | 0.520 | no |
| H-F3R | +1.50% (-0.26%, +3.18%) | -0.01% | 0.618 | 0.967 | no |
| H-F4R | -1.98% (-3.51%, -0.33%) | -3.33% | 0.003 | 1.000 | no |
| H-F5R | -0.70% (-2.13%, +0.58%) | -1.12% | 0.041 | 1.000 | no |

## Decision: **WAIT / DO NOT INVEST: no candidate passed every evidence gate**

- H-F2R: wait / do not invest; active CI90 +0.01%…+3.02%; failed multiple_testing, deflated_sharpe, holdout_passed
- H-F3R: wait / do not invest; active CI90 -0.26%…+3.18%; failed multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed
- H-R3R: wait / do not invest; active CI90 -2.04%…+1.35%; failed multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed
- H-R1R: wait / do not invest; active CI90 -2.31%…+0.99%; failed multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed
- H-R5R: wait / do not invest; active CI90 -2.81%…+1.13%; failed multiple_testing, deflated_sharpe, active_ci_lower_gt_0, stress_costs_positive, holdout_passed

## Carry sensitivity to the policy-rate lag (H-F2R, n=2/3)

| lag | trial | active ann | WF active | DSR |
|---|---|---|---|---|
| 0 (look-ahead-prone) | {"n": 2} | +1.66% | +1.50% | 0.885 |
| 0 (look-ahead-prone) | {"n": 3} | +0.68% | +1.50% | 0.885 |
| 1 (pre-registered) | {"n": 2} | +1.72% | +1.54% | 0.659 |
| 1 (pre-registered) | {"n": 3} | +0.82% | +1.54% | 0.659 |
| 2 | {"n": 2} | +1.69% | +1.59% | 0.914 |
| 2 | {"n": 3} | +0.59% | +1.59% | 0.914 |
