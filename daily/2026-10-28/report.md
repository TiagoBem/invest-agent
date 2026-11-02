# Daily intelligence report: 2026-10-28

- Run `daily-2026-10-28`; information cutoff `2026-10-28T07:40:01+00:00` (Europe/Lisbon); agents provider `grok-bot-host-session`; health `ok`; manifest `daily/2026-10-28/manifest.json`.
- **Not investment advice.** Research aid only; the owner makes every decision. No orders, no trading.

## Actionability

**No actionable price-based conclusion is possible today.** No validated, licence-cleared market price source is configured, so this report contains no valuation, expected return, timing, entry/exit or opportunity call. Everything below is a description of official data and of reported fundamentals.

## Data status

| Input | Source key | Snapshot | Status | Retrieved (UTC) |
|---|---|---|---|---|
| `ecb` | `ecb_eurofxref:hist90d` | `S:ecb_eurofxref_hist90d:b0ad32da0fcc42e0` | `ok` | `2026-10-28T07:39:41Z` |
| `frames:RevenueFromContractWithCustomerExcludingAssessedTax` | `sec_frames:RevenueFromContractWithCustomerExcludingAssessedTax:CY2024` | `S:sec_frames_RevenueFromContractWithCustomerExcludingAssessedTax_CY2024:19383b93cc2d3110` | `ok` | `2026-10-28T07:39:42Z` |
| `frames:Revenues` | `sec_frames:Revenues:CY2024` | `S:sec_frames_Revenues_CY2024:8f47456c5e5cf580` | `ok` | `2026-10-28T07:39:42Z` |
| `treasury` | `us_treasury_par_yield:2026` | `S:us_treasury_par_yield_2026:7eb8494d3f36efef` | `ok` | `2026-10-28T07:39:41Z` |

- SEC companyfacts: `25` of `25` fetched today; `0` from pinned snapshots. Universe size 25 [T1]; ranked 17 [T2]; excluded 8 [T3]; fetch failures 0 [T4].
- Prices: **missing** (no validated source). News: **missing** (no licence-cleared source). Holdings: **not supplied**.


## Macro snapshot (official data)

### US Treasury par yield curve

| Tenor | Latest | Change, one week | Change, one month |
|---|---|---|---|
| one-month | 4.10% [T5] | +0 bp [T6] | +6 bp [T7] |
| three-month | 4.22% [T8] | -4 bp [T9] | -2 bp [T10] |
| six-month | 4.34% [T11] | -2 bp [T12] | +1 bp [T13] |
| one-year | 4.50% [T14] | -1 bp [T15] | +0 bp [T16] |
| two-year | 4.70% [T17] | -9 bp [T18] | -11 bp [T19] |
| five-year | 4.82% [T20] | -12 bp [T21] | -16 bp [T22] |
| ten-year | 4.99% [T23] | -13 bp [T24] | -18 bp [T25] |
| thirty-year | 5.30% [T26] | -12 bp [T27] | -19 bp [T28] |

- Curve spread, ten-year minus two-year (2026-10-27): 0.29% [T29]
- Curve spread, ten-year minus three-month (2026-10-27): 0.77% [T30]

### ECB euro reference rates

| Currency | Latest | Change, one week | Change, one month |
|---|---|---|---|
| USD | 1.1150 USD per EUR [T31] | -0.58% [T32] | -2.22% [T33] |
| GBP | 0.8366 GBP per EUR [T34] | -0.44% [T35] | -2.77% [T36] |
| JPY | 175.9700 JPY per EUR [T37] | -0.77% [T38] | -2.08% [T39] |
| CHF | 0.9239 CHF per EUR [T40] | +0.02% [T41] | -2.18% [T42] |

- Treasury rows carry no publication timestamp; availability is the following midnight New York (conservative). ECB rates are for information only (ECB).

## Fundamental screen and ranking (NOT a recommendation, NOT a valuation)

- Universe rule `U/1`: largest US-GAAP filers by calendar-year revenue in SEC XBRL frames (`CY2024`). Biases: size, survivorship (current filers only), frames not point-in-time, US-GAAP only, banks/insurers poorly served by industrial metrics.
- Ranking rule `R/1`: mean of direction-aware percentiles over the screen metrics; a company needs `5` or more metrics. It measures reported quality/growth only and says **nothing** about price, valuation or expected return.

| Position | Company | Composite | FCF margin | Operating margin | ROIC (approx.) | Revenue growth, three-year |
|---|---|---|---|---|---|---|
| rank 1 [T43] | GENERAL MOTORS COMPANY (`CIK1467858`, FY end `2025-12-31`) | 0.702 [T44] | 10.5% [T45] | 1.7% [T46] | n/a | 5.3% [T47] |
| rank 2 [T48] | Meta Platforms, Inc. (`CIK1326801`, FY end `2025-12-31`) | 0.685 [T49] | 22.9% [T50] | 41.4% [T51] | 35.7% [T52] | 19.9% [T53] |
| rank 3 [T54] | Alphabet Inc. (`CIK1652044`, FY end `2025-12-31`) | 0.594 [T55] | 18.2% [T56] | 32.0% [T57] | 36.9% [T58] | 12.5% [T59] |
| rank 4 [T60] | Apple Inc. (`CIK320193`, FY end `2025-09-27`) | 0.585 [T61] | 23.7% [T62] | 32.0% [T63] | 103.9% [T64] | 1.8% [T65] |
| rank 5 [T66] | McKESSON CORPORATION (`CIK927653`, FY end `2026-03-31`) | 0.574 [T67] | 1.4% [T68] | 1.5% [T69] | n/a | 13.4% [T70] |
| rank 6 [T71] | UnitedHealth Group Incorporated (`CIK731766`, FY end `2025-12-31`) | 0.559 [T72] | 3.6% [T73] | 4.2% [T74] | n/a | 11.4% [T75] |
| rank 7 [T76] | Cencora, Inc. (`CIK1140859`, FY end `2025-09-30`) | 0.539 [T77] | 1.0% [T78] | 0.8% [T79] | n/a | 10.4% [T80] |
| rank 8 [T81] | MICROSOFT CORPORATION (`CIK789019`, FY end `2026-06-30`) | 0.539 [T82] | 20.2% [T83] | 46.8% [T84] | n/a | 16.1% [T85] |
| rank 9 [T86] | Cardinal Health, Inc. (`CIK721371`, FY end `2026-06-30`) | 0.517 [T87] | 1.8% [T88] | 1.0% [T89] | n/a | 7.4% [T90] |
| rank 10 [T91] | COSTCO WHOLESALE CORP /NEW (`CIK909832`, FY end `2026-08-30`) | 0.486 [T92] | 3.1% [T93] | 3.9% [T94] | n/a | 7.8% [T95] |
| … | … | … | … | … | … | … |
| rank 13 [T96] | CVS HEALTH CORPORATION (`CIK64803`, FY end `2025-12-31`) | 0.411 [T97] | 1.9% [T98] | 1.2% [T99] | n/a | 7.6% [T100] |
| rank 14 [T101] | Exxon Mobil Corporation (`CIK34088`, FY end `2025-12-31`) | 0.408 [T102] | 7.1% [T103] | n/a | n/a | -7.0% [T104] |
| rank 15 [T105] | ELEVANCE HEALTH, INC. (`CIK1156039`, FY end `2025-12-31`) | 0.399 [T106] | 1.6% [T107] | 3.6% [T108] | 15.3% [T109] | 8.3% [T110] |
| rank 16 [T111] | Centene Corporation (`CIK1071739`, FY end `2025-12-31`) | 0.386 [T112] | 2.5% [T113] | -4.4% [T114] | n/a | 8.8% [T115] |
| rank 17 [T116] | WALGREENS BOOTS ALLIANCE, INC. (`CIK1618921`, FY end `2024-08-31`) | 0.165 [T117] | -0.2% [T118] | -9.5% [T119] | -64.2% [T120] | 3.7% [T121] |

Excluded from the ranking:

- BERKSHIRE HATHAWAY INC (`CIK1067983`): `only 4 of 8 screen metrics available (< 5)`
- The Cigna Group (`CIK1739940`): `only 4 of 8 screen metrics available (< 5)`
- Chevron Corp (`CIK93410`): `only 1 of 8 screen metrics available (< 5)`
- Ford Motor Co (`CIK37996`): `only 3 of 8 screen metrics available (< 5)`
- JPMorgan Chase & Co (`CIK19617`): `only 3 of 8 screen metrics available (< 5)`
- HOME DEPOT, INC. (`CIK354950`): `only 4 of 8 screen metrics available (< 5)`
- JD.com, Inc. (`CIK1549802`): `no annual 10-K facts usable: no annual revenue facts found; cannot determine fiscal years`
- KROGER CO (`CIK56873`): `only 3 of 8 screen metrics available (< 5)`

## Opportunities

| Field | Status |
|---|---|
| Validated price | **unknown**: no validated source |
| Valuation (multiples, DCF vs price) | **not computed** |
| Expected return | **not estimated** |
| Timing / technical signal | **not available** (technical analyst abstained) |
| News / catalysts | **not available** (no licence-cleared news source) |
| Fit with holdings | **unknown**: holdings not supplied |
| Actionable | **no** |

A high fundamental rank is a reason to research a company, not to buy it.

## Agent research run: DAILY

**Question:** Daily intelligence: describe today's official macro data and the SEC-based fundamental screen; state explicitly what cannot be concluded without validated prices, news and holdings.

- As of `2026-10-28`; information cutoff `2026-10-28T07:40:01+00:00`; provider `grok-bot-host-session`; status `complete`.
- **Not investment advice.** Research aid only; the owner makes every decision. Agent statements are labelled by claim type; interpretations are not facts.

### Agent outputs

