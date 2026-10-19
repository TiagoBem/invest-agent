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
