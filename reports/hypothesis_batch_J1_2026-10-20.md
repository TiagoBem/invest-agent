# Batch J1 — factor research on JKP Global Factor Data (2026-10-20)

Generated 2026-10-20T22:29:24+01:00 (Lisbon), code `568fbeb`. Data: Jensen, Kelly & Pedersen (2023), jkpfactors.com, CC BY-NC 4.0, vintage 2026-10-20 (`reports/data_vintages/jkp_2026-10-20.json`). Paper long-short portfolios, USD excess returns; theme running costs subtracted (10/35/50/100 bp/month, stress 2x) + 20 bp per unit of weight change. Panels sealed at 2023-12; holdout 2024-01..2025-12 NOT touched.
PIT assertions: 1395360 checks, 0 violations.

## static: 28 trials, dev 1989-01..2023-12; White RC p=0.370, SPA p_c=0.110

| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |
|---|---|---|---|---|---|---|---|---|
| H-J1-developed | {"assets": ["developed:value"]} | +3.02% (-0.40%, +6.55%) | +1.75% | 0.403 | 0.000 | 0.313 | +9.12% / +1.10% | no |
| H-J1-usa | {"assets": ["usa:value"]} | +2.80% (-2.79%, +9.15%) | +1.53% | 0.186 | 0.000 | 0.910 | +9.29% / +0.76% | no |
| H-J1-usa | {"assets": ["usa:quality"]} | +2.76% (+0.89%, +4.88%) | +1.49% | 0.477 | 0.000 | 0.106 | +4.51% / +2.21% | no |
| H-J1-usa | {"assets": ["usa:profitability"]} | +2.09% (-1.16%, +6.04%) | +0.82% | 0.211 | 0.000 | 0.491 | +4.80% / +1.24% | no |
| H-J1-usa | {"assets": ["usa:investment"]} | +1.80% (-1.34%, +5.44%) | +0.53% | 0.199 | 0.000 | 0.816 | +7.91% / -0.13% | no |
| H-J1-developed | {"assets": ["developed:quality"]} | +1.63% (+0.28%, +3.06%) | +0.35% | 0.412 | 0.000 | 0.244 | +1.21% / +1.76% | no |
| H-J1-developed | {"assets": ["developed:value", "developed:momentum", "developed:quality", "developed:low_risk"]} | +1.61% (+0.01%, +3.53%) | -0.41% | 0.355 | 0.000 | 0.514 | +4.75% / +0.62% | no |
| H-J1-usa | {"assets": ["usa:value", "usa:momentum", "usa:quality", "usa:low_risk"]} | +1.43% (-1.30%, +4.80%) | -0.59% | 0.166 | 0.000 | 0.889 | +5.67% / +0.09% | no |
| H-J1-developed | {"assets": ["developed:profitability"]} | +1.40% (+0.09%, +2.70%) | +0.13% | 0.399 | 0.000 | 0.260 | +0.89% / +1.56% | no |
| H-J1-developed | {"assets": ["developed:low_risk"]} | +1.17% (-2.17%, +4.78%) | -0.10% | 0.134 | 0.000 | 0.959 | +4.50% / +0.12% | no |
| H-J1-developed | {"assets": ["developed:investment"]} | +1.06% (-0.95%, +3.21%) | -0.21% | 0.226 | 0.000 | 0.959 | +4.77% / -0.11% | no |
| H-J1-usa | {"assets": ["usa:low_risk"]} | +0.89% (-4.46%, +7.08%) | -0.38% | 0.053 | 0.000 | 0.996 | +3.35% / +0.12% | no |
| H-J1-developed | {"assets": ["developed:momentum"]} | +0.63% (-2.44%, +4.12%) | -3.64% | 0.067 | 0.000 | 1.000 | +4.16% / -0.48% | no |
| H-J1-developed | {"assets": ["developed:debt_issuance"]} | +0.60% (+0.01%, +1.23%) | -0.67% | 0.358 | 0.000 | 0.995 | +1.41% / +0.34% | no |
| H-J1-usa | {"assets": ["usa:debt_issuance"]} | +0.54% (-0.62%, +1.69%) | -0.73% | 0.183 | 0.000 | 0.223 | +4.48% / -0.70% | no |
| H-J1-developed | {"assets": ["developed:profit_growth"]} | +0.53% (-0.56%, +1.70%) | -0.74% | 0.187 | 0.000 | 0.310 | -0.55% / +0.88% | no |
| H-J1-usa | {"assets": ["usa:size"]} | +0.37% (-2.35%, +3.26%) | -0.90% | 0.045 | 0.000 | 1.000 | +7.47% / -1.87% | no |
| H-J1-developed | {"assets": ["developed:size"]} | -0.08% (-1.76%, +1.59%) | -1.35% | -0.019 | 0.000 | 1.000 | +3.62% / -1.25% | no |
| H-J1-usa | {"assets": ["usa:accruals"]} | -0.35% (-1.84%, +0.76%) | -1.62% | -0.096 | 0.000 | 0.985 | -1.14% / -0.10% | no |
| H-J1-developed | {"assets": ["developed:accruals"]} | -0.41% (-1.37%, +0.66%) | -1.68% | -0.154 | 0.000 | 1.000 | +0.62% / -0.74% | no |
| H-J1-usa | {"assets": ["usa:momentum"]} | -0.73% (-4.91%, +3.55%) | -5.00% | -0.052 | 0.000 | 1.000 | +5.54% / -2.70% | no |
| H-J1-usa | {"assets": ["usa:profit_growth"]} | -1.01% (-2.71%, +0.51%) | -2.28% | -0.233 | 0.000 | 1.000 | -0.76% / -1.09% | no |
| H-J1-usa | {"assets": ["usa:low_leverage"]} | -1.40% (-7.05%, +3.63%) | -2.67% | -0.097 | 0.000 | 1.000 | -2.85% / -0.94% | no |
| H-J1-developed | {"assets": ["developed:low_leverage"]} | -2.65% (-5.20%, -0.17%) | -3.92% | -0.482 | 0.000 | 1.000 | -5.04% / -1.89% | no |
| H-J1-usa | {"assets": ["usa:seasonality"]} | -4.54% (-5.34%, -3.64%) | -10.61% | -1.994 | 0.000 | 1.000 | -2.12% / -5.30% | no |
| H-J1-developed | {"assets": ["developed:seasonality"]} | -4.90% (-5.34%, -4.40%) | -10.97% | -3.809 | 0.000 | 1.000 | -3.38% / -5.38% | no |
| H-J1-usa | {"assets": ["usa:short_term_reversal"]} | -10.96% (-12.26%, -9.27%) | -23.03% | -2.065 | 0.000 | 1.000 | -10.23% / -11.19% | no |
| H-J1-developed | {"assets": ["developed:short_term_reversal"]} | -12.21% (-13.38%, -11.02%) | -24.28% | -3.548 | 0.000 | 1.000 | -14.15% / -11.59% | no |

