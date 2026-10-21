# Batch COTEQ — COT positioning in equity-index futures vs JKP market returns (2026-10-21)

Generated 2026-10-21T01:47:24+01:00 (Lisbon), code `ccd4b39`, plan `COTEQ-2026-10-21` registered before the run (63 counted trials). PIT checks 1011, violations 0. Dev returns 2001-02..2023-12; JKP ≥ 2024-01 and the COT holdout never built.

Active return = s·r(m+1) − 2 bp·|Δs| versus buy-and-hold (weight 1+s). Source: CFTC Commitments of Traders (public domain); JKP (CC BY-NC 4.0).

## Baselines (full dev sample)

| market | months | buy-and-hold ann (Sharpe) | zero vs B&H | 12m price-momentum timing active ann |
|---|---|---|---|---|
| usa | 2001-01..2023-11 | +8.15% (0.45) | -8.15% | +4.41% |
| jpn | 2001-01..2023-11 | +4.71% (0.31) | -4.71% | +4.56% |
| emerging | 2001-01..2023-11 | +8.27% (0.44) | -8.27% | +3.80% |

## Timing hypotheses (walk-forward OOS, net of 2 bp)

| hypothesis | OOS from | WF ann (CI90) | NW t | stress 6bp | DSR | min RW p | α vs pmom t | halves | yearly IC (pos share) | eligible |
|---|---|---|---|---|---|---|---|---|---|---|
| H-COTEQ1-usa | 2006-01 | +0.02% (-4.38%, +4.26%) | 0.01 | -0.10% | 0.01 | 0.295 | 0.13 | -5.56% / +5.54% | +0.000 (0%) | no |
| H-COTEQ1-jpn | 2006-01 | -2.96% (-5.11%, -0.37%) | -1.96 | -3.11% | 0.00 | 1.000 | -1.93 | -6.54% / +0.59% | +0.248 (100%) | no |
| H-COTEQ1-emerging | 2006-01 | +1.14% (-1.41%, +3.14%) | 0.82 | +1.08% | 0.06 | 0.613 | 0.87 | -1.54% / +3.79% | n/a | no |
| H-COTEQ2-usa | 2006-01 | +0.36% (-5.65%, +5.75%) | 0.10 | -0.05% | 0.01 | 0.903 | 0.24 | -3.24% / +3.92% | -0.011 (52%) | no |
| H-COTEQ2-jpn | 2006-01 | +0.94% (-3.52%, +5.46%) | 0.34 | +0.63% | 0.02 | 0.999 | 0.32 | +2.25% / -0.36% | -0.009 (48%) | no |
| H-COTEQ2-emerging | 2006-01 | +1.57% (-3.27%, +6.99%) | 0.51 | +1.25% | 0.03 | 0.902 | 0.50 | -2.68% / +5.78% | -0.033 (54%) | no |
| H-COTEQ3-usa | 2006-01 | +1.95% (-1.85%, +6.46%) | 0.82 | +1.83% | 0.05 | 0.422 | 0.85 | -0.65% / +4.52% | +0.039 (57%) | no |
| H-COTEQ3-jpn | 2006-01 | -5.07% (-7.81%, -2.56%) | -3.16 | -5.20% | 0.00 | 1.000 | -3.22 | -8.00% / -2.18% | +0.003 (52%) | no |
| H-COTEQ3-emerging | 2006-01 | +1.50% (-1.07%, +3.95%) | 0.98 | +1.44% | 0.11 | 0.785 | 0.99 | -1.48% / +4.46% | -0.019 (50%) | no |
| H-COTEQ4-usa | 2006-01 | -3.62% (-7.27%, -0.27%) | -1.75 | -3.76% | 0.00 | 1.000 | -1.99 | -1.43% / -5.78% | -0.214 (29%) | no |
| H-COTEQ4-emerging | 2006-01 | -1.92% (-5.01%, +0.98%) | -1.09 | -1.98% | 0.00 | 1.000 | -1.05 | -2.00% / -1.84% | -0.107 (20%) | no |
| H-COTEQ5-usa | 2006-01 | +3.40% (-3.13%, +11.75%) | 0.80 | +3.26% | 0.07 | 0.180 | 0.86 | +4.56% / +2.25% | -0.080 (50%) | no |
| H-COTEQ5-jpn | 2006-01 | -0.06% (-5.51%, +5.85%) | -0.02 | -0.23% | 0.01 | 0.865 | -0.65 | -2.84% / +2.69% | -0.101 (36%) | no |
| H-COTEQ5-emerging | 2006-01 | +1.89% (-5.88%, +10.13%) | 0.40 | +1.78% | 0.03 | 0.892 | 0.87 | +4.02% / -0.23% | -0.040 (45%) | no |

## COTEQ6 — crowding as volatility predictor (yearly expanding refit)

| hypothesis | first test year | rel MAE vs trailing |r| | years better | t | Holm p | eligible |
|---|---|---|---|---|---|---|
| H-COTEQ6-usa | 2006 | 1.0089 | 9/18 | 1.29 | 1.000 | False |
| H-COTEQ6-jpn | 2006 | 1.0335 | 9/18 | 1.79 | 1.000 | False |
| H-COTEQ6-emerging | 2019 | 1.0467 | 2/5 | 0.85 | 1.000 | False |

Caveats: JKP market returns are cash-index excess returns (futures basis/roll ignored); S&P positioning combines big and E-mini contracts in big-contract equivalents; TFF signals exist only from 2010-12 and MSCI EM from 2011-06 (zero active before), so EM tests have low power; Nikkei positioning (USD contract) is mapped to JKP Japan (TOPIX-like universe).
