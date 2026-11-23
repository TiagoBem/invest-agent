# Proposal: stefan-jansen/machine-learning-for-trading as a source of pre-registered hypotheses

Status: **implemented 22–23 Nov 2026 (D-173, owner request t579u)** as plan ML4T-2026-11-22: 12 factors, 24 pre-registered trials,
none supported, no shadow channel (`reports/study_ML4T_2026-11-22.md`). Originally a proposal (22 Nov, t517u). No code, data or
notebook from the repository is imported.

## What it is (checked 22 Nov 2026 on the official repository)

- Repository: <https://github.com/stefan-jansen/machine-learning-for-trading>, default branch `main` = the
  **3rd edition** of *Machine Learning for Trading* (27 chapter folders, nine case studies, last push 22 Nov 2026).
  The 2nd edition lives on the `second-edition` branch; its `24_alpha_factor_library/` holds the notebooks usually
  meant by "alpha factor library": `00_indicator_zoo`, `01_sample_selection`, `02_common_alpha_factors`,
  `03_101_formulaic_alphas` (Kakushadze 2016), `04_factor_evaluation`, `05_alphalens_analysis`.
- 3rd edition equivalents: `08_financial_features/` (price-volume, microstructure, cross-instrument,
  fundamentals/macro/calendar features, feature selection, robustness, event studies), `14_latent_factors/`,
  and the companion libraries `ml4t-engineer` (features, labels, leakage-safe dataset preparation) and
  `ml4t-diagnostic` (feature validation, strategy diagnostics, Deflated Sharpe Ratio).

## Licences (official files only)

| Item | Licence | Source |
|---|---|---|
| Code on `main` (3rd edition) | **MIT**, "Copyright (c) 2024-2026 Stefan Jansen" | `LICENSE` on `main`; GitHub API `spdx_id: MIT` |
| Book text | © 2026 Stefan Jansen, all rights reserved | README "License" section |
| `second-edition` branch | **No LICENSE file** found on the branch (GitHub API reports no licence), so no licence is granted by default for the 2nd-edition alpha-factor notebooks | API listing of the branch root, 22 Nov 2026 |
| `data/equities/market/sp500/daily_bars.parquet` | © AlgoSeek LLC, redistributed with permission for readers of the book; MIT does not cover it | README; `data/README.md#attribution` |
| `ml4t-engineer`, `ml4t-diagnostic` (PyPI 0.2.1) | MIT (PyPI metadata) | pypi.org JSON |
| `alphalens-reloaded` (used by the 2nd-edition evaluation notebook) | Apache-2.0 (PyPI metadata) | pypi.org JSON |

Consequence: factor **definitions** may be re-implemented from the published sources (Kakushadze 2016 formulas,
the book's descriptions) or from MIT code on `main` with the notice kept. Code from `second-edition` is not copied.

## Data the factors need, and our licence position

| Dataset in the repo's data guide | Provider | Our position (`docs/DATA_SOURCES_AND_LICENSES.md`, `FREE_PRICE_DATA.md`) |
|---|---|---|
| ETF universe daily, 2006-2025 | Yahoo Finance | Restricted (local storage only, excluded from agent packets, D-005). Not usable for packets |
| US equities daily 1962-2018 | NASDAQ Data Link (ex-Quandl WIKI) | Blocked (NDL) |
| S&P 500 bars / options, NASDAQ-100 minute, TAQ | AlgoSeek (reader permission) | Not assessed; reader-only permission, not for an automated pipeline without written terms |
| Firm characteristics 1967-2016 | packaged on GitHub | Not assessed; upstream likely CRSP/Compustat-derived, so treat as blocked until checked |
| CME futures | Databento (paid) | Out of scope (free tier only) |
| FF factors / AQR factors | Ken French / AQR | Blocked (21 Oct check) |
| FRED macro | FRED | Blocked (ADR-0001) |
| FX pairs | OANDA (API key) | Not assessed |
| SEC XBRL / 10-K / 10-Q / 8-K / 13F / Form 4 | SEC EDGAR | Approved (already used) |
| IEX DEEP/TOPS | IEX public | Approved (D-095), but the HIST index has returned HTTP 403 since about 10 Nov 2026 (cache ends 2026-11-09) |
| CFTC CoT | CFTC public | Approved (already used) |
| Polymarket / Kalshi | public APIs | Polymarket approved (D-120); Kalshi not assessed |

So the factor ideas are free to use, but almost none of the repository's own datasets are. Any hypothesis must run
on data we already hold under an approved licence: IEX HIST daily bars, SEC EDGAR fundamentals, US Treasury, ECB,
NY Fed, CFTC, Polymarket.

## Proposed use (when operations are stable)

1. **Catalogue, not import.** Extract a short list (target ≤ 12) of factor definitions computable from approved data:
   price-volume (momentum, short-term reversal, volatility, Amihud illiquidity, volume shocks) from IEX HIST daily
   bars; accruals, earnings yield, asset growth, gross profitability from SEC companyfacts with filing-date PIT; a
   handful of Kakushadze formulaic alphas that need only OHLCV.
2. **Pre-register each as a hypothesis** in `studies/hypotheses/registry.jsonl` via the factory (`HypothesisSpec`:
   universe, horizon, benchmark incl. naive EW, cost estimate, PIT basis, parameter grid) before any result,
   with the multiple-testing count including every factor tried (K3, K4).
3. **Evaluate with our gates**, not the notebooks': walk-forward, placebo/falsification (K13), Romano-Wolf + DSR,
   and for live use only out-of-sample Brier/BSS improvement on a scoreable question (D-148/D-151 promotion rule:
   promote only if BSS > 0 out of sample). `ml4t-diagnostic` (MIT) may be compared against our DSR implementation
   as a cross-check; it is not a gate.
4. **Feed the DAC only after promotion**: a promoted factor becomes a labelled channel in the packet like the
   D-149 ML channels; unpromoted factors never reach agent packets.

## Cost and risk

- Effort: about one working session for the catalogue and pre-registration; evaluation is batch compute on the box.
- Main risk is data, not code: equity cross-sections need a longer clean daily history than the IEX HIST cache gives
  (dense only from 31 Jul 2026, month-end before), and the HIST index is currently unreachable.
- Overfitting risk is high for formulaic alphas (designed on other data, other periods); the pre-registered trial
  count is what keeps this honest.

## Decision needed

Whether to schedule step 1-2 after this week's operations are stable. No data request or external contact is needed
for the MIT code or for factors computed on already approved data.