## timing: 8 trials, dev 1989-01..2023-12; White RC p=0.226, SPA p_c=0.000

| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |
|---|---|---|---|---|---|---|---|---|
| H-J3-usa | {"asset": "usa:momentum", "market": "usa:mkt"} | +1.28% (-1.80%, +4.37%) | +2.14% | 0.162 | 0.019 | 0.421 | -0.85% / +1.96% | no |
| H-J3-developed | {"asset": "developed:momentum", "market": "developed:mkt"} | +1.17% (-1.48%, +3.73%) | +2.37% | 0.165 | 0.023 | 0.421 | -2.00% / +2.17% | no |
| H-J2-world_ex_us | {"assets": "13 assets", "lookback": 12} | +1.00% (+0.54%, +1.40%) | +2.89% | 0.841 | 0.903 | 0.000 | +0.66% / +1.11% | no |
| H-J2-developed | {"assets": "13 assets", "lookback": 12} | +0.92% (+0.44%, +1.37%) | +2.96% | 0.713 | 0.775 | 0.000 | +0.47% / +1.07% | no |
| H-J2-usa | {"assets": "13 assets", "lookback": 12} | +0.92% (-0.14%, +1.94%) | +2.77% | 0.295 | 0.103 | 0.096 | +0.36% / +1.10% | no |
| H-J2-developed | {"assets": "13 assets", "lookback": 1} | +0.19% (-0.43%, +0.82%) | +1.36% | 0.124 | 0.015 | 0.509 | +0.56% / +0.07% | no |
| H-J2-world_ex_us | {"assets": "13 assets", "lookback": 1} | +0.14% (-0.45%, +0.73%) | +1.39% | 0.102 | 0.011 | 0.509 | +0.42% / +0.05% | no |
| H-J2-usa | {"assets": "13 assets", "lookback": 1} | -0.07% (-1.07%, +0.84%) | +1.06% | -0.023 | 0.002 | 0.656 | -0.42% / +0.05% | no |