#### Macro Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-10-28T07:40:38+00:00`.
- `MAC-1` *observed_fact* (high): US Treasury par yields on the latest published date (2026-10-27) at the two-year, five-year, ten-year and thirty-year tenors. Values: US Treasury par yield, two-year tenor (2026-10-27): 4.70% [T17]; US Treasury par yield, five-year tenor (2026-10-27): 4.82% [T20]; US Treasury par yield, ten-year tenor (2026-10-27): 4.99% [T23]; US Treasury par yield, thirty-year tenor (2026-10-27): 5.30% [T26]. Sources: [E1].
- `MAC-2` *observed_fact* (high): Bill and one-year yields on the same date at the one-month, three-month, six-month and one-year tenors. Values: US Treasury par yield, one-month tenor (2026-10-27): 4.10% [T5]; US Treasury par yield, three-month tenor (2026-10-27): 4.22% [T8]; US Treasury par yield, six-month tenor (2026-10-27): 4.34% [T11]; US Treasury par yield, one-year tenor (2026-10-27): 4.50% [T14]. Sources: [E1].
- `MAC-3` *model_derived_estimate* (high): The par curve slopes upward on 2026-10-27: the ten-year yield is above both the two-year and the three-month yield, and yields rise with each successive tenor. Values: Curve spread, ten-year minus two-year (2026-10-27): 0.29% [T29]; Curve spread, ten-year minus three-month (2026-10-27): 0.77% [T30]. Derived from: `MAC-1`, `MAC-2`.
- `MAC-4` *model_derived_estimate* (medium): Over the week from 2026-10-20 to 2026-10-27 the one-month yield was unchanged and every longer tenor fell; the declines were small at the bill end and largest from the five-year through the thirty-year, the ten-year falling most. These are endpoint differences of single closing observations and the packet contains no measure of normal weekly variation, so their significance is not established. Values: Change in one-month par yield over one week (to 2026-10-27, from 2026-10-20): +0 bp [T6]; Change in three-month par yield over one week (to 2026-10-27, from 2026-10-20): -4 bp [T9]; Change in six-month par yield over one week (to 2026-10-27, from 2026-10-20): -2 bp [T12]; Change in one-year par yield over one week (to 2026-10-27, from 2026-10-20): -1 bp [T15]; Change in two-year par yield over one week (to 2026-10-27, from 2026-10-20): -9 bp [T18]; Change in five-year par yield over one week (to 2026-10-27, from 2026-10-20): -12 bp [T21]; Change in ten-year par yield over one week (to 2026-10-27, from 2026-10-20): -13 bp [T24]; Change in thirty-year par yield over one week (to 2026-10-27, from 2026-10-20): -12 bp [T27].
- `MAC-5` *model_derived_estimate* (medium): Over the month from 2026-09-25 to 2026-10-27 the one-month and six-month yields rose, the one-year was unchanged, and the three-month and the two-year through thirty-year yields fell, the declines growing with maturity from the two-year onward. Single-observation endpoint changes; no measure of normal variation is available. Values: Change in one-month par yield over one month (to 2026-10-27, from 2026-09-25): +6 bp [T7]; Change in three-month par yield over one month (to 2026-10-27, from 2026-09-25): -2 bp [T10]; Change in six-month par yield over one month (to 2026-10-27, from 2026-09-25): +1 bp [T13]; Change in one-year par yield over one month (to 2026-10-27, from 2026-09-25): +0 bp [T16]; Change in two-year par yield over one month (to 2026-10-27, from 2026-09-25): -11 bp [T19]; Change in five-year par yield over one month (to 2026-10-27, from 2026-09-25): -16 bp [T22]; Change in ten-year par yield over one month (to 2026-10-27, from 2026-09-25): -18 bp [T25]; Change in thirty-year par yield over one month (to 2026-10-27, from 2026-09-25): -19 bp [T28].
- `MAC-6` *observed_fact* (high): ECB euro reference rates on 2026-10-27 against the US dollar, pound sterling, yen and Swiss franc. Values: ECB euro reference rate, USD per EUR (2026-10-27): 1.1150 USD per EUR [T31]; ECB euro reference rate, GBP per EUR (2026-10-27): 0.8366 GBP per EUR [T34]; ECB euro reference rate, JPY per EUR (2026-10-27): 175.9700 JPY per EUR [T37]; ECB euro reference rate, CHF per EUR (2026-10-27): 0.9239 CHF per EUR [T40]. Sources: [E2].
- `MAC-7` *model_derived_estimate* (medium): Over the week to 2026-10-27 the euro's reference rate fell against the dollar, sterling and the yen, most against the yen, and was nearly flat, marginally higher, against the Swiss franc; over the month it fell against all four, most against sterling. Single-observation endpoint changes; no measure of normal variation is available. Values: Relative change of USD per EUR over one week (to 2026-10-27): -0.58% [T32]; Relative change of GBP per EUR over one week (to 2026-10-27): -0.44% [T35]; Relative change of JPY per EUR over one week (to 2026-10-27): -0.77% [T38]; Relative change of CHF per EUR over one week (to 2026-10-27): +0.02% [T41]; Relative change of USD per EUR over one month (to 2026-10-27): -2.22% [T33]; Relative change of GBP per EUR over one month (to 2026-10-27): -2.77% [T36]; Relative change of JPY per EUR over one month (to 2026-10-27): -2.08% [T39]; Relative change of CHF per EUR over one month (to 2026-10-27): -2.18% [T42]. Sources: [E2].
- `MAC-8` *unknown* (high): The causes of the rate and exchange-rate moves, and any implication for asset prices, cannot be assessed from this packet. Sources: [E3] [E4]. Derived from: `MAC-4`, `MAC-5`, `MAC-7`. Unknown because: no licence-cleared news source and no validated price source are integrated
- `MAC-9` *unknown* (high): Portfolio exposure to these rate and currency moves cannot be assessed. Sources: [E5]. Unknown because: holdings have not been supplied

#### Quantitative Analyst — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-10-28T07:40:38+00:00`.
- `QNT-1` *model_derived_estimate* (high): Under rule `R/1` the three highest composite scores belong to General Motors, Meta Platforms and Alphabet, followed by Apple and McKesson. Values: GENERAL MOTORS COMPANY: fundamental composite score (mean direction-aware percentile): 0.702 [T44]; Meta Platforms, Inc.: fundamental composite score (mean direction-aware percentile): 0.685 [T49]; Alphabet Inc.: fundamental composite score (mean direction-aware percentile): 0.594 [T55]; Apple Inc.: fundamental composite score (mean direction-aware percentile): 0.585 [T61]; McKESSON CORPORATION: fundamental composite score (mean direction-aware percentile): 0.574 [T67]. Sources: [E6].
- `QNT-2` *interpretation* (medium): The first place for General Motors is fragile: it rests on an extreme ratio of free cash flow to net income, strong free-cash-flow growth and a large share-count reduction, while its operating margin is the weakest among the top three and its return-on-capital approximation could not be computed. Values: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025-12-31: 651.2% [T122]; GENERAL MOTORS COMPANY: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31: 37.2% [T123]; GENERAL MOTORS COMPANY: year-on-year change in share count (lower = less dilution), fiscal year ending 2025-12-31: -9.1% [T124]; GENERAL MOTORS COMPANY: operating margin, fiscal year ending 2025-12-31: 1.7% [T46]. Sources: [E7]. Derived from: `QNT-1`.
- `QNT-3` *interpretation* (medium): A mean-of-percentiles composite gives an outlier ratio the same weight as any other metric and ignores business-model differences such as captive finance arms or low-margin distribution, so rank order near the top should not be read as a quality ordering without checking the components. Sources: [E6] [E8].
- `QNT-4` *model_derived_estimate* (medium): Meta Platforms and Alphabet combine high operating margins with high return-on-capital approximations; their positions do not depend on a single outlier metric, although both carry the highest share-based compensation relative to revenue among ranked companies. Values: Meta Platforms, Inc.: operating margin, fiscal year ending 2025-12-31: 41.4% [T51]; Meta Platforms, Inc.: return on invested capital (approximation), fiscal year ending 2025-12-31: 35.7% [T52]; Alphabet Inc.: operating margin, fiscal year ending 2025-12-31: 32.0% [T57]; Alphabet Inc.: return on invested capital (approximation), fiscal year ending 2025-12-31: 36.9% [T58]; Meta Platforms, Inc.: share-based compensation relative to revenue, fiscal year ending 2025-12-31: 10.2% [T125]; Alphabet Inc.: share-based compensation relative to revenue, fiscal year ending 2025-12-31: 6.2% [T126]. Sources: [E9] [E10].
- `QNT-5` *model_derived_estimate* (high): Walgreens Boots Alliance ranks last with negative operating margin and negative return-on-capital approximation; its latest fiscal year in the screen ends on 2024-08-31, earlier than those of all peers, so the comparison is not period-aligned. Values: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T116]; WALGREENS BOOTS ALLIANCE, INC.: operating margin, fiscal year ending 2024-08-31: -9.5% [T119]; WALGREENS BOOTS ALLIANCE, INC.: return on invested capital (approximation), fiscal year ending 2024-08-31: -64.2% [T120]. Sources: [E11].
- `QNT-6` *unknown* (high): Several of the largest filers, including Berkshire Hathaway, JPMorgan Chase, Chevron, Cigna, Ford, Home Depot, Kroger and JD.com, are not ranked because too few screen metrics could be computed or no usable annual facts were found; the ranking therefore under-represents financials, conglomerates and energy. Values: Companies excluded from the ranking: 8 [T3]; Companies ranked (enough screen metrics): 17 [T2]; Companies in the screening universe: 25 [T1]. Sources: [E6]. Unknown because: industrial screen metrics are not defined or not reported for these business models in the extracted facts
- `QNT-7` *interpretation* (high): Fiscal years in the screen end on different dates between 2024-08-31 and 2026-08-30, so metrics compare companies over periods that are not aligned; this is an accounting-period bias on top of size and survivorship bias from a universe built from today's largest filers. Sources: [E12] [E13] [E14] [E15].
- `QNT-8` *interpretation* (high): The ranking measures reported fundamentals only; with no validated price, news or holdings it says nothing about valuation, expected return or portfolio fit, and no company here should be described as attractive on this basis. Sources: [E4] [E3] [E5].

#### Technical Analyst — `abstain`
- **Abstained:** `required_evidence_missing`. Detail: `missing: ['T:price:validated:'] (system-applied, no LLM call)`

