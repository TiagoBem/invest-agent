# Study DFCAL — retrospective calibration of the daily rules DF-FX/1 and DF-RATES/1 (2026-10-21)

Generated 2026-10-21T09:48:08+01:00 (Lisbon), code `17cdfc5`, plan `DFCAL-2026-10-21` registered before the run (2 trials). Real rule functions from `agent/daily/forecasts.py` (unchanged), one forecast per weekday, routine's cutoff (08:30 Lisbon) and input windows. Evaluation dates ≤ 2024-09-30; later data untouched. Accuracy only.

## DF-FX/1 — EUR/USD 80% interval (30 days)

- n 6632 (1999-04-01..2024-08-30); coverage **78.0%** (95% CI 74.6%–81.3%); range baseline coverage 61.3%
- relative interval score: model 0.0953 vs range 0.1406; diff -0.0454 (95% CI -0.0570 to -0.0340); better in 25/26 years; width 6.6% vs 6.4% of spot
- **passes: True**

## DF-RATES/1 — P(UST 10Y above latest in 30 days)

- n 7886 (1990-02-15..2024-08-30); Brier model 0.2882 vs coin 0.2500; diff +0.0382 (95% CI +0.0223 to +0.0547); better in 6/35 years; mean p 0.490, hit rate 0.446
- reliability: p 0.0-0.2: n 561, mean p 0.10, hit 0.44; p 0.2-0.4: n 2307, mean p 0.31, hit 0.44; p 0.4-0.6: n 2762, mean p 0.50, hit 0.44; p 0.6-0.8: n 1531, mean p 0.69, hit 0.42; p 0.8-1.0: n 754, mean p 0.89, hit 0.54
- **passes: False**

By-year values are in the JSON. Red team: `reports/dfcal_redteam_2026-10-21.md`.