## country: 2 trials, dev 1989-01..2023-12; White RC p=0.395, SPA p_c=0.409

| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |
|---|---|---|---|---|---|---|---|---|
| H-J4 | {"assets": "23 assets", "lookback": 6, "n": 4} | -0.55% (-2.47%, +1.21%) | -1.89% | -0.097 | 0.242 | 0.667 | +0.29% / -0.81% | no |
| H-J4 | {"assets": "23 assets", "lookback": 12, "n": 4} | -1.18% (-2.81%, +1.03%) | -2.28% | -0.201 | 0.108 | 0.418 | -2.23% / -0.85% | no |

## Decision: **WAIT / DO NOT INVEST: no candidate passed every evidence gate**

Holdout never touched, so nothing can become a candidate here; eligible = passed every development gate.

- H-J2-world_ex_us {"assets": "13 assets", "lookback": 12}: wait / do not invest; 12m scenario p5/p50/p95 -1.64%/+1.00%/+2.83%; failed: deflated_sharpe, holdout_passed
- H-J2-developed {"assets": "13 assets", "lookback": 12}: wait / do not invest; 12m scenario p5/p50/p95 -1.82%/+0.95%/+3.09%; failed: deflated_sharpe, holdout_passed
- H-J1-usa {"assets": ["usa:quality"]}: wait / do not invest; 12m scenario p5/p50/p95 -7.41%/+2.98%/+12.99%; failed: multiple_testing, deflated_sharpe, holdout_passed
- H-J1-developed {"assets": ["developed:quality"]}: wait / do not invest; 12m scenario p5/p50/p95 -5.33%/+1.75%/+8.38%; failed: multiple_testing, deflated_sharpe, holdout_passed
- H-J1-developed {"assets": ["developed:profitability"]}: wait / do not invest; 12m scenario p5/p50/p95 -6.20%/+1.82%/+7.16%; failed: multiple_testing, deflated_sharpe, holdout_passed
- H-J1-developed {"assets": ["developed:debt_issuance"]}: wait / do not invest; 12m scenario p5/p50/p95 -2.00%/+0.39%/+3.73%; failed: multiple_testing, deflated_sharpe, stress_costs_positive, holdout_passed
- H-J1-developed {"assets": ["developed:value", "developed:momentum", "developed:quality", "developed:low_risk"]}: wait / do not invest; 12m scenario p5/p50/p95 -6.36%/+1.19%/+12.35%; failed: multiple_testing, deflated_sharpe, stress_costs_positive, holdout_passed
- H-J2-usa {"assets": "13 assets", "lookback": 12}: wait / do not invest; 12m scenario p5/p50/p95 -4.32%/+0.97%/+4.76%; failed: multiple_testing, deflated_sharpe, active_ci_lower_gt_0, holdout_passed