#### Geopolitical Analyst — `abstain`
- **Abstained:** `required_evidence_missing`. Detail: `missing: ['E:news:'] (system-applied, no LLM call)`

#### News Verification — `abstain`
- **Abstained:** `required_evidence_missing`. Detail: `missing: ['E:news:'] (system-applied, no LLM call)`

#### Portfolio Analyst — `abstain`
- **Abstained:** `required_evidence_missing`. Detail: `missing: ['E:portfolio:holdings'] (system-applied, no LLM call)`

#### Challenger — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-10-28T07:40:56+00:00`.
- `CHL-1` *interpretation* (medium): The weekly pattern is less orderly than a decline concentrated at the long end: the three-month fell more than the six-month and one-year, so the bill end is not monotone, and the thirty-year fell less than the ten-year, so the largest decline sits mid-to-long rather than at the longest tenor. Without a measure of normal weekly variation none of these differences is shown to be meaningful. Values: Change in one-month par yield over one week (to 2026-10-27, from 2026-10-20): +0 bp [T6]; Change in three-month par yield over one week (to 2026-10-27, from 2026-10-20): -4 bp [T9]; Change in six-month par yield over one week (to 2026-10-27, from 2026-10-20): -2 bp [T12]; Change in one-year par yield over one week (to 2026-10-27, from 2026-10-20): -1 bp [T15]; Change in ten-year par yield over one week (to 2026-10-27, from 2026-10-20): -13 bp [T24]; Change in thirty-year par yield over one week (to 2026-10-27, from 2026-10-20): -12 bp [T27]. Derived from: `MAC-4`. **Contradicts:** `MAC-4`.
- `CHL-2` *interpretation* (medium): The monthly short-end picture is fragile: the three-month and six-month changes are small and of opposite sign, the one-year did not move, and the one-month rise is modest, so a slightly different start date could change the signs at the short end. The month should not be read as a trend or as evidence of a curve regime change. Values: Change in one-month par yield over one month (to 2026-10-27, from 2026-09-25): +6 bp [T7]; Change in three-month par yield over one month (to 2026-10-27, from 2026-09-25): -2 bp [T10]; Change in six-month par yield over one month (to 2026-10-27, from 2026-09-25): +1 bp [T13]; Change in one-year par yield over one month (to 2026-10-27, from 2026-09-25): +0 bp [T16]; Change in two-year par yield over one month (to 2026-10-27, from 2026-09-25): -11 bp [T19]. Derived from: `MAC-5`. **Contradicts:** `MAC-5`.
- `CHL-3` *interpretation* (medium): The robustness claimed for Meta Platforms and Alphabet is overstated: Meta has no share-count metric, so its composite is averaged over fewer metrics, and Alphabet's quality checks include a failure; their ranks may also depend on free-cash-flow growth rather than only on margins and returns on capital. Values: Meta Platforms, Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31: 33.7% [T127]; Alphabet Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31: 6.9% [T128]; Meta Platforms, Inc.: fundamental composite score (mean direction-aware percentile): 0.685 [T49]; Alphabet Inc.: fundamental composite score (mean direction-aware percentile): 0.594 [T55]. Sources: [E9] [E10]. Derived from: `QNT-4`. **Contradicts:** `QNT-4`.
- `CHL-4` *interpretation* (medium): Extreme ratios of free cash flow to net income are not unique to General Motors: CVS Health, Cardinal Health and Cencora also show very high values and Centene a negative one, so this metric mixes cash-generation quality with low or negative earnings and distorts ranks well beyond the leader. Values: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025-12-31: 651.2% [T122]; CVS HEALTH CORPORATION: free cash flow relative to net income, fiscal year ending 2025-12-31: 441.6% [T129]; Cardinal Health, Inc.: free cash flow relative to net income, fiscal year ending 2026-06-30: 264.0% [T130]; Cencora, Inc.: free cash flow relative to net income, fiscal year ending 2025-09-30: 206.4% [T131]; Centene Corporation: free cash flow relative to net income, fiscal year ending 2025-12-31: -64.7% [T132]. Sources: [E6]. Derived from: `QNT-2`, `QNT-3`.
- `CHL-5` *interpretation* (medium): Attributing the exclusions mainly to financials, conglomerates and energy is incomplete: they also include an automaker, a health insurer, two retailers and a foreign filer without usable annual facts. The conclusion that the ranking is not representative stands, but its stated cause is too narrow. Values: Companies excluded from the ranking: 8 [T3]. Sources: [E6] [E16]. Derived from: `QNT-6`. **Contradicts:** `QNT-6`.
- `CHL-6` *interpretation* (medium): Composite scores are computed over different subsets of metrics: Microsoft has the highest operating margin in the screen but no return-on-capital approximation, so neighbouring composites are not strictly comparable and small gaps between adjacent ranks are not meaningful. Values: MICROSOFT CORPORATION: operating margin, fiscal year ending 2026-06-30: 46.8% [T84]; MICROSOFT CORPORATION: position in the fundamental ranking: rank 8 [T81]; Cencora, Inc.: fundamental composite score (mean direction-aware percentile): 0.539 [T77]; MICROSOFT CORPORATION: fundamental composite score (mean direction-aware percentile): 0.539 [T82]. Sources: [E14] [E6]. Derived from: `QNT-1`.
- `CHL-7` *unknown* (high): Why Walgreens Boots Alliance has no usable fiscal year after 2024-08-31 cannot be determined; including a stale year in a cross-sectional ranking may be a data artefact rather than a weak result. Values: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T116]. Sources: [E11]. Derived from: `QNT-5`. Unknown because: no licence-cleared news or filing-status evidence explains the gap
- `CHL-8` *interpretation* (medium): The macro observations are dated 2026-10-27 while the report is as of 2026-10-28; nothing after that date is observed, so any description of current conditions is at least one business day old. Values: US Treasury par yield, ten-year tenor (2026-10-27): 4.99% [T23]; ECB euro reference rate, USD per EUR (2026-10-27): 1.1150 USD per EUR [T31]. Sources: [E1] [E2]. Derived from: `MAC-1`, `MAC-6`.

#### Risk Officer — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-10-28T07:40:57+00:00`.
- `RKO-1` *unknown* (high): Valuation, expected returns, technical signals and any entry or exit timing are ruled out for this run. Sources: [E4] [E17] [E18] [E19]. Unknown because: No validated, licence-cleared price source is configured.
- `RKO-2` *unknown* (high): Event, geopolitical and news-driven risks, and the causes of the observed rate and currency moves, are not assessed. Sources: [E3]. Derived from: `MAC-8`. Unknown because: No licence-cleared news or event source is integrated.
- `RKO-3` *unknown* (high): Exposure, concentration and suitability relative to the owner's holdings are not assessed. Sources: [E5]. Derived from: `MAC-9`. Unknown because: Holdings have not been supplied.
- `RKO-4` *interpretation* (medium): Coverage risk: about a third of the universe is excluded from the ranking, across financials, a conglomerate, energy, autos, insurance, retail and a foreign filer, so the ranking is not representative of the universe and sector composition drives part of the ordering. Values: Companies in the screening universe: 25 [T1]; Companies ranked (enough screen metrics): 17 [T2]; Companies excluded from the ranking: 8 [T3]. Sources: [E6] [E8]. Derived from: `QNT-6`.
- `RKO-5` *interpretation* (high): Data-timing risk: fiscal year ends in the screen range from 2024-08-31 for Walgreens to 2026-08-30 for Costco, and universe membership uses frames that are not point-in-time, so cross-company comparisons mix different periods. Values: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T116]. Sources: [E11] [E13] [E8]. Derived from: `QNT-5`, `QNT-7`.
- `RKO-6` *interpretation* (medium): Model risk: the composite gives equal weight to ratios with outliers and sign problems, so a single extreme or negative-denominator metric can move a company several places. Values: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025-12-31: 651.2% [T122]; Centene Corporation: free cash flow relative to net income, fiscal year ending 2025-12-31: -64.7% [T132]. Sources: [E6]. Derived from: `QNT-2`, `QNT-3`.
- `RKO-7` *model_derived_estimate* (high): Provenance: Treasury, ECB and SEC sources are licence-cleared for AI use and no input fetch failures were recorded in this run; FRED is excluded by its terms and Yahoo and Stooq remain unvalidated. Values: Input fetch failures in this run: 0 [T4]. Sources: [E1] [E2] [E20] [E19] [E17] [E18]. Derived from: `MAC-1`, `MAC-6`.
- `RKO-8` *interpretation* (medium): Invalidation conditions: the macro description would be superseded by newer or revised Treasury or ECB publications after 2026-10-27, and the screen conclusions by new or amended SEC filings, a change to `R/1` or `U/1`, or recovery of the missing metrics for excluded companies. Sources: [E6] [E8]. Derived from: `MAC-3`, `QNT-1`.

#### Forecast Auditor — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-10-28T07:41:09+00:00`.
- `AUD-1` *observed_fact* (high): The deterministic gate marks both proposals as registrable: question, outcome definition, horizon, evaluation date, baseline, benchmark, scoring method and a validated official outcome source are all defined before the outcome is known. Sources: [E21].
- `AUD-2` *interpretation* (medium): The ten-year proposal under `DF-RATES/1` is a Laplace-smoothed frequency of rises over overlapping windows; it extrapolates the longer-run tendency, its effective sample is much smaller than the window count, and the weekly and monthly declines at the long end described by the macro analyst show that the recent path does not match that tendency. It is acceptable only as a learning-loop exercise scored against the random-walk baseline, as labelled. Sources: [E21]. Derived from: `MAC-4`, `MAC-5`.
- `AUD-3` *interpretation* (medium): The euro proposal under `DF-FX/1` is a zero-drift interval centred on the latest reference rate from short realised volatility, while its baseline is the min-max range of the pinned window, whose lower edge equals the current rate after the monthly decline, so the baseline band lies entirely at or above it; coverage scoring against that baseline therefore compares methods with different centring as well as width. Sources: [E21]. Derived from: `MAC-7`.
- `AUD-4` *interpretation* (high): Neither proposal is a market view or evidence of skill; a single resolved case says nothing about either rule, and assessment needs many matured cases scored against their baselines with calibration, not hit rate alone. Sources: [E21]. Derived from: `AUD-1`.
- Forecast decision: **register**. both designs are measurable from validated official outcome sources; registered as learning-loop exercises with no skill claim.
  - `rates_10y_above`: **register**. measurable from the Treasury CSV; heuristic likely poorly calibrated, compared against the random-walk baseline
  - `fx_eurusd_interval80`: **register**. measurable from ECB reference rates; baseline band is not centred on the reference value, noted for evaluation

