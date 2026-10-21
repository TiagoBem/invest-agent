# Opportunities research note — what can be evaluated today (2026-10-20)

Generated 2026-10-20T21:13:01+01:00 (Lisbon). Standalone study; not part of the daily routine; deterministic (no LLM).
**This is not advice.** It contains no buy/sell/hold views, no price targets and no position sizes. Model mandates are generic and labelled; nothing is personalised (portfolio data is not connected). No price is invented: the system has no validated equity/ETF/bond price source, so no valuation or expected return is computed.

## 1. Inputs (pinned snapshots)

- treasury: `S:us_treasury_par_yield_2026:0c314f652a544690`
- ecb_fx: `S:ecb_eurofxref_hist90d:357924d11b1adc81`
- macro: BIS:CBPOL:D:CH `S:bis_cbpol_d:6f6a9e445814ec17`, BIS:CBPOL:D:GB `S:bis_cbpol_d:6f6a9e445814ec17`, BIS:CBPOL:D:JP `S:bis_cbpol_d:6f6a9e445814ec17`, BIS:CBPOL:D:US `S:bis_cbpol_d:6f6a9e445814ec17`, BIS:CBPOL:D:XM `S:bis_cbpol_d:6f6a9e445814ec17`, EUROSTAT:HICP:EA:TOTAL:RCH_A `S:eurostat_hicp_ea_total_rch_a:5ccce9a562fd2e62`, EUROSTAT:UNE:EA21:SA:PC_ACT `S:eurostat_une_ea21_sa_pc_act:469d8fae5a881ca1`, EUROSTAT:UNE:EU27_2020:SA:PC_ACT `S:eurostat_une_eu27_2020_sa_pc_act:4d98c4af7802761f`

## 2. What can be evaluated

### Rates (US Treasury par curve, CC0)
Curve date 2026-10-19. Scenario price changes are exact par-bond repricings for instantaneous shocks (not forecasts).

| tenor | yield | mod. duration | +100bp | −100bp | 1y carry breakeven (bp) |
|---|---|---|---|---|---|
| 3Mo | 4.27% | 0.25 | -0.25% | +0.25% | n/a |
| 2Yr | 4.77% | 1.89 | -1.86% | +1.91% | 253 |
| 5Yr | 4.94% | 4.38 | -4.27% | +4.50% | 113 |
| 10Yr | 5.15% | 7.74 | -7.39% | +8.12% | 67 |
| 30Yr | 5.48% | 14.64 | -13.15% | +16.41% | 37 |

| model mandate (generic, labelled) | yield | duration | +100bp | bear steepener | bull flattener |
|---|---|---|---|---|---|
| Model: cash-like (bills) | 4.32% | 0.37 | -0.37% | -0.01% | +0.00% |
| Model: 1–10y Treasury ladder | 4.84% | 3.55 | -3.44% | -1.10% | +0.38% |
| Model: 2y/30y barbell | 5.12% | 8.26 | -7.51% | -3.56% | +3.90% |
| Model: 10y bullet | 5.15% | 7.74 | -7.39% | -3.78% | +1.30% |

### Policy rates, inflation, labour (BIS, Eurostat — terms cleared per series)

| series | latest | period | vintage bound |
|---|---|---|---|
| BIS:CBPOL:D:CH | 0.000 percent_pa | 2026-10-13 | 2026-10-20T19:59 |
| BIS:CBPOL:D:GB | 3.750 percent_pa | 2026-10-12 | 2026-10-20T19:59 |
| BIS:CBPOL:D:JP | 1.250 percent_pa | 2026-10-13 | 2026-10-20T19:59 |
| BIS:CBPOL:D:US | 3.875 percent_pa | 2026-10-13 | 2026-10-20T19:59 |
| BIS:CBPOL:D:XM | 2.500 percent_pa | 2026-10-13 | 2026-10-20T19:59 |
| EUROSTAT:HICP:EA:TOTAL:RCH_A | 3.800 percent_yoy | 2026-09-01 | 2026-10-16T23:00 |
| EUROSTAT:UNE:EA21:SA:PC_ACT | 6.400 percent | 2026-08-01 | 2026-10-16T23:00 |
| EUROSTAT:UNE:EU27_2020:SA:PC_ACT | 6.100 percent | 2026-08-01 | 2026-10-16T23:00 |

