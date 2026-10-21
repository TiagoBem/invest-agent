# Red team — COT batch 1 (21 Oct 2026)

Separate script (`scripts/cot_redteam.py`) whose job is to refute the batch-1 results. Diagnostics below are not selection steps and are not recorded as trials; COT6R grid points are recorded (4 trials).
PIT assertions in this pass: 1,851,583, violations 0.

## 1. Look-ahead

- TFF/Disaggregated backcast history (2006-06..2010-07 / 2009-09) was not public in real time and uses later classifications. Fixed in `agent/cot/calendar.available_utc_report` + `Panel(extra_report=...)` (no TFF signal before 2010-12-03).
- Legacy COT files are the CURRENT versions: CFTC corrections to past weeks are not tracked by vintage (only one vintage collected). Residual risk.
- Treasury/EIA prices: signals use prices dated strictly before the execution date (asserted).

## 2. COT6R (corrected re-run)

| hypothesis | first signal | WF active/yr (CI90) | stress | DSR | RW p | alpha t vs price mom | alpha vs buy-hold (t) | eligible |
|---|---|---|---|---|---|---|---|---|
| H-COT6R-fx | 2010-12-06 | -0.70% (-1.77%, +0.27%) | -0.87% | 0.017 | 1.000 | -1.14 | -0.72% (-1.16) | no |
| H-COT6R-rates | 2010-12-06 | +1.13% (-0.45%, +2.82%) | +0.87% | 0.352 | 0.718 | 0.82 | +0.96% (0.94) | no |

## 3. Adversarial checks (best grid point, full development sample)

### H-COT6R-fx
- base -0.54%/yr; extra_lag_1w -0.47%; extra_lag_2w -0.43%; cost_x3 -0.71%; cost_x5 -0.88%
- block-shuffle placebo (52-week blocks, 100 draws): p = 0.861; null mean -0.07%, null 95th pct +0.67%
- alpha vs buy-and-hold t = -1.08, beta -0.035
- per market: EUR -0.30%, JPY -1.76%, GBP +0.73%, CHF -1.44%, CAD -1.12%, AUD +0.61%, NZD -0.61%
- leave one out: −EUR -0.58%, −JPY -0.33%, −GBP -0.75%, −CHF -0.39%, −CAD -0.44%, −AUD -0.73%, −NZD -0.55%
- share of active years positive: 0.333; by year: 2010 +0.4, 2011 +1.5, 2012 -1.0, 2013 -0.6, 2014 -5.6, 2015 -3.8, 2016 -1.0, 2017 +1.2, 2018 -1.0, 2019 -4.2, 2020 +4.2, 2021 -2.3, 2022 +3.1, 2023 -1.3, 2024 -4.0

### H-COT7-fx
- base -0.01%/yr; cost_x3 -0.05%; cost_x5 -0.08%
- share of active years positive: 0.565; by year: 2001 +0.1, 2002 -0.7, 2003 -1.9, 2004 +0.5, 2005 -0.5, 2006 -0.5, 2007 +0.0, 2009 -0.1, 2010 +0.2, 2011 +0.3, 2012 -0.5, 2013 -0.0, 2014 -0.1, 2015 +1.0, 2016 -0.2, 2017 +0.4, 2018 +0.5, 2019 +0.1, 2020 +0.1, 2021 +0.6, 2022 -0.3, 2023 +0.1, 2024 +0.7

### H-COT6R-rates
- base +0.94%/yr; extra_lag_1w +0.95%; extra_lag_2w +0.95%; cost_x3 +0.75%; cost_x5 +0.57%
- block-shuffle placebo (52-week blocks, 100 draws): p = 0.099; null mean +0.12%, null 95th pct +0.98%
- alpha vs buy-and-hold t = 0.96, beta 0.068
- per market: UST2 +0.81%, UST5 -0.10%, UST10 +2.95%, USTBOND +0.09%
- leave one out: −UST2 +0.98%, −UST5 +1.28%, −UST10 +0.27%, −USTBOND +1.22%
- share of active years positive: 0.667; by year: 2010 +0.1, 2011 -12.2, 2012 -2.1, 2013 +2.5, 2014 +3.6, 2015 -0.1, 2016 +2.8, 2017 +1.7, 2018 +4.3, 2019 +6.0, 2020 +5.6, 2021 +3.0, 2022 +9.2, 2023 -0.7, 2024 -0.8

## 4. Rank-IC (tie-corrected Spearman, pooled per year, signal vs next-week return)

| hypothesis | mean yearly IC | share of years > 0 |
|---|---|---|
| H-COT1-fx | 0.051 | 0.652 |
| H-COT2-fx | -0.008 | 0.500 |
| H-COT3-fx | 0.034 | 0.667 |
| H-COT4-fx | 0.016 | 0.625 |
| H-COT5-fx | -0.028 | 0.250 |
| H-COT6-fx | -0.011 | 0.529 |
| H-COT1-rates | 0.005 | 0.522 |
| H-COT2-rates | -0.008 | 0.458 |
| H-COT3-rates | 0.012 | 0.458 |
| H-COT4-rates | 0.053 | 0.667 |
| H-COT5-rates | -0.008 | 0.458 |
| H-COT6-rates | -0.000 | 0.412 |
| H-COT1-commodity | 0.049 | 0.571 |
| H-COT2-commodity | -0.005 | 0.458 |
| H-COT3-commodity | 0.012 | 0.583 |
| H-COT4-commodity | 0.033 | 0.583 |
| H-COT5-commodity | -0.024 | 0.417 |

Positive rank-IC with negative mean returns (e.g. COT1-fx) means the contrarian signal is right more often than wrong in rank terms but loses on average: small frequent gains, large losses (skew). Mean returns decide; rank-IC is descriptive only.

## Conclusion

Nothing survives. COT6R-rates is the only result worth monitoring: it is not significant, depends on 2017–2022 and on the 10Y note, and does not beat a block-shuffle placebo at 5%. Next step if pursued: an independent replication on another universe (e.g. TFF equity-index futures with JKP monthly market returns) registered in advance — not a re-tune.
