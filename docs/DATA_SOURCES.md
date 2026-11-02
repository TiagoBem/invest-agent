# Data sources: legality and coverage per asset class (2026-10-19, Europe/Lisbon)

The machine-readable source of truth is `agent/core/contracts.py`. This page explains it. Permissions are tri-state: ✅ the terms were read and permit it; ❌ the terms were read and forbid it; ❓ not read or not addressed (treated as **not permitted** unless an explicit override reason is recorded). This is an informal reading, **not legal advice**.

## Source contracts
| source_id | Source | Terms | Storage | Redistribution | AI use | Tested from the box | Adapter |
|---|---|---|---|---|---|---|---|
| `sec_edgar` | SEC EDGAR companyfacts / submissions / frames / tickers | read | ✅ | ✅ | ✅ | ✅ 200 OK, real AAPL run | `agent/sources.py`, `agent/facts.py` |
| `us_treasury` | US Treasury daily par yield curve CSV | read (data.gov: CC0) | ✅ | ✅ | ✅ | ✅ 200 OK; 2026 file 199 rows × 14 tenors; 10y 5.09 on 2026-10-16 | `agent/adapters/treasury.py` |
| `ecb_eurofxref` | ECB euro reference rates (daily / 90d / hist XML) | partially read: "reproduction permitted provided the source is acknowledged"; information-only rates | ✅ | ✅ (attribution) | ❓ | ✅ 200 OK; 90d file 64 days × 29 currencies (1,856 values); EURUSD 1.1225 on 2026-10-19 | `agent/adapters/ecb_fx.py` |
| `filings_xbrl_org` | filings.xbrl.org ESEF/UKSEF index | read: "no restrictions … at present" | ✅ | ✅ | ✅ | ✅ API 200 (PT filings listed, earlier session) | none yet |
| `fred` | FRED | read | ❌ | ❌ | ❌ | was 200 OK; **no longer fetched** (ADR-0001) | legacy parser for v1 reproduction only |
| `yahoo_chart` | Yahoo chart endpoint (unofficial) | not read | ❓ (override recorded) | ❌ (conservative) | ❓ | ✅ 200 OK; flagged `unvalidated_source` | `agent/sources.py` |
| `stooq` | Stooq CSV | not read | ❓ | ❌ | ❓ | ❌ JavaScript bot challenge (not circumvented) | n/a |
| `nasdaq` | api.nasdaq.com | not read | ❓ | ❌ | ❓ | ❌ timeout with an honest User-Agent | n/a |
| `kraken_public` | Kraken public REST market data | not read (no data licence found by search) | ❓ | ❓ | ❓ | not fetched | none |
| `synthetic` | generated in tests | n/a | ✅ | ✅ | ✅ | ✅ | tests |

Other candidates, not contracted:
- Fed Board H.15 (200 OK earlier; terms not read; the 10y value differed from FRED on one date, not investigated).
- Eurostat (200 OK; terms not read).
- Alpha Vantage, FMP (need a sign-up key: not done).
- OpenBB (an aggregator; licence metadata unclear).
- Danelfin (commercial).

## Coverage per asset class
| Asset class | Prices / levels | Fundamentals / reference | Licence-cleared today? | Status |
|---|---|---|---|---|
| Equity (US) | Yahoo only (unvalidated, not redistributable) | SEC XBRL (✅) | fundamentals yes, prices **no** | Pipeline works (AAPL example); price validation is the main blocker |
| Equity (EU) | none | ESEF via filings.xbrl.org (✅ terms; IFRS mapping untested; DE/IE coverage gaps) | partially | Exploratory, no adapter |
| ETF | Yahoo only | no holdings/NAV source | no | Model only |
| Index | Yahoo only (index levels are usually licensed by the index provider) | none | no | Model only |
| Government bonds | none (no free bond price/total-return source found) | US Treasury par curve (✅) as rates | rates yes | Rate series adapter. Treasury par-curve points are series, not tradable instruments |
| Corporate bonds | none found | SEC issuer filings only | no | Model only |
| FX | ECB reference rates (information-only, EUR base, ~16:00 CET) | n/a | yes | Adapter + derived crosses (labelled derived) |
| Commodities | none with verified terms | n/a | no | Model only |
| Crypto | Kraken public API identified; terms not read | n/a | no | Model only. Reading the Kraken terms is the next step before any adapter |
| Cash | US T-bill points from the Treasury curve (proxy) | n/a | yes (rates) | Usable as a cash-rate proxy in backtests (not wired yet) |