#### Executive Synthesis — `ok`
- Produced by `grok-bot-host-session`, model `unreported`, at `2026-10-28T07:41:21+00:00`.
- `EXS-1` *interpretation* (high): Nothing in today's run is actionable: without validated prices, news or holdings, no valuation, expected return, timing or portfolio statement can be made, and the technical, geopolitical, news and portfolio roles abstained for that reason. Sources: [E4] [E3] [E5]. Derived from: `RKO-1`, `RKO-2`, `RKO-3`.
- `EXS-2` *model_derived_estimate* (medium): Rates: on 2026-10-27 the Treasury par curve slopes upward across all tenors. Over the week the one-month tenor was unchanged and longer tenors fell, most clearly from the five-year to the thirty-year with the ten-year falling most; over the month the one-month and six-month tenors edged up, the one-year was flat, and the three-month and the two-year to thirty-year tenors fell. The challenger notes that the short-end changes are small, of mixed sign and start-date dependent, so no trend is established, and the data are one business day old. Values: US Treasury par yield, ten-year tenor (2026-10-27): 4.99% [T23]; Curve spread, ten-year minus two-year (2026-10-27): 0.29% [T29]; Curve spread, ten-year minus three-month (2026-10-27): 0.77% [T30]; Change in ten-year par yield over one week (to 2026-10-27, from 2026-10-20): -13 bp [T24]; Change in ten-year par yield over one month (to 2026-10-27, from 2026-09-25): -18 bp [T25]. Sources: [E1]. Derived from: `MAC-3`, `MAC-4`, `MAC-5`, `CHL-1`, `CHL-2`, `CHL-8`.
- `EXS-3` *model_derived_estimate* (medium): Exchange rates: over the week to 2026-10-27 the euro reference rate fell against the dollar, sterling and yen and was nearly flat against the Swiss franc; over the month it fell against all four. These are single-observation endpoint changes with no measure of normal variation. Values: ECB euro reference rate, USD per EUR (2026-10-27): 1.1150 USD per EUR [T31]; Relative change of USD per EUR over one week (to 2026-10-27): -0.58% [T32]; Relative change of USD per EUR over one month (to 2026-10-27): -2.22% [T33]. Sources: [E2]. Derived from: `MAC-6`, `MAC-7`.
- `EXS-4` *interpretation* (medium): Fundamentals: General Motors, Meta Platforms and Alphabet lead the reported-fundamentals ranking under `R/1`, and Walgreens Boots Alliance, Centene and Elevance Health trail it. General Motors' lead rests on cash-conversion and buyback metrics whose comparability is contested, the robustness of Meta and Alphabet is disputed because of missing metrics and a quality-check failure, and the last place of Walgreens rests on a stale fiscal year; this describes reported fundamentals, not a valuation or a signal. Values: GENERAL MOTORS COMPANY: position in the fundamental ranking: rank 1 [T43]; Meta Platforms, Inc.: position in the fundamental ranking: rank 2 [T48]; Alphabet Inc.: position in the fundamental ranking: rank 3 [T54]; Centene Corporation: position in the fundamental ranking: rank 16 [T111]; ELEVANCE HEALTH, INC.: position in the fundamental ranking: rank 15 [T105]; WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking: rank 17 [T116]. Sources: [E6]. Derived from: `QNT-1`, `QNT-2`, `QNT-4`, `QNT-5`, `CHL-3`, `CHL-4`, `CHL-6`, `CHL-7`.
- `EXS-5` *interpretation* (high): Data quality: rates and exchange-rate inputs are complete with no fetch failures; about a third of the screening universe is not ranked, across several sectors and not only financials and energy, fiscal periods differ across companies, and universe frames are not point-in-time, so the ranking is not representative of the universe. Values: Companies in the screening universe: 25 [T1]; Companies excluded from the ranking: 8 [T3]; Input fetch failures in this run: 0 [T4]. Sources: [E8] [E22]. Derived from: `QNT-6`, `QNT-7`, `RKO-4`, `RKO-5`, `RKO-6`, `RKO-7`, `CHL-5`.
- `EXS-6` *interpretation* (high): Forecasts: the gate accepted a ten-year Treasury direction forecast and a euro-dollar interval forecast and the auditor agreed; both are learning-loop exercises with no evidence of skill, the direction heuristic assigns a high probability to a rise even though the long end fell over the week and the month, and the euro baseline band is not centred on the current rate. Sources: [E21]. Derived from: `AUD-1`, `AUD-2`, `AUD-3`, `AUD-4`.
- `EXS-7` *interpretation* (medium): Research next steps, not position actions: run a ranking sensitivity check with outlier-robust treatment of cash conversion and alternative weights; recover missing metrics for excluded companies and check why Walgreens has no recent fiscal year; obtain a validated, licence-cleared price source and a news source; and obtain holdings if portfolio relevance is wanted. Not actionable today. Sources: [E4] [E3] [E5] [E6]. Derived from: `CHL-4`, `CHL-6`, `RKO-4`, `RKO-8`.
- Conflict `CHL-1` vs `MAC-4`: **both_partially**. Weekly declines are clear from the five-year outward, but the one-month did not move, the three-month fell more than the six-month and one-year, and the thirty-year fell less than the ten-year, so the decline is not strictly ordered by maturity.
- Conflict `CHL-2` vs `MAC-5`: **both_partially**. The monthly description is arithmetically correct but the three-month and six-month changes are small, of opposite sign and start-date dependent.
- Conflict `CHL-3` vs `QNT-4`: **unresolved**. Robustness of Meta and Alphabet is untested: Meta lacks a share-count metric and Alphabet has a quality-check failure; needs a sensitivity run.
- Conflict `CHL-5` vs `QNT-6`: **both_partially**. Exclusions span autos, insurance, retail and a foreign filer as well as financials, a conglomerate and energy; the non-representativeness conclusion stands.

### Conflicts (all recorded contradictions)

- `CHL-1` (challenger) contradicts `MAC-4`
- `CHL-2` (challenger) contradicts `MAC-5`
- `CHL-3` (challenger) contradicts `QNT-4`
- `CHL-5` (challenger) contradicts `QNT-6`

### Abstentions

- Technical Analyst: `required_evidence_missing`. Detail: `missing: ['T:price:validated:'] (system-applied, no LLM call)`
- Geopolitical Analyst: `required_evidence_missing`. Detail: `missing: ['E:news:'] (system-applied, no LLM call)`
- News Verification: `required_evidence_missing`. Detail: `missing: ['E:news:'] (system-applied, no LLM call)`
- Portfolio Analyst: `required_evidence_missing`. Detail: `missing: ['E:portfolio:holdings'] (system-applied, no LLM call)`

### Forecast gate (deterministic)

- Decision: **per_proposal**.
- rates_10y_above: register
- fx_eurusd_interval80: register

### Evidence excluded from agents

- None.

### Dependencies and evidence correlation

- All agents draw on the same packet sources; agreement between agents is NOT independent confirmation. Only differing evidence bases add information.
- Data sources behind accepted claims: `source:ecb_eurofxref`, `source:internal`, `source:sec_edgar`, `source:us_treasury`.

| Agent pair | Shared evidence items | Overlap (Jaccard) |
|---|---|---|
| Macro Analyst / Quantitative Analyst | `3` | `0.016` |
| Macro Analyst / Challenger | `36` | `0.232` |
| Macro Analyst / Risk Officer | `5` | `0.048` |
| Macro Analyst / Forecast Auditor | `0` | `0.0` |
| Macro Analyst / Executive Synthesis | `23` | `0.225` |
| Quantitative Analyst / Challenger | `31` | `0.161` |
| Quantitative Analyst / Risk Officer | `18` | `0.144` |
| Quantitative Analyst / Forecast Auditor | `0` | `0.0` |
| Quantitative Analyst / Executive Synthesis | `14` | `0.097` |
| Challenger / Risk Officer | `17` | `0.139` |
| Challenger / Forecast Auditor | `0` | `0.0` |
| Challenger / Executive Synthesis | `20` | `0.149` |
| Risk Officer / Forecast Auditor | `0` | `0.0` |
| Risk Officer / Executive Synthesis | `14` | `0.237` |
| Forecast Auditor / Executive Synthesis | `1` | `0.023` |

## Forecasts (deterministic, pre-registered, no skill claimed)

- `rates_10y_above` (`DF-RATES/1`): Will the US Treasury ten-year par yield on the last published date on or before 2026-11-27 be above its 2026-10-27 value? Forecast: probability 0.743 [T133] vs baseline 0.500 [T133]. Evaluation date `2026-11-27`; scoring `brier`; outcome source `us_treasury`. **registered** as `FC:UST10Y:above_latest:2026-10-28:v1`.
- `fx_eurusd_interval80` (`DF-FX/1`): What central interval (eighty percent nominal coverage) contains the ECB EUR/USD reference rate on the last published date on or before 2026-11-27? Forecast: interval 1.0966 [T134] to 1.1337 [T134] USD per EUR vs baseline 1.1150 [T134] to 1.1699 [T134]. Evaluation date `2026-11-27`; scoring `interval_coverage`; outcome source `ecb_eurofxref`. **registered** as `FC:EURUSD:interval80:2026-10-28:v1`.
- These exist to exercise the learning loop on outcomes that official sources measure reliably. They are not market views.

## Learning loop status

