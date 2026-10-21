# H-CAL1 (10-K/A flag for interval calibration) and H-NT2 (late-filing notices) — 2026-10-21

Generated 2026-10-21T01:56:28+01:00 (Lisbon), code `f9ff9a0`, plan `CALNT-2026-10-21` registered before the run (5 trials). Vault (origins ≥ 2024) untouched.

## H-CAL1 — pooled vs flag-specific 80% intervals (interval score, lower = better)

| target | n (flagged) | score pooled → flagged-specific | t (year) | p Holm | coverage all: pooled / specific | coverage flagged: pooled / specific | flagged cov closer to 80% (years) | passes |
|---|---|---|---|---|---|---|---|---|
| F1-rev | 17948 (3263) | 1.0587 → 1.0567 | -2.89 | 0.0221 | 74.7% / 75.0% | 71.8% / 75.5% | 7/9 | True |
| F1-eps | 13997 (2581) | 3.9013 → 3.9034 | 0.19 | 0.5736 | 77.8% / 77.9% | 76.9% / 77.5% | 3/9 | False |
| F2-rev | 133628 (20890) | 0.7608 → 0.7599 | -2.89 | 0.0221 | 75.9% / 76.1% | 73.0% / 77.0% | 10/12 | True |

## H-NT2 — NT 10-K/10-Q in the prior 365 days → signed F1-M3 error

EDGAR full-index master.gz 2009Q1–2023Q4 (53276 NT filings).

| target | years | mean error NT − other | years negative | t | p Holm | n NT / other | passes |
|---|---|---|---|---|---|---|---|
| rev | 11 | -0.0510 | 10/11 | -4.54 | 0.0011 | 2008 / 19952 | True |
| eps | 11 | -0.1494 | 9/11 | -2.77 | 0.0100 | 1249 / 15770 | True |

Caveats: accuracy statements only; flags are firm types (see the H-RST red team); F2 intervals use in-sample training residuals, F1 intervals use past out-of-sample residuals; firms that stop filing have no outcome (survivorship toward zero errors for NT firms).