## Time semantics per adapter
- **Treasury.** Observation time: row date 17:00 New York. Publication time: next midnight New York (conservative; Treasury does not timestamp rows).
- **ECB.** Observation time: 14:15 CET/CEST. Publication time: 16:00 CET/CEST. The ECB may republish a rate until the next business day; vintages are not tracked yet.
- **SEC.** Observation time: the fact's period end. Publication time: the filing's `filed` date (day precision).

## Gaps that block rigorous evaluation
1. There is no validated, redistributable free price source for equities, ETFs or indices. This blocks scoring of price forecasts and any real backtest.
2. There is no free bond price or total-return data.
3. Macro data has no vintages: Treasury rows can be revised silently, and this is not detected (snapshots would show it).

## Source-terms investigation (2026-10-20, Europe/Lisbon; read-only, no sign-ups)

Method: read the provider's terms page (WebFetch) or, where the page timed out, the provider's own text quoted by
search results (marked *partially read*). Reachability tested with one unauthenticated GET per public endpoint
(honest User-Agent, ≥0.5 s spacing). Nothing was integrated; contracts were added to `agent/core/contracts.py` so
the licence gate knows them. "AI use not addressed" → tri-state `None` → refused for agents unless Tiago sets a policy.

| Source | Terms (URL) | Storage | Redistribution | AI use | Account? | Reachable 2026-10-20 |
|---|---|---|---|---|---|---|
| SEC EDGAR full-text search (efts) | https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data | yes (US gov) | yes | yes | no | yes, HTTP 200 |
| GDELT DOC 2.0 / events | https://www.gdeltproject.org/about.html | yes | yes | **yes** (GDELT metadata only, not article text) | no | yes (HTTP 429 = rate limit: one request per five seconds) |
| ECB data portal (data-api) | https://www.ecb.europa.eu/home/disclaimer/html/index.en.html | yes (reproduction with source) | yes | not addressed | no | **timed out twice** (eurofxref XML still OK) |
| Eurostat API | https://ec.europa.eu/eurostat/web/main/about-us/policies/copyright | yes | yes (exceptions: non-EU data etc.) | not addressed | no | yes, HTTP 200 |
| World Bank Indicators | https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets | yes (CC BY 4.0) | yes | not addressed (CC BY permits any use) | no | yes, HTTP 200 |
| IMF data portal | https://www.imf.org/en/about/copyright-and-terms | yes | yes | not addressed | new API may need sign-in | not tested |
| OECD SDMX | https://www.oecd.org/en/about/terms-conditions.html | yes | yes | not addressed | no | host yes (my query 404 NoRecordsFound) |
| BIS stats API | https://data.bis.org/help/legal | yes | yes (no charging) | not addressed | no | yes, HTTP 200 |
| Kraken public REST (crypto) | https://docs.kraken.com/exchange/guides/general/historical-data | not stated | not stated | not stated | no | yes, HTTP 200 |
| CoinGecko keyless | https://www.coingecko.com/en/api_terms | **no** (paid plans only) | no | not addressed | no | yes, HTTP 200 |
| Alpha Vantage | https://www.alphavantage.co/terms_of_service/ | not addressed | no (personal licence) | not addressed | **free key = sign-up** | demo key only (HTTP 200) |
| FRED | https://fred.stlouisfed.org/legal/ | **no** | no | **no** | — | not used |

Free official **price** sources: none found that is free, needs no account, AND clearly allows storage + AI use for
equities/ETFs. Exchanges and central banks publish rates/FX (Treasury, ECB, BIS policy rates), not equity prices.

### Recommendation for Tiago's price-source decision

1. **Preferred, €0, needs your sign-up:** Alpha Vantage free key for end-of-day equity/ETF prices. Its licence
   covers private, individual investment research. Storage and AI use are not addressed, so this needs your
   recorded acceptance (`--allow-ai-use alpha_vantage=<reason>` + storage override). Never redistribute: publication
   already excludes data. Limit ~25 requests/day → about 25 tickers/day, enough for the daily top-N screen.
   It becomes "validated" only after a cross-check suite passes: second source, SEC split/dividend dates, stale-day
   detection, over N trading days.