- `FC:EURUSD:interval80:2026-10-20:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-21:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-22:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-23:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-26:v1`: state `open`, action `none`
- `FC:EURUSD:interval80:2026-10-28:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-20:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-21:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-22:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-23:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-26:v1`: state `open`, action `none`
- `FC:UST10Y:above_latest:2026-10-28:v1`: state `open`, action `none`
- No forecast has matured yet unless listed as evaluated above; there is no track record and no claim of learning or skill.

## Appendix A: references

- [T1] `T:dq:universe:size`: Companies in the screening universe | inputs:  | sources: internal
- [T2] `T:dq:rank:ranked`: Companies ranked (enough screen metrics) | inputs:  | sources: internal
- [T3] `T:dq:rank:excluded`: Companies excluded from the ranking | inputs:  | sources: internal
- [T4] `T:dq:fetch:failures`: Input fetch failures in this run | inputs:  | sources: internal
- [T5] `T:rates:obs:1Mo:2026-10-27`: US Treasury par yield, one-month tenor (2026-10-27) | inputs: UST:PAR:1Mo@2026-10-27 | sources: us_treasury
- [T6] `T:rates:chg:1Mo:1w`: Change in one-month par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:1Mo@2026-10-27, UST:PAR:1Mo@2026-10-20 | sources: us_treasury
- [T7] `T:rates:chg:1Mo:1m`: Change in one-month par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:1Mo@2026-10-27, UST:PAR:1Mo@2026-09-25 | sources: us_treasury
- [T8] `T:rates:obs:3Mo:2026-10-27`: US Treasury par yield, three-month tenor (2026-10-27) | inputs: UST:PAR:3Mo@2026-10-27 | sources: us_treasury
- [T9] `T:rates:chg:3Mo:1w`: Change in three-month par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:3Mo@2026-10-27, UST:PAR:3Mo@2026-10-20 | sources: us_treasury
- [T10] `T:rates:chg:3Mo:1m`: Change in three-month par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:3Mo@2026-10-27, UST:PAR:3Mo@2026-09-25 | sources: us_treasury
- [T11] `T:rates:obs:6Mo:2026-10-27`: US Treasury par yield, six-month tenor (2026-10-27) | inputs: UST:PAR:6Mo@2026-10-27 | sources: us_treasury
- [T12] `T:rates:chg:6Mo:1w`: Change in six-month par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:6Mo@2026-10-27, UST:PAR:6Mo@2026-10-20 | sources: us_treasury
- [T13] `T:rates:chg:6Mo:1m`: Change in six-month par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:6Mo@2026-10-27, UST:PAR:6Mo@2026-09-25 | sources: us_treasury
- [T14] `T:rates:obs:1Yr:2026-10-27`: US Treasury par yield, one-year tenor (2026-10-27) | inputs: UST:PAR:1Yr@2026-10-27 | sources: us_treasury
- [T15] `T:rates:chg:1Yr:1w`: Change in one-year par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:1Yr@2026-10-27, UST:PAR:1Yr@2026-10-20 | sources: us_treasury
- [T16] `T:rates:chg:1Yr:1m`: Change in one-year par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:1Yr@2026-10-27, UST:PAR:1Yr@2026-09-25 | sources: us_treasury
- [T17] `T:rates:obs:2Yr:2026-10-27`: US Treasury par yield, two-year tenor (2026-10-27) | inputs: UST:PAR:2Yr@2026-10-27 | sources: us_treasury
- [T18] `T:rates:chg:2Yr:1w`: Change in two-year par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:2Yr@2026-10-27, UST:PAR:2Yr@2026-10-20 | sources: us_treasury
- [T19] `T:rates:chg:2Yr:1m`: Change in two-year par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:2Yr@2026-10-27, UST:PAR:2Yr@2026-09-25 | sources: us_treasury
- [T20] `T:rates:obs:5Yr:2026-10-27`: US Treasury par yield, five-year tenor (2026-10-27) | inputs: UST:PAR:5Yr@2026-10-27 | sources: us_treasury
- [T21] `T:rates:chg:5Yr:1w`: Change in five-year par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:5Yr@2026-10-27, UST:PAR:5Yr@2026-10-20 | sources: us_treasury
- [T22] `T:rates:chg:5Yr:1m`: Change in five-year par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:5Yr@2026-10-27, UST:PAR:5Yr@2026-09-25 | sources: us_treasury
- [T23] `T:rates:obs:10Yr:2026-10-27`: US Treasury par yield, ten-year tenor (2026-10-27) | inputs: UST:PAR:10Yr@2026-10-27 | sources: us_treasury
- [T24] `T:rates:chg:10Yr:1w`: Change in ten-year par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:10Yr@2026-10-27, UST:PAR:10Yr@2026-10-20 | sources: us_treasury
- [T25] `T:rates:chg:10Yr:1m`: Change in ten-year par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:10Yr@2026-10-27, UST:PAR:10Yr@2026-09-25 | sources: us_treasury
- [T26] `T:rates:obs:30Yr:2026-10-27`: US Treasury par yield, thirty-year tenor (2026-10-27) | inputs: UST:PAR:30Yr@2026-10-27 | sources: us_treasury
- [T27] `T:rates:chg:30Yr:1w`: Change in thirty-year par yield over one week (to 2026-10-27, from 2026-10-20) | formula: yield_end - yield_start | inputs: UST:PAR:30Yr@2026-10-27, UST:PAR:30Yr@2026-10-20 | sources: us_treasury
- [T28] `T:rates:chg:30Yr:1m`: Change in thirty-year par yield over one month (to 2026-10-27, from 2026-09-25) | formula: yield_end - yield_start | inputs: UST:PAR:30Yr@2026-10-27, UST:PAR:30Yr@2026-09-25 | sources: us_treasury
- [T29] `T:rates:spread:10y2y:2026-10-27`: Curve spread, ten-year minus two-year (2026-10-27) | formula: 10 Yr - 2 Yr | inputs: UST:PAR:10Yr@2026-10-27, UST:PAR:2Yr@2026-10-27 | sources: us_treasury
- [T30] `T:rates:spread:10y3m:2026-10-27`: Curve spread, ten-year minus three-month (2026-10-27) | formula: 10 Yr - 3 Mo | inputs: UST:PAR:10Yr@2026-10-27, UST:PAR:3Mo@2026-10-27 | sources: us_treasury
- [T31] `T:fx:obs:USD:2026-10-27`: ECB euro reference rate, USD per EUR (2026-10-27) | inputs: FX:EURUSD@2026-10-27 | sources: ecb_eurofxref
- [T32] `T:fx:chg:USD:1w`: Relative change of USD per EUR over one week (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURUSD@2026-10-27, FX:EURUSD@2026-10-20 | sources: ecb_eurofxref
- [T33] `T:fx:chg:USD:1m`: Relative change of USD per EUR over one month (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURUSD@2026-10-27, FX:EURUSD@2026-09-25 | sources: ecb_eurofxref
- [T34] `T:fx:obs:GBP:2026-10-27`: ECB euro reference rate, GBP per EUR (2026-10-27) | inputs: FX:EURGBP@2026-10-27 | sources: ecb_eurofxref
- [T35] `T:fx:chg:GBP:1w`: Relative change of GBP per EUR over one week (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURGBP@2026-10-27, FX:EURGBP@2026-10-20 | sources: ecb_eurofxref
- [T36] `T:fx:chg:GBP:1m`: Relative change of GBP per EUR over one month (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURGBP@2026-10-27, FX:EURGBP@2026-09-25 | sources: ecb_eurofxref
- [T37] `T:fx:obs:JPY:2026-10-27`: ECB euro reference rate, JPY per EUR (2026-10-27) | inputs: FX:EURJPY@2026-10-27 | sources: ecb_eurofxref
- [T38] `T:fx:chg:JPY:1w`: Relative change of JPY per EUR over one week (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURJPY@2026-10-27, FX:EURJPY@2026-10-20 | sources: ecb_eurofxref
- [T39] `T:fx:chg:JPY:1m`: Relative change of JPY per EUR over one month (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURJPY@2026-10-27, FX:EURJPY@2026-09-25 | sources: ecb_eurofxref
- [T40] `T:fx:obs:CHF:2026-10-27`: ECB euro reference rate, CHF per EUR (2026-10-27) | inputs: FX:EURCHF@2026-10-27 | sources: ecb_eurofxref
- [T41] `T:fx:chg:CHF:1w`: Relative change of CHF per EUR over one week (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURCHF@2026-10-27, FX:EURCHF@2026-10-20 | sources: ecb_eurofxref
- [T42] `T:fx:chg:CHF:1m`: Relative change of CHF per EUR over one month (to 2026-10-27) | formula: rate_end / rate_start - 1 | inputs: FX:EURCHF@2026-10-27, FX:EURCHF@2026-09-25 | sources: ecb_eurofxref
- [T43] `T:rank:1467858:position`: GENERAL MOTORS COMPANY: position in the fundamental ranking | inputs: T:rank:1467858:composite | sources: sec_edgar
- [T44] `T:rank:1467858:composite`: GENERAL MOTORS COMPANY: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1467858:fcf_margin, T:screen:1467858:operating_margin, T:screen:1467858:revenue_cagr_3y, T:screen:1467858:fcf_cagr_3y, T:screen:1467858:fcf_conversion, T:screen:1467858:share_change_yoy, T:screen:1467858:sbc_to_revenue | sources: sec_edgar
- [T45] `T:screen:1467858:fcf_margin`: GENERAL MOTORS COMPANY: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1467858:operating_cash_flow:2025-12-31, F:CIK1467858:capex:2025-12-31, F:CIK1467858:revenue:2025-12-31 | sources: sec_edgar
- [T46] `T:screen:1467858:operating_margin`: GENERAL MOTORS COMPANY: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1467858:operating_income:2025-12-31, F:CIK1467858:revenue:2025-12-31 | sources: sec_edgar
- [T47] `T:screen:1467858:revenue_cagr_3y`: GENERAL MOTORS COMPANY: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1467858:revenue:2022-12-31, F:CIK1467858:revenue:2025-12-31 | sources: sec_edgar
- [T48] `T:rank:1326801:position`: Meta Platforms, Inc.: position in the fundamental ranking | inputs: T:rank:1326801:composite | sources: sec_edgar
- [T49] `T:rank:1326801:composite`: Meta Platforms, Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1326801:fcf_margin, T:screen:1326801:operating_margin, T:screen:1326801:roic_approx, T:screen:1326801:revenue_cagr_3y, T:screen:1326801:fcf_cagr_3y, T:screen:1326801:fcf_conversion, T:screen:1326801:sbc_to_revenue | sources: sec_edgar
- [T50] `T:screen:1326801:fcf_margin`: Meta Platforms, Inc.: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1326801:operating_cash_flow:2025-12-31, F:CIK1326801:capex:2025-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T51] `T:screen:1326801:operating_margin`: Meta Platforms, Inc.: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1326801:operating_income:2025-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T52] `T:screen:1326801:roic_approx`: Meta Platforms, Inc.: return on invested capital (approximation), fiscal year ending 2025-12-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1326801:operating_income:2025-12-31, F:CIK1326801:income_tax:2025-12-31, F:CIK1326801:pretax_income:2025-12-31, F:CIK1326801:lt_debt_total:2024-12-31, F:CIK1326801:equity:2024-12-31, F:CIK1326801:cash:2024-12-31, F:CIK1326801:securities_current:2024-12-31, F:CIK1326801:lt_debt_total:2025-12-31, F:CIK1326801:equity:2025-12-31, F:CIK1326801:cash:2025-12-31, F:CIK1326801:securities_current:2025-12-31 | sources: sec_edgar
- [T53] `T:screen:1326801:revenue_cagr_3y`: Meta Platforms, Inc.: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1326801:revenue:2022-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T54] `T:rank:1652044:position`: Alphabet Inc.: position in the fundamental ranking | inputs: T:rank:1652044:composite | sources: sec_edgar
- [T55] `T:rank:1652044:composite`: Alphabet Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1652044:fcf_margin, T:screen:1652044:operating_margin, T:screen:1652044:roic_approx, T:screen:1652044:revenue_cagr_3y, T:screen:1652044:fcf_cagr_3y, T:screen:1652044:fcf_conversion, T:screen:1652044:share_change_yoy, T:screen:1652044:sbc_to_revenue | sources: sec_edgar
- [T56] `T:screen:1652044:fcf_margin`: Alphabet Inc.: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1652044:operating_cash_flow:2025-12-31, F:CIK1652044:capex:2025-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [T57] `T:screen:1652044:operating_margin`: Alphabet Inc.: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1652044:operating_income:2025-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [T58] `T:screen:1652044:roic_approx`: Alphabet Inc.: return on invested capital (approximation), fiscal year ending 2025-12-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1652044:operating_income:2025-12-31, F:CIK1652044:income_tax:2025-12-31, F:CIK1652044:pretax_income:2025-12-31, F:CIK1652044:lt_debt_total:2024-12-31, F:CIK1652044:commercial_paper:2024-12-31, F:CIK1652044:equity:2024-12-31, F:CIK1652044:cash:2024-12-31, F:CIK1652044:securities_current:2024-12-31, F:CIK1652044:lt_debt_total:2025-12-31, F:CIK1652044:commercial_paper:2025-12-31, F:CIK1652044:equity:2025-12-31, F:CIK1652044:cash:2025-12-31, F:CIK1652044:securities_current:2025-12-31 | sources: sec_edgar
- [T59] `T:screen:1652044:revenue_cagr_3y`: Alphabet Inc.: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1652044:revenue:2022-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [T60] `T:rank:320193:position`: Apple Inc.: position in the fundamental ranking | inputs: T:rank:320193:composite | sources: sec_edgar
- [T61] `T:rank:320193:composite`: Apple Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:320193:fcf_margin, T:screen:320193:operating_margin, T:screen:320193:roic_approx, T:screen:320193:revenue_cagr_3y, T:screen:320193:fcf_cagr_3y, T:screen:320193:fcf_conversion, T:screen:320193:share_change_yoy, T:screen:320193:sbc_to_revenue | sources: sec_edgar
- [T62] `T:screen:320193:fcf_margin`: Apple Inc.: free-cash-flow margin, fiscal year ending 2025-09-27 | formula: fcf / revenue | inputs: F:CIK320193:operating_cash_flow:2025-09-27, F:CIK320193:capex:2025-09-27, F:CIK320193:revenue:2025-09-27 | sources: sec_edgar
- [T63] `T:screen:320193:operating_margin`: Apple Inc.: operating margin, fiscal year ending 2025-09-27 | formula: operating_income / revenue | inputs: F:CIK320193:operating_income:2025-09-27, F:CIK320193:revenue:2025-09-27 | sources: sec_edgar
- [T64] `T:screen:320193:roic_approx`: Apple Inc.: return on invested capital (approximation), fiscal year ending 2025-09-27 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK320193:operating_income:2025-09-27, F:CIK320193:income_tax:2025-09-27, F:CIK320193:pretax_income:2025-09-27, F:CIK320193:lt_debt_total:2024-09-28, F:CIK320193:commercial_paper:2024-09-28, F:CIK320193:equity:2024-09-28, F:CIK320193:cash:2024-09-28, F:CIK320193:securities_current:2024-09-28, F:CIK320193:lt_debt_total:2025-09-27, F:CIK320193:commercial_paper:2025-09-27, F:CIK320193:equity:2025-09-27, F:CIK320193:cash:2025-09-27, F:CIK320193:securities_current:2025-09-27 | sources: sec_edgar
- [T65] `T:screen:320193:revenue_cagr_3y`: Apple Inc.: three-year revenue growth rate, fiscal year ending 2025-09-27 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK320193:revenue:2022-09-24, F:CIK320193:revenue:2025-09-27 | sources: sec_edgar
- [T66] `T:rank:927653:position`: McKESSON CORPORATION: position in the fundamental ranking | inputs: T:rank:927653:composite | sources: sec_edgar
- [T67] `T:rank:927653:composite`: McKESSON CORPORATION: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:927653:fcf_margin, T:screen:927653:operating_margin, T:screen:927653:revenue_cagr_3y, T:screen:927653:fcf_cagr_3y, T:screen:927653:fcf_conversion, T:screen:927653:sbc_to_revenue | sources: sec_edgar
- [T68] `T:screen:927653:fcf_margin`: McKESSON CORPORATION: free-cash-flow margin, fiscal year ending 2026-03-31 | formula: fcf / revenue | inputs: F:CIK927653:operating_cash_flow:2026-03-31, F:CIK927653:capex:2026-03-31, F:CIK927653:revenue:2026-03-31 | sources: sec_edgar
- [T69] `T:screen:927653:operating_margin`: McKESSON CORPORATION: operating margin, fiscal year ending 2026-03-31 | formula: operating_income / revenue | inputs: F:CIK927653:operating_income:2026-03-31, F:CIK927653:revenue:2026-03-31 | sources: sec_edgar
- [T70] `T:screen:927653:revenue_cagr_3y`: McKESSON CORPORATION: three-year revenue growth rate, fiscal year ending 2026-03-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK927653:revenue:2023-03-31, F:CIK927653:revenue:2026-03-31 | sources: sec_edgar
- [T71] `T:rank:731766:position`: UnitedHealth Group Incorporated: position in the fundamental ranking | inputs: T:rank:731766:composite | sources: sec_edgar
- [T72] `T:rank:731766:composite`: UnitedHealth Group Incorporated: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:731766:fcf_margin, T:screen:731766:operating_margin, T:screen:731766:revenue_cagr_3y, T:screen:731766:fcf_cagr_3y, T:screen:731766:fcf_conversion, T:screen:731766:share_change_yoy, T:screen:731766:sbc_to_revenue | sources: sec_edgar
- [T73] `T:screen:731766:fcf_margin`: UnitedHealth Group Incorporated: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK731766:operating_cash_flow:2025-12-31, F:CIK731766:capex:2025-12-31, F:CIK731766:revenue:2025-12-31 | sources: sec_edgar
- [T74] `T:screen:731766:operating_margin`: UnitedHealth Group Incorporated: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK731766:operating_income:2025-12-31, F:CIK731766:revenue:2025-12-31 | sources: sec_edgar
- [T75] `T:screen:731766:revenue_cagr_3y`: UnitedHealth Group Incorporated: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK731766:revenue:2022-12-31, F:CIK731766:revenue:2025-12-31 | sources: sec_edgar
- [T76] `T:rank:1140859:position`: Cencora, Inc.: position in the fundamental ranking | inputs: T:rank:1140859:composite | sources: sec_edgar
- [T77] `T:rank:1140859:composite`: Cencora, Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1140859:fcf_margin, T:screen:1140859:operating_margin, T:screen:1140859:revenue_cagr_3y, T:screen:1140859:fcf_cagr_3y, T:screen:1140859:fcf_conversion, T:screen:1140859:share_change_yoy, T:screen:1140859:sbc_to_revenue | sources: sec_edgar
- [T78] `T:screen:1140859:fcf_margin`: Cencora, Inc.: free-cash-flow margin, fiscal year ending 2025-09-30 | formula: fcf / revenue | inputs: F:CIK1140859:operating_cash_flow:2025-09-30, F:CIK1140859:capex:2025-09-30, F:CIK1140859:revenue:2025-09-30 | sources: sec_edgar
- [T79] `T:screen:1140859:operating_margin`: Cencora, Inc.: operating margin, fiscal year ending 2025-09-30 | formula: operating_income / revenue | inputs: F:CIK1140859:operating_income:2025-09-30, F:CIK1140859:revenue:2025-09-30 | sources: sec_edgar
- [T80] `T:screen:1140859:revenue_cagr_3y`: Cencora, Inc.: three-year revenue growth rate, fiscal year ending 2025-09-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1140859:revenue:2022-09-30, F:CIK1140859:revenue:2025-09-30 | sources: sec_edgar
- [T81] `T:rank:789019:position`: MICROSOFT CORPORATION: position in the fundamental ranking | inputs: T:rank:789019:composite | sources: sec_edgar
- [T82] `T:rank:789019:composite`: MICROSOFT CORPORATION: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:789019:fcf_margin, T:screen:789019:operating_margin, T:screen:789019:revenue_cagr_3y, T:screen:789019:fcf_cagr_3y, T:screen:789019:fcf_conversion, T:screen:789019:share_change_yoy, T:screen:789019:sbc_to_revenue | sources: sec_edgar
- [T83] `T:screen:789019:fcf_margin`: MICROSOFT CORPORATION: free-cash-flow margin, fiscal year ending 2026-06-30 | formula: fcf / revenue | inputs: F:CIK789019:operating_cash_flow:2026-06-30, F:CIK789019:capex:2026-06-30, F:CIK789019:revenue:2026-06-30 | sources: sec_edgar
- [T84] `T:screen:789019:operating_margin`: MICROSOFT CORPORATION: operating margin, fiscal year ending 2026-06-30 | formula: operating_income / revenue | inputs: F:CIK789019:operating_income:2026-06-30, F:CIK789019:revenue:2026-06-30 | sources: sec_edgar
- [T85] `T:screen:789019:revenue_cagr_3y`: MICROSOFT CORPORATION: three-year revenue growth rate, fiscal year ending 2026-06-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK789019:revenue:2023-06-30, F:CIK789019:revenue:2026-06-30 | sources: sec_edgar
- [T86] `T:rank:721371:position`: Cardinal Health, Inc.: position in the fundamental ranking | inputs: T:rank:721371:composite | sources: sec_edgar
- [T87] `T:rank:721371:composite`: Cardinal Health, Inc.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:721371:fcf_margin, T:screen:721371:operating_margin, T:screen:721371:revenue_cagr_3y, T:screen:721371:fcf_cagr_3y, T:screen:721371:fcf_conversion, T:screen:721371:sbc_to_revenue | sources: sec_edgar
- [T88] `T:screen:721371:fcf_margin`: Cardinal Health, Inc.: free-cash-flow margin, fiscal year ending 2026-06-30 | formula: fcf / revenue | inputs: F:CIK721371:operating_cash_flow:2026-06-30, F:CIK721371:capex:2026-06-30, F:CIK721371:revenue:2026-06-30 | sources: sec_edgar
- [T89] `T:screen:721371:operating_margin`: Cardinal Health, Inc.: operating margin, fiscal year ending 2026-06-30 | formula: operating_income / revenue | inputs: F:CIK721371:operating_income:2026-06-30, F:CIK721371:revenue:2026-06-30 | sources: sec_edgar
- [T90] `T:screen:721371:revenue_cagr_3y`: Cardinal Health, Inc.: three-year revenue growth rate, fiscal year ending 2026-06-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK721371:revenue:2023-06-30, F:CIK721371:revenue:2026-06-30 | sources: sec_edgar
- [T91] `T:rank:909832:position`: COSTCO WHOLESALE CORP /NEW: position in the fundamental ranking | inputs: T:rank:909832:composite | sources: sec_edgar
- [T92] `T:rank:909832:composite`: COSTCO WHOLESALE CORP /NEW: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:909832:fcf_margin, T:screen:909832:operating_margin, T:screen:909832:revenue_cagr_3y, T:screen:909832:fcf_cagr_3y, T:screen:909832:fcf_conversion, T:screen:909832:share_change_yoy, T:screen:909832:sbc_to_revenue | sources: sec_edgar
- [T93] `T:screen:909832:fcf_margin`: COSTCO WHOLESALE CORP /NEW: free-cash-flow margin, fiscal year ending 2026-08-30 | formula: fcf / revenue | inputs: F:CIK909832:operating_cash_flow:2026-08-30, F:CIK909832:capex:2026-08-30, F:CIK909832:revenue:2026-08-30 | sources: sec_edgar
- [T94] `T:screen:909832:operating_margin`: COSTCO WHOLESALE CORP /NEW: operating margin, fiscal year ending 2026-08-30 | formula: operating_income / revenue | inputs: F:CIK909832:operating_income:2026-08-30, F:CIK909832:revenue:2026-08-30 | sources: sec_edgar
- [T95] `T:screen:909832:revenue_cagr_3y`: COSTCO WHOLESALE CORP /NEW: three-year revenue growth rate, fiscal year ending 2026-08-30 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK909832:revenue:2023-09-03, F:CIK909832:revenue:2026-08-30 | sources: sec_edgar
- [T96] `T:rank:64803:position`: CVS HEALTH CORPORATION: position in the fundamental ranking | inputs: T:rank:64803:composite | sources: sec_edgar
- [T97] `T:rank:64803:composite`: CVS HEALTH CORPORATION: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:64803:fcf_margin, T:screen:64803:operating_margin, T:screen:64803:revenue_cagr_3y, T:screen:64803:fcf_cagr_3y, T:screen:64803:fcf_conversion, T:screen:64803:share_change_yoy, T:screen:64803:sbc_to_revenue | sources: sec_edgar
- [T98] `T:screen:64803:fcf_margin`: CVS HEALTH CORPORATION: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK64803:operating_cash_flow:2025-12-31, F:CIK64803:capex:2025-12-31, F:CIK64803:revenue:2025-12-31 | sources: sec_edgar
- [T99] `T:screen:64803:operating_margin`: CVS HEALTH CORPORATION: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK64803:operating_income:2025-12-31, F:CIK64803:revenue:2025-12-31 | sources: sec_edgar
- [T100] `T:screen:64803:revenue_cagr_3y`: CVS HEALTH CORPORATION: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK64803:revenue:2022-12-31, F:CIK64803:revenue:2025-12-31 | sources: sec_edgar
- [T101] `T:rank:34088:position`: Exxon Mobil Corporation: position in the fundamental ranking | inputs: T:rank:34088:composite | sources: sec_edgar
- [T102] `T:rank:34088:composite`: Exxon Mobil Corporation: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:34088:fcf_margin, T:screen:34088:revenue_cagr_3y, T:screen:34088:fcf_cagr_3y, T:screen:34088:fcf_conversion, T:screen:34088:share_change_yoy | sources: sec_edgar
- [T103] `T:screen:34088:fcf_margin`: Exxon Mobil Corporation: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK34088:operating_cash_flow:2025-12-31, F:CIK34088:capex:2025-12-31, F:CIK34088:revenue:2025-12-31 | sources: sec_edgar
- [T104] `T:screen:34088:revenue_cagr_3y`: Exxon Mobil Corporation: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK34088:revenue:2022-12-31, F:CIK34088:revenue:2025-12-31 | sources: sec_edgar
- [T105] `T:rank:1156039:position`: ELEVANCE HEALTH, INC.: position in the fundamental ranking | inputs: T:rank:1156039:composite | sources: sec_edgar
- [T106] `T:rank:1156039:composite`: ELEVANCE HEALTH, INC.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1156039:fcf_margin, T:screen:1156039:operating_margin, T:screen:1156039:roic_approx, T:screen:1156039:revenue_cagr_3y, T:screen:1156039:fcf_cagr_3y, T:screen:1156039:fcf_conversion, T:screen:1156039:share_change_yoy, T:screen:1156039:sbc_to_revenue | sources: sec_edgar
- [T107] `T:screen:1156039:fcf_margin`: ELEVANCE HEALTH, INC.: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1156039:operating_cash_flow:2025-12-31, F:CIK1156039:capex:2025-12-31, F:CIK1156039:revenue:2025-12-31 | sources: sec_edgar
- [T108] `T:screen:1156039:operating_margin`: ELEVANCE HEALTH, INC.: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1156039:operating_income:2025-12-31, F:CIK1156039:revenue:2025-12-31 | sources: sec_edgar
- [T109] `T:screen:1156039:roic_approx`: ELEVANCE HEALTH, INC.: return on invested capital (approximation), fiscal year ending 2025-12-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1156039:operating_income:2025-12-31, F:CIK1156039:income_tax:2025-12-31, F:CIK1156039:pretax_income:2025-12-31, F:CIK1156039:lt_debt_total:2024-12-31, F:CIK1156039:short_term_borrowings:2024-12-31, F:CIK1156039:equity:2024-12-31, F:CIK1156039:cash:2024-12-31, F:CIK1156039:securities_current:2024-12-31, F:CIK1156039:lt_debt_total:2025-12-31, F:CIK1156039:short_term_borrowings:2025-12-31, F:CIK1156039:equity:2025-12-31, F:CIK1156039:cash:2025-12-31, F:CIK1156039:securities_current:2025-12-31 | sources: sec_edgar
- [T110] `T:screen:1156039:revenue_cagr_3y`: ELEVANCE HEALTH, INC.: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1156039:revenue:2022-12-31, F:CIK1156039:revenue:2025-12-31 | sources: sec_edgar
- [T111] `T:rank:1071739:position`: Centene Corporation: position in the fundamental ranking | inputs: T:rank:1071739:composite | sources: sec_edgar
- [T112] `T:rank:1071739:composite`: Centene Corporation: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1071739:fcf_margin, T:screen:1071739:operating_margin, T:screen:1071739:revenue_cagr_3y, T:screen:1071739:fcf_cagr_3y, T:screen:1071739:fcf_conversion, T:screen:1071739:share_change_yoy, T:screen:1071739:sbc_to_revenue | sources: sec_edgar
- [T113] `T:screen:1071739:fcf_margin`: Centene Corporation: free-cash-flow margin, fiscal year ending 2025-12-31 | formula: fcf / revenue | inputs: F:CIK1071739:operating_cash_flow:2025-12-31, F:CIK1071739:capex:2025-12-31, F:CIK1071739:revenue:2025-12-31 | sources: sec_edgar
- [T114] `T:screen:1071739:operating_margin`: Centene Corporation: operating margin, fiscal year ending 2025-12-31 | formula: operating_income / revenue | inputs: F:CIK1071739:operating_income:2025-12-31, F:CIK1071739:revenue:2025-12-31 | sources: sec_edgar
- [T115] `T:screen:1071739:revenue_cagr_3y`: Centene Corporation: three-year revenue growth rate, fiscal year ending 2025-12-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1071739:revenue:2022-12-31, F:CIK1071739:revenue:2025-12-31 | sources: sec_edgar
- [T116] `T:rank:1618921:position`: WALGREENS BOOTS ALLIANCE, INC.: position in the fundamental ranking | inputs: T:rank:1618921:composite | sources: sec_edgar
- [T117] `T:rank:1618921:composite`: WALGREENS BOOTS ALLIANCE, INC.: fundamental composite score (mean direction-aware percentile) | inputs: T:screen:1618921:fcf_margin, T:screen:1618921:operating_margin, T:screen:1618921:roic_approx, T:screen:1618921:revenue_cagr_3y, T:screen:1618921:fcf_conversion, T:screen:1618921:sbc_to_revenue | sources: sec_edgar
- [T118] `T:screen:1618921:fcf_margin`: WALGREENS BOOTS ALLIANCE, INC.: free-cash-flow margin, fiscal year ending 2024-08-31 | formula: fcf / revenue | inputs: F:CIK1618921:operating_cash_flow:2024-08-31, F:CIK1618921:capex:2024-08-31, F:CIK1618921:revenue:2024-08-31 | sources: sec_edgar
- [T119] `T:screen:1618921:operating_margin`: WALGREENS BOOTS ALLIANCE, INC.: operating margin, fiscal year ending 2024-08-31 | formula: operating_income / revenue | inputs: F:CIK1618921:operating_income:2024-08-31, F:CIK1618921:revenue:2024-08-31 | sources: sec_edgar
- [T120] `T:screen:1618921:roic_approx`: WALGREENS BOOTS ALLIANCE, INC.: return on invested capital (approximation), fiscal year ending 2024-08-31 | formula: operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current | inputs: F:CIK1618921:operating_income:2024-08-31, F:CIK1618921:income_tax:2024-08-31, F:CIK1618921:pretax_income:2024-08-31, F:CIK1618921:lt_debt_total:2023-08-31, F:CIK1618921:short_term_borrowings:2023-08-31, F:CIK1618921:equity:2023-08-31, F:CIK1618921:cash:2023-08-31, F:CIK1618921:securities_current:2023-08-31, F:CIK1618921:lt_debt_total:2024-08-31, F:CIK1618921:short_term_borrowings:2024-08-31, F:CIK1618921:equity:2024-08-31, F:CIK1618921:cash:2024-08-31, F:CIK1618921:securities_current:2024-08-31 | sources: sec_edgar
- [T121] `T:screen:1618921:revenue_cagr_3y`: WALGREENS BOOTS ALLIANCE, INC.: three-year revenue growth rate, fiscal year ending 2024-08-31 | formula: (revenue_end/revenue_start)^(1/3)-1 | inputs: F:CIK1618921:revenue:2021-08-31, F:CIK1618921:revenue:2024-08-31 | sources: sec_edgar
- [E1] `E:source_status:us_treasury`: E:source_status:us_treasury
- [E2] `E:source_status:ecb_eurofxref`: E:source_status:ecb_eurofxref
- [E3] `E:missing:news`: E:missing:news
- [E4] `E:missing:prices`: E:missing:prices
- [E5] `E:missing:portfolio`: E:missing:portfolio
- [E6] `E:ranking:rule`: E:ranking:rule
- [T122] `T:screen:1467858:fcf_conversion`: GENERAL MOTORS COMPANY: free cash flow relative to net income, fiscal year ending 2025-12-31 | formula: fcf / net_income | inputs: F:CIK1467858:operating_cash_flow:2025-12-31, F:CIK1467858:capex:2025-12-31, F:CIK1467858:net_income:2025-12-31 | sources: sec_edgar
- [T123] `T:screen:1467858:fcf_cagr_3y`: GENERAL MOTORS COMPANY: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31 | formula: (fcf_end/fcf_start)^(1/3)-1 | inputs: F:CIK1467858:operating_cash_flow:2022-12-31, F:CIK1467858:capex:2022-12-31, F:CIK1467858:operating_cash_flow:2025-12-31, F:CIK1467858:capex:2025-12-31 | sources: sec_edgar
- [T124] `T:screen:1467858:share_change_yoy`: GENERAL MOTORS COMPANY: year-on-year change in share count (lower = less dilution), fiscal year ending 2025-12-31 | formula: shares_t / shares_{t-1} - 1 | inputs: F:CIK1467858:shares_outstanding:2024-12-31, F:CIK1467858:shares_outstanding:2025-12-31 | sources: sec_edgar
- [E7] `E:company:1467858`: E:company:1467858
- [E8] `E:universe:rule`: E:universe:rule
- [T125] `T:screen:1326801:sbc_to_revenue`: Meta Platforms, Inc.: share-based compensation relative to revenue, fiscal year ending 2025-12-31 | formula: sbc / revenue | inputs: F:CIK1326801:sbc:2025-12-31, F:CIK1326801:revenue:2025-12-31 | sources: sec_edgar
- [T126] `T:screen:1652044:sbc_to_revenue`: Alphabet Inc.: share-based compensation relative to revenue, fiscal year ending 2025-12-31 | formula: sbc / revenue | inputs: F:CIK1652044:sbc:2025-12-31, F:CIK1652044:revenue:2025-12-31 | sources: sec_edgar
- [E9] `E:company:1326801`: E:company:1326801
- [E10] `E:company:1652044`: E:company:1652044
- [E11] `E:company:1618921`: E:company:1618921
- [E12] `E:company:104169`: E:company:104169
- [E13] `E:company:909832`: E:company:909832
- [E14] `E:company:789019`: E:company:789019
- [E15] `E:company:927653`: E:company:927653
- [T127] `T:screen:1326801:fcf_cagr_3y`: Meta Platforms, Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31 | formula: (fcf_end/fcf_start)^(1/3)-1 | inputs: F:CIK1326801:operating_cash_flow:2022-12-31, F:CIK1326801:capex:2022-12-31, F:CIK1326801:operating_cash_flow:2025-12-31, F:CIK1326801:capex:2025-12-31 | sources: sec_edgar
- [T128] `T:screen:1652044:fcf_cagr_3y`: Alphabet Inc.: three-year free-cash-flow growth rate, fiscal year ending 2025-12-31 | formula: (fcf_end/fcf_start)^(1/3)-1 | inputs: F:CIK1652044:operating_cash_flow:2022-12-31, F:CIK1652044:capex:2022-12-31, F:CIK1652044:operating_cash_flow:2025-12-31, F:CIK1652044:capex:2025-12-31 | sources: sec_edgar
- [T129] `T:screen:64803:fcf_conversion`: CVS HEALTH CORPORATION: free cash flow relative to net income, fiscal year ending 2025-12-31 | formula: fcf / net_income | inputs: F:CIK64803:operating_cash_flow:2025-12-31, F:CIK64803:capex:2025-12-31, F:CIK64803:net_income:2025-12-31 | sources: sec_edgar
- [T130] `T:screen:721371:fcf_conversion`: Cardinal Health, Inc.: free cash flow relative to net income, fiscal year ending 2026-06-30 | formula: fcf / net_income | inputs: F:CIK721371:operating_cash_flow:2026-06-30, F:CIK721371:capex:2026-06-30, F:CIK721371:net_income:2026-06-30 | sources: sec_edgar
- [T131] `T:screen:1140859:fcf_conversion`: Cencora, Inc.: free cash flow relative to net income, fiscal year ending 2025-09-30 | formula: fcf / net_income | inputs: F:CIK1140859:operating_cash_flow:2025-09-30, F:CIK1140859:capex:2025-09-30, F:CIK1140859:net_income:2025-09-30 | sources: sec_edgar
- [T132] `T:screen:1071739:fcf_conversion`: Centene Corporation: free cash flow relative to net income, fiscal year ending 2025-12-31 | formula: fcf / net_income | inputs: F:CIK1071739:operating_cash_flow:2025-12-31, F:CIK1071739:capex:2025-12-31, F:CIK1071739:net_income:2025-12-31 | sources: sec_edgar
- [E16] `E:company:1549802`: E:company:1549802
- [E17] `E:source_status:yahoo_chart`: E:source_status:yahoo_chart
- [E18] `E:source_status:stooq`: E:source_status:stooq
- [E19] `E:source_status:fred`: E:source_status:fred
- [E20] `E:source_status:sec_edgar`: E:source_status:sec_edgar
- [E21] `E:gate:forecast`: E:gate:forecast
- [E22] `E:missing:nulls`: E:missing:nulls
- [T133] `forecast:rates_10y_above`: DF-RATES/1 forecast; registry record FC:UST10Y:above_latest:2026-10-28:v1; baseline random walk: p = 0.5; method {'positive_changes': 138, 'windows': 185, 'horizon_rows': 21, 'smoothing': 'Laplace (k+1)/(n+2)', 'caveat': 'overlapping windows; heuristic with no evidence of skill; exercises the learning loop'}
- [T134] `forecast:fx_eurusd_interval80`: DF-FX/1 forecast; registry record FC:EURUSD:interval80:2026-10-28:v1; baseline min-max range of the pinned 90-day ECB window; method {'daily_log_change_stdev': 0.0028313404777468533, 'observations': 64, 'horizon_rows': 21, 'z': 1.2815515655446004, 'caveat': 'zero-drift lognormal from short realised volatility; no evidence of skill'}

## Appendix B: claim types

- `observed_fact`: Directly reported by a primary source (e.g. a 10-K fact). Needs source_refs to fact/observation evidence.
- `source_reported_estimate`: An estimate published by a source (e.g. management guidance). Needs source_refs.
- `model_derived_estimate`: Output of a deterministic model run by our tools (e.g. DCF). Needs value_refs to tool outputs.
- `assumption`: A chosen input, not a fact (e.g. equity risk premium). Needs source_refs to an assumption evidence item.
- `interpretation`: Analyst reasoning over evidence. Needs source_refs or derived_from; never presented as fact.
- `recommendation`: Research-process recommendation only (Coordinator). Never a trade instruction; the owner decides.
- `unknown`: Explicitly not known / not determinable from the evidence. Needs unknown_reason.