- derived `ea_expost_real_policy_rate` = -1.300 pp — BIS euro-area policy rate (deposit facility) − Eurostat HICP annual rate (latest month) (ex-post (backward-looking inflation); different dates: policy rate daily, HICP monthly)
- derived `us_3Mo_minus_policy` = +0.395 pp — Treasury 3Mo par yield − BIS US policy rate (mid-point of target range)
- derived `us_2Yr_minus_policy` = +0.895 pp — Treasury 2Yr par yield − BIS US policy rate (mid-point of target range)
- derived `us_10Yr_minus_policy` = +1.275 pp — Treasury 10Yr par yield − BIS US policy rate (mid-point of target range)

### FX (ECB reference rates, information only)
Latest 2026-10-20; window change since 2026-07-23 (quote per EUR; + = euro stronger): EUR/USD 1.1215 (-1.55%), EUR/GBP 0.8403 (-1.51%), EUR/JPY 177.3400 (-4.77%), EUR/CHF 0.9237 (-0.62%)

Real-data multi-currency check (point in time, through the simulator): a EUR investor in a USD 3-month bill accrual index 2026-07-27→2026-10-19 (58 trading days): local (USD) +0.944%, currency +1.461% (EURUSD 1.1389→1.1225), in EUR +2.419%. realised, backward-looking, point in time (Treasury + ECB vintages); model accrual index, not a tradable price; no costs, no hedging.

### Equity fundamentals screen (SEC EDGAR, from the daily run's pinned bundle; read-only)
As of 2026-10-20: 17 companies ranked by a direction-aware percentile composite of fundamentals; 8 excluded for missing metrics. Top of the ranking (reported fundamentals only; a rank says nothing about price, valuation or future returns):
  1. GENERAL MOTORS COMPANY (composite 0.702)
  2. Meta Platforms, Inc. (composite 0.685)
  3. Alphabet Inc. (composite 0.594)
  4. Apple Inc. (composite 0.585)
  5. McKESSON CORPORATION (composite 0.574)
  6. UnitedHealth Group Incorporated (composite 0.559)
  7. Cencora, Inc. (composite 0.539)
  8. MICROSOFT CORPORATION (composite 0.539)

## 3. What is missing

- Validated market prices for equities, ETFs and bonds (Yahoo/Stooq/Nasdaq blocked; Alpha Vantage storage/AI/backtests blocked) → no valuation multiples, no expected returns, no equity backtests.
- US inflation and labour data (FRED excluded; BLS not yet cleared) → no US real-rate estimate.
- Market-implied policy paths (futures/OIS) and euro-area government yield curves → no 'priced-in' comparison.
- Article content for news (GDELT is metadata only) and any event database → geopolitical effects not measurable.
- Portfolio holdings, constraints, tax situation (not connected; personalisation blocked).
- Forecast track record: pre-registered experiments are open; the retrospective direction study found no skill.

## 4. Conclusions that are possible — and not

Possible (measured, descriptive):
- The shape of the US par curve today and the exact sensitivity of model mandates to stated rate shocks.
- Where policy rates and the latest inflation/unemployment prints stand, and simple ex-post spreads between them.
- How much of a EUR investor's recent USD-bill return came from the currency versus the yield (realised).
- Which screened companies rank higher on reported fundamentals relative to each other.

Not possible with current data:
- Whether any asset is cheap or expensive, or any expected return (no validated prices).
- Which rate scenario is more likely (no validated forecasting skill; no market-implied paths).
- Whether a company's fundamental rank predicts returns (no price history to test it).
- Anything about Tiago's own portfolio or suitability.

Candidate questions to evaluate once data exists (not recommendations): rate sensitivity versus carry for the model mandates under pre-registered scenarios; FX-hedged versus unhedged USD exposure for a EUR base; whether fundamental-screen rank relates to subsequent returns (needs a licensed price history).
