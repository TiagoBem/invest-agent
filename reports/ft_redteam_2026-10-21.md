# FT red team (2026-10-21)

Look-ahead: training rows after refit = 0; ridge fit invariant to corrupting all post-refit returns: **True**.

## Random-selection placebo (300 draws, same q; GROSS active IR, cost-free on both sides)

| q | placebo IR p50 | p95 | observed IR (rank pct) |
|---|---|---|---|
| q10 | 0.00 | 0.27 | MOM-q10 0.29 (96%); RIDGE-q10 0.48 (100%); GBM-q10 0.47 (100%) |
| q20 | 0.00 | 0.31 | MOM-q20 0.29 (94%); RIDGE-q20 0.50 (100%); GBM-q20 0.49 (99%) |
| q33 | -0.01 | 0.31 | MOM-q33 0.31 (95%); RIDGE-q33 0.52 (100%); GBM-q33 0.50 (100%) |

## ML minus MOM (net, same q)

| config | Δ/yr | NW t | post-2010 Δ/yr |
|---|---|---|---|
| RIDGE-q10 | +0.29% | 0.21 | -1.31% |
| GBM-q10 | +0.12% | 0.08 | -1.24% |
| RIDGE-q20 | +0.39% | 0.36 | -0.80% |
| GBM-q20 | +0.30% | 0.24 | -0.63% |
| RIDGE-q33 | +0.17% | 0.19 | -0.50% |
| GBM-q33 | +0.05% | 0.05 | -0.70% |

## Break-even cost and consistency

| config | gross active/yr | turnover/mo | break-even bp | net Sharpe | EW Sharpe | 50/50 blend Sharpe | wxUS post-2010 | EM post-2010 |
|---|---|---|---|---|---|---|---|---|
| MOM-q10 | +3.83% | 0.25 | 127 | 0.40 | 0.63 | 0.54 | +2.20% | +3.23% |
| MOM-q20 | +2.85% | 0.21 | 115 | 0.45 | 0.63 | 0.59 | +2.25% | +2.77% |
| MOM-q33 | +2.42% | 0.16 | 126 | 0.51 | 0.63 | 0.64 | +1.62% | +2.01% |
| RIDGE-q10 | +5.75% | 0.71 | 68 | 0.45 | 0.63 | 0.56 | +0.01% | +0.87% |
| RIDGE-q20 | +4.70% | 0.61 | 64 | 0.47 | 0.63 | 0.58 | +0.06% | +1.00% |
| RIDGE-q33 | +3.85% | 0.51 | 63 | 0.51 | 0.63 | 0.61 | -0.14% | +1.00% |
| GBM-q10 | +5.64% | 0.72 | 65 | 0.42 | 0.63 | 0.53 | -0.49% | +1.30% |
| GBM-q20 | +4.69% | 0.63 | 62 | 0.45 | 0.63 | 0.55 | -0.08% | +0.76% |
| GBM-q33 | +3.83% | 0.54 | 59 | 0.46 | 0.63 | 0.56 | -0.10% | +0.72% |

Verdict: the study FAIL stands (pre-registered net gates). Red-team reading: the GROSS ML signal is real in USA (IR ~0.5, beyond the 95th placebo percentile) but ~3x the turnover of MOM eats ~60% of it, it does not survive post-2010 (ML-MOM < 0) and the timed portfolios have a LOWER total Sharpe than plain EW. Any follow-up (turnover-banded ML) is a NEW hypothesis: develop on world ex-US/EM only, then confirm once on the USA 2024-2025 holdout. Details in the JSON.
