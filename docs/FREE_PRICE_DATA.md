# Free licensed price data: exhaustive check of 21 Oct 2026 (D-095)

**Question (Tiago, t18u):** is there a completely free source of historical daily prices that we may store, backtest,
derive signals from and analyse with AI? **Answer: yes for US stocks and ETFs from Dec 2016 (IEX HIST), with caveats; no
free source covers pre-2016 US single-stock history with delisted names and dividends.** The cheapest licensed path for
that remains EODHD EOD All-World ($19.99/month) or Sharadar ($39/month); both need Tiago.

Method: full official terms read for each source (evidence with SOURCE URL and ACCESSED time in
`/workspace/research-notes/_evidence_2026-10-20/`, `_evidence_2026-10-21/`, `_evidence_2026-10-21b/`, outside git). Rules:
ambiguous = blocked; public availability is not permission; no paywall/auth/CAPTCHA circumvention; no sign-ups.
Earlier detailed reviews: `research-notes/data_sources_review_2026-10-20.md`, `price_providers_eval_2026-10-21.md`.

## Verdict table

| Source | Cost | Coverage | History | Delisted | Key licence text (URL) | Verdict |
|---|---|---|---|---|---|---|
| **IEX HIST** (TOPS pcap, T+1) | Free, no sign-up | Every symbol traded on IEX: US stocks, ETFs (incl. GLD, TLT, USO, EFA, EEM...) | 2016-12-12 → T-1 (2,493 days) | **Yes** (all symbols that traded then) | IEX Historical Data Terms of Use (https://www.iex.io/legal/hist-data-terms): attribution *if you distribute* ("Data provided for free by IEX..."), no illegal use, "as is", IEX keeps ownership; information "does not reflect trading activity on markets other than IEX, and is intended to provide you with a reference point only". No storage, derivative, backtest or AI restriction. | **PERMITTED** (private research, storage, derived data, AI). Caveat: IEX venue trades only (~2–3 % of volume), close = last IEX regular-session trade, no corporate actions or dividends. Validated: median abs gap vs official close 0.085 % (liquid names 0.040 %) on 78,777 symbol-days (`reports/iex_hist_validation_2026-10-21.json`) |
| **SEC fails-to-deliver** | Free | Securities with a non-zero fail balance that day (sparse); CUSIP + ticker + official previous-day close | 2004 → 2026-09 (half-month files) | Yes | sec.gov: "Information presented on sec.gov is considered public information and may be copied or further distributed ... without the SEC's permission"; FTD page: price = "closing price of the security on the previous day", accuracy not guaranteed | **PERMITTED**. Used to validate IEX and for point-in-time CUSIP↔ticker |
| SEC 13F / N-PORT implied prices (value ÷ shares) | Free | Holdings of institutions/funds | 13F structured data 2013+ (quarterly) | Yes | Same sec.gov statement | **PERMITTED**, not built yet (quarter-end only) |
| SEC XBRL (shares, dividends declared) | Free | Filers | 2009+ | Yes | Same | **PERMITTED** (already in use). No prices |
| **Binance Vision** (data.binance.vision) | Free | Crypto spot klines (BTC, ETH, ...) | 2017-08 → T-1 | n/a | Vision Dataset Terms v1.0 (26 Aug 2026): CC BY-NC-SA 4.0; §4.1 permits "algorithmic historical backtesting for purely personal non-production research"; §4.2 bans "live proprietary trading execution" | **PERMITTED for research, backtests and the paper portfolio only**; real-money crypto signals not cleared |
| **Federal Reserve Board DDP** (H.10 FX + broad dollar indexes, H.15 rates) | Free | 26 USD rates, broad/AFE/EME dollar index; fed funds, Treasury CMT | 1971/2006 → T-1 | n/a | federalreserve.gov policies: "Unless otherwise indicated, information on Board's website is in the public domain and may be copied and distributed without permission. Please cite to the Board" | **PERMITTED** (allowlisted series). DDP "Build Your Package" removed week of 9 Nov 2026; adapter fails loudly if the package URL dies |
| ECB reference rates, US Treasury, EIA spot, CFTC COT, BLS, BIS, Eurostat | Free | FX, rates, energy, positioning, macro | long | n/a | already decided (D-028, D-029, D-041 ...) | **PERMITTED** (in use) |
| Alpaca Market Data (Basic) | Free, **needs an account** | US stocks/ETFs, SIP (all exchanges) historical bars older than 15 min; split/dividend adjustment; symbol-change mapping (`asof`) | 2016 → | Not verified | Terms and Conditions: "use the Services and Content solely for your own personal and non-commercial purposes"; redistribution not allowed (support page); no storage or AI clause found | **Not used (needs Tiago's sign-up)**. Likely permitted for private storage/backtests; AI use silent. Would upgrade IEX last-trade closes to official consolidated closes with dividends |
| Cboe VIX history CSV (cdn.cboe.com) | Free | VIX family | 1990 → | n/a | Cboe Terms (https://www.cboe.com/terms): may not "store ... in an electronic retrieval system ... create a derivative work ... without Cboe's prior written consent" | **BLOCKED** |
| Euronext website data | Free to view | Euronext listings | — | — | Terms of Use: no "download ... compile or create derivative works ... (including ... systematic retrieval to create collections, compilations, databases)" | **BLOCKED** |
| Nasdaq.com / NYSE.com historical pages | Free to view | — | — | — | Terms pages returned 404 to our fetch; nothing verifiable | **BLOCKED** (ambiguous) |
| Deutsche Börse delayed files | Free | Xetra, 15-min delayed | **no history** (files kept to next business day) | — | Personal-use statement not re-verified | Not pursued (forward-only) |
| LBMA gold/silver prices | Free to view | Precious metals | long | — | IBA: any use "in valuation and pricing activities (including ... portfolios)" needs a Usage Licence (USD 8,000+/yr) | **BLOCKED** (gold via the GLD ETF on IEX instead) |
| Stooq | Free | Global EOD | long | ? | Terms page now behind a JavaScript bot challenge; §5.3 redistribution ban; scripted downloads blocked by proof-of-work/captcha | **BLOCKED** (would require challenge circumvention) |
| Yahoo / yfinance | Free | Broad | long | partial | "you may not ... access or collect data ... using any automated means" | **BLOCKED** |
| Google Sheets GOOGLEFINANCE | Free, needs Google account | US mostly | long | ? | Help page: "Historical data cannot be downloaded or accessed via the Sheets API or Apps Script"; "not for trading purposes" | **BLOCKED** (no permitted automated access) |
| Kaggle "Huge Stock Market Dataset" and similar | Free, needs account | US | to 2017 | partial | kaggle.com answered our fetch with a reCAPTCHA; the data is Yahoo-derived, so a CC licence by the uploader cannot cure Yahoo's terms | **BLOCKED** |
| Wikipedia index-constituent tables | Free | Current members + change logs | partial | n/a | CC BY-SA 4.0 (attribution; share-alike on redistribution) | **PERMITTED as metadata** (not prices); not built yet |
| Nasdaq Data Link free sets | Free, needs account | various | — | — | NDL terms effective 1 Nov 2026 §1.4(e): no use in a cloud platform not under the client's exclusive control | **BLOCKED** |
| Polygon/Massive free | needs account | US | 2y | — | Market Data Terms §5(d): no non-display use or derivative works (incl. investment strategy) without licence | **BLOCKED** |
| Financial Modeling Prep free | needs account | US | — | — | §2.2.1 "may not copy or download any content ... except with the prior written approval" | **BLOCKED** |
| Twelve Data free | needs account | global | — | — | §2.2(a) store "solely for Internal Use"; §2.3(g) no storing "beyond permitted timeframes specified in the Documentation" (Documentation is a JS app; timeframe unknown) | **BLOCKED** (ambiguous) |
| Finnhub free | needs account | — | — | — | "not redistribute or share access to data or derived results ... with anyone or any 3rd party" (a hosted AI = third party?) | **BLOCKED** (ambiguous) |
| Marketstack free | needs account, 100 calls/month | — | — | — | terms URL redirects to generic apilayer legal | **BLOCKED** (not assessable; also useless volume) |
| Coinbase (CDP) | needs account | crypto | — | — | CDP terms: may not "collect, cache, aggregate, or store data ... other than for purposes allowed" | **BLOCKED** |
| Kraken public OHLC | Free | crypto | 720 candles/call | — | no data licence found on official pages (only third-party summaries) | **BLOCKED** (ambiguous; Binance covers crypto) |
| FINRA short interest / Reg SHO volume (finra.org files) | Free to view | US short interest (bi-monthly), daily short-sale volume | 1 rolling year online + archive | yes | finra.org Terms of Use (last modified 9 Nov 2023, https://www.finra.org/terms-of-use): may not "develop or create a database of data using the FINRA Website" nor use it "in conjunction with any machine learning ... predictive analytics or other artificial intelligence ... designed to predict trades for or within an individual portfolio". The Query API terms (https://developer.finra.org/specific-terms-equity-data) allow "non-commercial personal or professional use" but need API Access Credentials (an account) | **BLOCKED** for the website files (explicit AI/predictive ban); Query API = Tiago's account decision + re-review of the API Terms of Service first |
| Tiingo | — | — | — | — | Tiago: not to be used | **FORBIDDEN** |
| Alpha Vantage | free key exists | — | — | — | technical tests only (D-031) | **RESTRICTED** |

## What the permitted sources unblock now

| Source | Unblocks | Status |
|---|---|---|
| IEX HIST month-ends 2016-12 → 2026-10 (119 days) | Plan **PX1** (16 pre-registered trials): H-EV1M insider clusters, H-NTM late filings, H-EV3M buybacks, H-EV4M net issuance, H-SURM revenue surprise, H-MOMM, H-REVM | run on 2017-12..2024-09 (`reports/study_PX1_2026-10-21.*`) |
| IEX HIST daily (build on demand; 2–4 min/day with ISA-L) | daily event studies H-ACC, H-10KA, H-LATE, H-DIL-ATM, H-F2R windows; paper-portfolio marks | next |
| IEX ETFs (SPY, QQQ, IWM, EFA, VGK, EEM, TLT, IEF, GLD, USO) | multi-asset trend/allocation tests (2016+, short sample); report v3 prices | in use (report v3) |
| Binance Vision BTC/ETH | crypto trend/momentum tests; paper positions | adapter ready |
| Fed H.10/H.15 | dollar-regime views; rates cross-check | adapter ready |
| SEC FTD | price validation; sparse official closes 2004+ | in use (validation) |

## What stays unsolved for free
- **Pre-Dec-2016 US single-stock history with delisted names** (needed for 20-year tests): no free permitted source.
- **Dividends / total returns and official closes**: IEX gives last IEX trade; dividends are not in IEX. Monthly price returns only.
- **Non-US single stocks**: no free permitted source found.
Cheapest licensed paths (Tiago's decision): EODHD EOD All-World $19.99/month (explicit store/analyse rights; cloud/AI questions drafted) or Sharadar Prices $39/month (US 1998+, delisted, derived research can be kept after cancelling). A free Alpaca account would add official consolidated closes and dividends from 2016 (Tiago's sign-up).
