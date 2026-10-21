# Data sources and licences: entry point

The full per-source record lives in **`DATA_SOURCES.md`**. It is not renamed because `agent/daily/bundle.py` references it, and the daily path must stay unchanged until 27 Oct (D-080). The machine-enforced contracts are in `agent/core/contracts.py` (storage / redistribution / AI use, dated changes, D-028). This page is the status summary. Provenance: **[repo]** unless marked otherwise.

## Status per source (21 Oct 2026)

| Status | Sources | Where decided |
|---|---|---|
| **Approved** (in use) | SEC EDGAR (public; cite, no seal), US Treasury par yields + FiscalData (public domain), ECB reference rates (AI use from 20 Oct 20:45), BIS (policy rates; PIT = assumption), Eurostat (allowlisted series), BLS (public domain), CFTC COT + EIA spot (public domain), JKP factors (CC BY-NC 4.0, non-commercial), GDELT **metadata only**, central-bank RSS **metadata only** (BoE personal use only), GLEIF, OpenFIGI | D-002, D-028, D-029, D-033, D-041, D-045, D-048, D-050, D-070; `EXPERIMENT_MATRIX.md` header |
| **Approved 21 Oct (t18u, D-095)** | IEX HIST TOPS (US stocks/ETFs 2016-12→T-1; attribution on redistribution), SEC fails-to-deliver (official prev-day closes), Federal Reserve Board DDP H.10/H.15 (public domain unless indicated), Binance Vision (CC BY-NC-SA 4.0: research/backtests/paper only, no commercial use) | `FREE_PRICE_DATA.md` |
| **Restricted** | Yahoo chart (storage local only; excluded from agent packets unless an override is recorded, D-005), Alpha Vantage (**technical tests only**; key in the platform secret store, D-031, D-038), OECD (per-dataset allowlist, currently empty) | D-005, D-029, D-031 |
| **Blocked** | FRED (terms forbid storage; ADR-0001), Tiingo (**not to be used**), World Bank / IMF (materially uncertain terms), company IR RSS and third-party earnings calendars (D-046), Stooq, FINRA website files (AI/predictive-use ban), Yahoo/GOOGLEFINANCE/Kaggle/NDL/Polygon/FMP/Twelve Data/Finnhub/Coinbase/Kraken/Cboe/Euronext/LBMA (`FREE_PRICE_DATA.md`), **Ken French Data Library, AQR datasets, Shiller data** (see below) | ADR-0001, D-029, D-046, D-050 |
| **Investigated, awaiting answer** | EODHD (final clarification email drafted 21 Oct, not sent; `research-notes/drafts/email_eodhd_final_2026-10-21.txt`), Sharadar (draft), Alpha Vantage storage/AI questions (draft) | `research-notes/price_providers_eval_2026-10-21.md` |
| **Future** (not investigated in depth) | Paid validated equity prices + corporate actions (the key gap D3/B9), options/implied vol, ESEF/EU filings, crypto venue data, broker paper API (XTB demo) | `PROJECT_MASTER_PLAN.md` §6 |

## Academic factor libraries: check of 21 Oct 2026 (~09:35 Lisbon; official pages only; evidence in `/workspace/research-notes/_evidence_2026-10-21/`, not in the repo)

| Source / datasets | What the official pages say | Private use / storage / derivatives / backtests / AI analysis | Verdict |
|---|---|---|---|
| **Ken French Data Library**: FF 3 and 5 factors, momentum, industry portfolios, international/developed factors | Only "Copyright Eugene F. Fama and Kenneth R. French" on the library page; no licence or terms of use on the library, factor-description or contact pages. The data are built from licensed inputs: CRSP and Compustat (US); Ibbotson / ICE BofA (one-month T-bill); MSCI 1975–2006 and Bloomberg 2007+ (international) | Not addressed for any dataset. Academic practice is free citation-based use [inference]; copyright is reserved and upstream licences are unstated | **Blocked (ambiguous).** Needs written confirmation from Prof. French covering private storage of vintages, derived series, backtests, and processing by a third-party AI assistant, plus whether CRSP/MSCI/Bloomberg restrictions pass through. Draft: `research-notes/drafts/email_kenfrench_2026-10-21.txt` (not sent) |
| **AQR datasets** (BAB, QMJ, VME, TSMOM, century of factor premia) | Terms of Use (as of Dec 2023): "You may not reproduce, modify, copy, alter in any way, distribute … or publish any information obtained from this Website without AQR's express prior written consent". The Datasets page has no dataset-specific licence. The xlsx files carry only a Disclosures tab | Storage, derived data and AI processing would need consent | **Blocked.** Needs AQR's express prior written consent, via their contact form, not an email address. Low priority because JKP covers similar factors under CC BY-NC |
| **Shiller data** (ie_data.xls, US home prices) | shillerdata.com: data description and sources only (S&P four-quarter earnings/dividends, Cowles, BLS CPI). No licence or terms. The old Yale URL timed out | Not addressed; S&P-derived earnings make the upstream rights unclear [inference] | **Blocked (ambiguous).** Needs written permission from Prof. Shiller (no contact address found on the page). Not worth asking yet: low marginal value vs. existing data |

## Gaps that need Tiago
- Decide whether to send the EODHD, Sharadar and Ken French questions. They are drafts only.
- Owner policy on open licences: CC BY / public domain sources keep `ai_use = None` until set (D-025).
