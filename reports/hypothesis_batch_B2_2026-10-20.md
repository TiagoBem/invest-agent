# Batch 2 — FX carry with BLS macro regime filters (2026-10-20)

Generated 2026-10-20T22:43:06+01:00 (Lisbon), code `89a3fb6`. References batch 1-R H-F2R (n=2, rate_lag=1, not re-tuned). Benchmark = unfiltered carry, same costs (3 bp/turnover + 0.5 bp/month hold; stress 15 + 2). BLS month k usable from the 1st of k+2. Unemployment = latest vintage (revision bias). Panel sealed at 2024-09; holdout untouched.
PIT assertions: 111328 checks, 0 violations.
White RC p=0.304, SPA p_c=0.275, 3 trials.

| hypothesis | full-dev active ann | WF active vs carry (CI90) | stress | IR | DSR | RW p | eligible |
|---|---|---|---|---|---|---|---|
| H-B2-unemp_not_rising | +0.02% | -0.22% (-0.93%, +0.16%) | -0.33% | -0.158 | 0.226 | 0.518 | no |
| H-B2-sahm_ok | +0.05% | -0.47% (-1.24%, +0.01%) | -0.50% | -0.519 | 0.004 | 0.518 | no |
| H-B2-cpi_yoy_below_4 | +0.72% | +0.09% (-0.48%, +0.76%) | +0.14% | 0.049 | 0.449 | 0.280 | no |
