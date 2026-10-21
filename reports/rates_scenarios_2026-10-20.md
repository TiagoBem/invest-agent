# Rate scenarios on the official US Treasury par curve (2026-10-19)

Source: U.S. Department of the Treasury, daily par yield curve (snapshot `S:us_treasury_par_yield_2026:0c314f652a544690`, retrieved 2026-10-20T14:45:37Z). Information cutoff of the daily run: 2026-10-20T15:46:21+01:00.

Deterministic bond maths on official data (exact repricing of par bonds; bills approximated). These are **sensitivities, not forecasts**; no view on the direction of rates is expressed.

## Per tenor

| Tenor | Par yield | Mod. duration | DV01 per 100 | 1y carry breakeven (bp) | +100bp | −100bp | bear steepener | bull flattener |
|---|---|---|---|---|---|---|---|---|
| 1Mo | 4.11% | 0.08 | 0.0008 | n/a (bill) | -0.08% | +0.08% | -0.00% | +0.00% |
| 2Mo | 4.17% | 0.17 | 0.0017 | n/a (bill) | -0.17% | +0.17% | -0.00% | +0.00% |
| 3Mo | 4.27% | 0.25 | 0.0025 | n/a (bill) | -0.25% | +0.25% | -0.00% | +0.00% |
| 4Mo | 4.34% | 0.33 | 0.0033 | n/a (bill) | -0.33% | +0.33% | -0.01% | +0.00% |
| 6Mo | 4.37% | 0.49 | 0.0049 | n/a (bill) | -0.49% | +0.49% | -0.01% | +0.00% |
| 1Yr | 4.50% | 0.96 | 0.0096 | n/a (bill) | -0.95% | +0.97% | -0.05% | +0.02% |
| 2Yr | 4.77% | 1.89 | 0.0189 | 253 | -1.86% | +1.91% | -0.19% | +0.06% |
| 3Yr | 4.85% | 2.76 | 0.0276 | 176 | -2.72% | +2.81% | -0.41% | +0.14% |
| 5Yr | 4.94% | 4.38 | 0.0438 | 113 | -4.27% | +4.50% | -1.09% | +0.37% |
| 7Yr | 5.04% | 5.84 | 0.0584 | 86 | -5.64% | +6.04% | -2.02% | +0.68% |
| 10Yr | 5.15% | 7.74 | 0.0774 | 67 | -7.39% | +8.12% | -3.78% | +1.30% |
| 20Yr | 5.53% | 12.01 | 0.1201 | 46 | -11.08% | +13.06% | -5.76% | +4.12% |
| 30Yr | 5.48% | 14.64 | 0.1464 | 37 | -13.15% | +16.41% | -6.93% | +7.74% |

## Model portfolios on generic mandates (labelled models — NOT Tiago's holdings, no personal sizing)

| Model | Yield | Mod. duration | +100bp | −100bp | +50bp | bear steepener | bull flattener |
|---|---|---|---|---|---|---|---|
| Model: cash-like (bills) | 4.32% | 0.37 | -0.37% | +0.37% | -0.18% | -0.01% | +0.00% |
| Model: 1–10y Treasury ladder | 4.84% | 3.55 | -3.44% | +3.66% | -1.75% | -1.10% | +0.38% |
| Model: 2y/30y barbell | 5.12% | 8.26 | -7.51% | +9.16% | -3.94% | -3.56% | +3.90% |
| Model: 10y bullet | 5.15% | 7.74 | -7.39% | +8.12% | -3.78% | -3.78% | +1.30% |

## What this supports and what it does not

- Supports: how much each tenor/model loses or gains under stated instantaneous shocks; how large a parallel rise would offset one year of coupon income (first-order).
- Does not support: any expectation about future yields, relative value vs other assets (no validated prices for equities/credit), FX-hedged returns for a EUR investor (hedging costs not modelled), or personal suitability.
- Assumptions: par bonds, semi-annual coupons, no roll-down, no reinvestment, no costs or taxes; slope scenarios: bear steepener = +50bp × min(T,10)/10; bull flattener = −50bp × min(T,30)/30.