2. **Alternative:** a paid, licensed EOD vendor with explicit storage/AI terms. Costs money, so you decide; not evaluated.
3. **Crypto only:** Kraken public OHLC (no account). Terms are silent, so it needs your override or a written answer from Kraken.
4. **Policy decision that unlocks a lot at €0:** treat explicit open licences (public domain / CC BY 4.0 / "reuse for
   any purpose with attribution": Eurostat, World Bank, OECD, BIS, IMF, ECB) as allowing AI use for personal
   research. Today ECB FX is shown only in the deterministic report section because of this gate.
5. **News:** GDELT is the only candidate whose own terms clearly allow AI use. It is suitable as a discovery and
   corroboration index (titles, URLs, timestamps), NOT as article text. Integration is the next step after your go-ahead.

## Per-source / per-series decisions under owner decision 2 (2026-10-20 ~20:40 Lisbon)

Rule: integrate only after verifying the terms for that source AND series; licence incompatible or authorisation
materially uncertain → not used. The full record (licence, attribution, origin, publication date, observation
date, revisions/vintages, permitted use incl. AI, storage policy, series scope) is `terms_detail` in
`agent/core/contracts.py`. Permission changes are dated (`changes`), so replays use the terms valid at their cutoff.

| Source | Terms read | Storage | AI use | Decision | Basis (quoted/paraphrased) |
|---|---|---|---|---|---|
| ECB reference rates (`ecb_eurofxref`) | ESCB reuse policy (ecb.europa.eu usage_policy) | yes | **yes from 2026-10-20T20:45 Lisbon** | ALLOWED (in daily) | "may be reused free of charge on the condition that the source is quoted … and … not modified", "irrespective of any subsequent commercial or non-commercial use"; not third-party data |
| Eurostat | Eurostat copyright notice (via search index; direct fetch timed out) | yes | yes | ALLOWED per series (EU/EFTA/candidate, Eurostat-owned); adapter `agent/adapters/eurostat.py` (allowlist: HICP EA prc_hicp_minr, unemployment EA21/EU27 une_rt_m), real fetch 20 Oct into studies/, not in daily | reuse for commercial or non-commercial purposes authorised with source acknowledged and changes stated (Decision 2011/833/EU) |
| BIS | data.bis.org/help/legal (via search index) | yes | yes | ALLOWED; adapter `agent/adapters/bis.py` (WS_CBPOL daily US/XM/GB/JP/CH), real fetch 20 Oct into studies/, not in daily | "The use of the statistics is unrestricted, provided that" BIS cited, no implied endorsement, no extra charge, not advice |
| OECD | oecd.org Terms & Conditions s.3 Data (fetched) | yes | conditional | CONDITIONAL: per-dataset allowlist (empty) | "for any purpose, even for commercial use" except datasets with specific terms or third-party ownership — must be checked per dataset |
| World Bank | datasets-terms URL now resolves to general WBG T&C (amended 2025-07-25); WDI catalog page shows no licence | no | no | BLOCKED (materially uncertain) | general materials: non-commercial, no derivative works, unless dataset-specific terms apply |
| IMF | Copyright and Usage (effective 2024-10-11; via search index, direct fetch HTTP 403) | no | no | BLOCKED (materially uncertain) | Data terms allow reuse with attribution, but "Copying or downloading IMF Content in any systematic way" needs written permission |
| US Treasury | data.gov CC0 | yes | yes | ALLOWED (in daily) | unchanged |
| FRED | FRED terms | no | no | EXCLUDED (owner) | storage/AI use forbidden |
| GDELT DOC 2.0 | gdeltproject.org/about | metadata yes | metadata yes | ALLOWED, metadata only (owner decision 1); adapter + CLI built, NOT wired into the daily run during the 21–27 Oct test | "unlimited and unrestricted use … without fee"; linked articles are publisher copyright and are never fetched |

## Alpha Vantage (owner decision 3: candidate) — findings 2026-10-20

Terms of Service (re-read 20 Oct): licence for "personal, non-commercial use"; use is commercial if it goes "beyond
investment analysis, research, testing, monitoring, and any other activities that are private and individual in
nature"; licence non-sublicensable and revocable; Economic Indicator/Commodity APIs are FRED-based and bound by the
FRED terms. The terms **do not address** local storage/caching of responses, use as input to AI models, or
historical evaluation/backtesting. Status: adapter built (`agent/adapters/alpha_vantage.py`; env key only,
redaction, 15 s spacing, 25/day quota counter, staleness, cross-validation); **storage, AI use and backtests
BLOCKED** pending a written answer. Draft query for Tiago to send from his own address (NOT sent):

> To: support@alphavantage.co
> Subject: Free-tier terms: local storage and private research use of daily price data
>
> Hello,
>
> I use a free Alpha Vantage API key as a private individual for personal, non-commercial investment research
> (no redistribution, no third-party access, no affiliation with any financial firm). Could you confirm whether
> the following uses of TIME_SERIES_DAILY / TIME_SERIES_DAILY_ADJUSTED data are permitted under your Terms of
> Service?
>
> 1. Storing the responses locally (on my own private server) for as long as I keep using the service, to keep a
>    reproducible record of what data my analysis used.
> 2. Using the stored series to evaluate my own past forecasts and to run private historical backtests.
> 3. Passing the data to an AI model that I run or use privately, to help me analyse it (outputs remain private).
> 4. Whether there is any attribution you require, and whether the data must be deleted if I stop using the service.
>
> Thank you,
> Tiago Bem

### Alpha Vantage free-tier limits (official pages, accessed 2026-10-20 ~21:36 and ~22:00 Lisbon)
- https://www.alphavantage.co/support/ : "free stock API service covering the majority of our datasets for 25 API
  requests per day"; realtime / 15-min delayed US data premium-only.
- https://www.alphavantage.co/documentation/ : `TIME_SERIES_DAILY` `outputsize=compact` = latest 100 data points
  (free); `full` history and `TIME_SERIES_DAILY_ADJUSTED` are premium. https://www.alphavantage.co/premium/ : paid tiers.
- Real check 20 Oct 21:38 Lisbon (`reports/av_check_20261020T203835Z.json`): HTTP 200, 212 ms, 100 unadjusted bars
  IBM 2026-05-29..2026-10-20, schema ok, body not persisted. Key home: platform secret store (D-038).
- Consequence: even if storage were allowed, the free tier cannot provide the ≥10-year adjusted history an equity
  backtest needs → equity hypotheses stay `blocked`.

## Source comparison for prices / corporate actions / macro (2026-10-20 ~22:00 Lisbon; official pages only, no sign-ups)

"Free tier" facts are from the providers' own pricing/terms pages read today. Where only the pricing page was read,
storage / AI-use terms are **not verified** and the source stays unusable for agents (licence gate refuses).

| Source | Official page(s) read | Free tier (as stated) | Account | Licence signal | Fit for our equity backtests |
|---|---|---|---|---|---|
| Tiingo | https://www.tiingo.com/about/pricing | Starter $0: 30+ yrs EOD history, 500 unique symbols/month, 50 req/h, 1000 req/day, 1 GB/month | sign-up | "Internal use only": "only for your own personal use and you may not display or share the data" (ToS not read) | Best free candidate on depth; needs sign-up + ToS read on storage/AI → owner decision |
| Twelve Data | https://twelvedata.com/pricing | Basic free: 8 credits/min, 800/day, "internal non-display usage"; EOD global equities only from paid Grow | sign-up | non-display only (ToS not read) | Weak (US only, non-display) |
| Finnhub | https://finnhub.io/pricing | Free: 60 calls/min, US; "Personal Use. Terms apply"; OHLC history listed for paid tier | sign-up | personal use (ToS not read) | Weak (history unclear on free) |
| EODHD | https://eodhd.com/pricing | Free: 20 calls/day, **1 year** EOD history; dividends & splits included; paid from €19.99/mo for 30+ yrs | sign-up | ToS not read | No (1 year) unless paid |
| Polygon → Massive | https://massive.com/pricing (polygon.io redirects) | Stocks Basic: 5 API calls/min, 2 years history, EOD, corporate actions available | sign-up | ToS not read | No (2 years) |
| Nasdaq Data Link | https://help.data.nasdaq.com/article/730-how-much-does-api-usage-cost ; usage limits article 592 ; Data License T&C effective 2026-11-01 (PDF linked from Nasdaq) | free feeds; anonymous 20 calls/10 min, 50/day; free login 50k/day | optional | T&C: internal business use; **prohibits use in any SaaS/cloud platform "not under the Client's exclusive ownership and control"** | **Blocked** for this box (shared cloud agent platform) |
| Euronext | https://www.euronext.com/en/data | Market data sold via data agreements (data-solutions contact listed on the page); Live Markets site for quotes | contract | commercial licence | No free historical feed |
| ESMA | https://www.esma.europa.eu/legal-notice | Registers (FIRDS reference data, etc.) reproducible with source acknowledgment | no | reproduction authorised with attribution/disclaimers | Reference data only (ISIN/instrument), no prices |
| SEC XBRL dividends / splits | data.sec.gov companyfacts (already licensed, `sec_edgar`) | `CommonStockDividendsPerShareDeclared` (AAPL: 306 facts, last period 2026-06-27, filed 2026-07-31), `StockholdersEquityNoteStockSplitConversionRatio1` (AAPL: 7 facts, 4:1 in 2020) | no | US gov public | Corporate-action **cross-check** source (filed dates give PIT), not a price source |
| BLS | https://www.bls.gov/bls/linksite.htm ; https://www.bls.gov/developers/api_faqs.htm | v1 unregistered: 25 queries/day, 25 series/query, 10 years/query; v2 needs registration | no (v1) | **public domain** (cite BLS) | Macro (CPI, payrolls, unemployment) — adapter added (D-041) |

Conclusion: no free, no-sign-up, storage-and-AI-cleared source of ≥10-year adjusted equity prices was found. The
most informative next step for equities is an owner decision on Tiingo (free account, then read its ToS on storage/AI;
history depth fits). Nasdaq Data Link is excluded by its new cloud-platform clause.

## Web collection sources (2026-10-21 ~01:00–02:00 Lisbon; `agent/collectors/`, opt-in; details in `docs/WEB_COLLECTION.md`)

| Source | Licence basis (quoted in `agent/collectors/policy.py`) | Stored | Status |
|---|---|---|---|
| SEC EDGAR 8-K Item 2.02 + EX-99.1 | sec.gov "public information … may be copied or further distributed"; ≤10 requests/s with a declared UA | full (metadata, timestamps, headline, guidance sentences, exhibit hash) | **validated with real data** (6 filings, AAPL/MSFT/TSLA) |
| ECB press RSS | ECB disclaimer: free use, cite the ECB, reproduce accurately | metadata only | **validated with real data** (15 items) |
| Federal Reserve Board press RSS | public domain unless indicated; cite the Board | metadata only | **validated with real data** (20 items) |
| Bank of England news RSS | download/display "for personal use … for non-commercial purposes" | metadata only (AI use unclear) | **validated with real data** (50 items) |
| BLS release schedule (iCalendar) | public domain; bots must declare themselves (contact UA) | full | **validated with real data** (313 events) |
| Eurostat release calendar (iCalendar) | reuse authorised with source acknowledged | full | **implemented; live fetch blocked** (robots.txt redirects to an outage page, so the gate fails closed) |
| Company IR RSS | no usage terms stated on the IR RSS pages | — | **gated (unclear)**; use SEC EX-99.1 instead |

Finding: the SEC submissions JSON `acceptanceDateTime` is not a UTC instant. Use the filing-index "Accepted" time (America/New_York); see WEB_COLLECTION.md.

Price-provider evaluation (EODHD in detail, plus Sharadar, Norgate and others; demo-key data-quality sample; drafts of clarification emails) is in `/workspace/research-notes/price_providers_eval_2026-10-21.md` (outside the repo). **No provider was subscribed; D3 remains blocked on the owner decision.**

## CFTC Commitments of Traders and EIA spot prices (2026-10-21, t13u)

| Source | Licence evidence | Use | Store |
|---|---|---|---|
| CFTC COT (Legacy futures-only + combined, Disaggregated, TFF; `https://www.cftc.gov/files/dea/history/`) | cftc.gov Web Policy: "Government information at the CFTC website is in the public domain"; acknowledgement requested ("Source: CFTC Commitments of Traders") — copy in `/workspace/data-cache/cftc/evidence/` | storage, research, backtest, AI use | `/workspace/data-cache/cftc/raw/2026-10-21/` (66 zips, sha256 in `manifest.jsonl`), parsed `..._r2` |
| EIA spot prices (WTI RWTC, Henry Hub RNGWHHD; eia.gov `pet/hist` and `dnav/ng/hist` pages) | EIA copyright & reuse: "U.S. government publications are in the public domain"; acknowledge EIA with date — copy in evidence | price proxy for COT commodity tests (spot, no roll) | `/workspace/data-cache/cftc/prices/eia/2026-10-21/` (SHA256SUMS) |
| Treasury par yields → synthetic par bonds | public domain (existing contract) | **YIELD-CHANGE PROXY** for Treasury futures, clearly labelled | existing snapshots |
| ECB FX + BIS policy rates | existing contracts (D-028, D-033) | FX futures proxy incl. carry | existing |

Not used: FRED, Yahoo, Stooq, Tiingo, Alpha Vantage (storage/backtest). Equity-index futures prices: no legal weekly series → not tested.

**Update 2 Nov 2026 (D-133).** Polymarket public search is a derived policy-odds proxy in the daily packet (`polymarket`: storage of derived weights, no redistribution of the raw payload). CFTC TFF is read from the public SODA dataset gpe5-46if under the existing `cftc_cot` contract. Neither is Yahoo, Stooq, FRED, or CME FedWatch. IEX HIST daily bars remain the stored equity path; the morning run builds only the missing days after the last cached session and does not keep the pcap.

**Update 1 Nov 2026 (D-130).** The session-replay Time Machine takes 5-minute sessions the caller already holds in memory. It does not call Yahoo or Stooq. It does not write Alpaca IEX bars (D-102). IEX HIST daily bars (D-095) are a legal stored price path and are not a substitute for those 5-minute sessions; a short pool returns a degraded result with no odds.

FiscalData `auctions_query` (US Treasury, public domain; contract `fiscaldata`): fetched 21 Oct ~01:50 Lisbon, auction dates 2008-01..2023-12 only, 2 pages, sha256 in `/workspace/data-cache/fiscaldata/auctions/2026-10-21/SHA256SUMS` and `reports/data_vintages/fiscaldata_auctions_2026-10-21.json`.

SEC EDGAR full-index `master.gz` (public SEC data; fair-access policy: declared User-Agent with contact from env, ≤ 10 req/s — used 1 req / 2 s): 2009Q1–2023Q4 fetched 21 Oct ~01:53 Lisbon, 60 files, sha256 in `/workspace/data-cache/sec/full-index/manifest.jsonl` and `reports/data_vintages/edgar_full_index_2026-10-21.json`.

## SEC / EDGAR — reuse and attribution for publishing derived results (checked 21 Oct 2026 ~02:00 Lisbon, read-only)

Official pages (copies + sha256 in `/workspace/data-cache/sec/evidence/`):
- sec.gov Privacy & website policies (`https://www.sec.gov/privacy`), section *Website Dissemination*: "Information presented on sec.gov is considered public information and may be copied or further distributed by users of the web site without the SEC's permission. Please consider appropriate citation to the SEC as the source." Also: "Please do not use the SEC seal or any of the other logos or artwork from this site"; "SEC", the EDGAR logo and the names EDGAR/EDGARLink are registered trademarks — text may refer to EDGAR "so long as you are not creating the impression that your business is affiliated with or approved by the SEC".
- Accessing EDGAR Data (`https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data`): fair access, max 10 requests/second, declared User-Agent with contact, download only what you need.

Conclusion for this project: **no permission or mandatory attribution is required**; citation is *requested* ("please consider"). Practice adopted: every published derived result cites "Source: U.S. SEC EDGAR (XBRL companyfacts / full-index), retrieved <date>"; no SEC seal/logos; no wording implying SEC affiliation or endorsement. Not an SEC statement but our caution: filings can embed third-party material (e.g. press-release exhibits) whose copyright stays with the filer — we publish derived numbers only, never exhibit text.
