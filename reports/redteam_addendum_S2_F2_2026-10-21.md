# Red-team addendum — S2 J8 and F2 (2026-10-21)

Generated 2026-10-21T01:34:28+01:00 (Lisbon), code `8bb157f`. **Post hoc, uncounted diagnostics**, written after reading the S2 red-team and F2 results; they can only weaken, not promote, a result.

```
Red-team addendum (written AFTER reading the S2 red-team and F2 results; uncounted diagnostics, disclosed as post hoc).
A1 J8 D1 without hedge costs (gross attribution) — D1 as run subtracted |beta| x cost for 13 hedges incl. reversal
   (100 bp/month), which mechanically drives alpha to large negative values; this shows the attribution alone.
A2 D0 sign correction: net regressors subtract the hedge cost for NEGATIVE betas (correct) and credit it for positive betas.
A3 F2: OLS vs the stronger baseline SRWD (seasonal RW with drift), per year; and excluding 2020-2021 origins (COVID).
A4 F2: excluding fiscal-Q4 origins whose value was derived from FY - 9M.
```

## A1 — J8 alpha vs market + all 12 other themes, no hedge costs (gross attribution)

| cell | alpha/yr | NW t | months |
|---|---|---|---|
| world_ex_us:value | -0.80% | -2.51 | 228 |
| world_ex_us:low_risk | -1.40% | -3.21 | 228 |
| emerging:value | +0.64% | 1.26 | 228 |
| emerging:low_risk | -0.87% | -1.44 | 228 |

## A2 — correction to the red-team docstring (D0)

The D0 note said net regressors let a short quality hedge 'earn its cost back'. That sign is wrong: with beta < 0 the as-run regression already charged the hedge cost (hence identical value rows); the bias runs the other way for positive betas (low_risk, beta ≈ +0.1), where D0 lowers alpha by ≈ 0.2–0.3 %/yr. Numbers in the red-team table are correct; only the wording was wrong.

## A3/A4 — F2 robustness

| comparison | rel MAE | years better | t | p one-sided |
|---|---|---|---|---|
| OLS_vs_SRWD | 0.879 | 12/12 | -5.41 | 0.0001 |
| OLS_vs_SRWD_ex2020_21 | 0.895 | 10/10 | -7.42 | 0.0000 |
| RW_vs_SRW_ex2020_21 | 0.711 | 10/10 | -7.62 | 0.0000 |
| ex-derived-Q4 RW vs SRW | 0.677 | 11/11 | -5.91 | 0.0001 |
| ex-derived-Q4 SRWD vs SRW | 0.696 | 11/11 | -14.04 | 0.0000 |
| ex-derived-Q4 OLS vs SRW | 0.614 | 11/11 | -11.39 | 0.0000 |
| ex-derived-Q4 OLS vs SRWD | 0.882 | 11/11 | -4.70 | 0.0004 |

A4 excluded 23039 firm-quarters whose quarter end exists only as a derived Q4.
