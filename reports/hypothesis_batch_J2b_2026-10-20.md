# Batch J2b + J6 — JKP follow-ups (2026-10-20)

Generated 2026-10-20T22:46:35+01:00 (Lisbon), code `0b11d22`. **J2b is post-hoc-motivated by the J1 caveat** (benchmark now = EW of the 11 low-cost themes). J6 = volatility-managed momentum vs static momentum. Same data, costs and seal as J1; holdout untouched.
PIT assertions: 1166070 checks, 0 violations.

## J2b: 6 trials; White RC p=0.956, SPA p_c=1.000

| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |
|---|---|---|---|---|---|---|---|---|
| H-J2b-usa | {"lookback": 1} | -1.08% (-2.15%, -0.06%) | -1.46% | -0.336 | 0.000 | 1.000 | -1.17% / -1.06% | no |
| H-J2b-usa | {"lookback": 12} | -0.28% (-1.46%, +0.86%) | +0.26% | -0.081 | 0.009 | 0.977 | -0.62% / -0.18% | no |
| H-J2b-developed | {"lookback": 1} | -1.11% (-1.77%, -0.45%) | -1.47% | -0.675 | 0.000 | 1.000 | -0.55% / -1.29% | no |
| H-J2b-developed | {"lookback": 12} | -0.44% (-0.97%, +0.04%) | +0.31% | -0.315 | 0.000 | 0.984 | -0.99% / -0.27% | no |
| H-J2b-world_ex_us | {"lookback": 1} | -1.19% (-1.81%, -0.58%) | -1.46% | -0.802 | 0.000 | 1.000 | -0.66% / -1.35% | no |
| H-J2b-world_ex_us | {"lookback": 12} | -0.34% (-0.83%, +0.08%) | +0.25% | -0.268 | 0.001 | 0.977 | -0.75% / -0.22% | no |

## J6: 3 trials; White RC p=0.044, SPA p_c=0.048

| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |
|---|---|---|---|---|---|---|---|---|
| H-J6-usa | {"asset": "usa:momentum"} | -0.77% (-2.56%, +0.93%) | -2.35% | -0.108 | 0.095 | 0.674 | -3.24% / +0.00% | no |
| H-J6-developed | {"asset": "developed:momentum"} | +0.17% (-0.97%, +1.29%) | -1.40% | 0.042 | 0.282 | 0.034 | -1.37% / +0.66% | no |
| H-J6-world_ex_us | {"asset": "world_ex_us:momentum"} | +0.16% (-0.98%, +1.19%) | -1.51% | 0.042 | 0.282 | 0.034 | -1.12% / +0.56% | no |

