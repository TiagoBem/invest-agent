# SEC corporate-event datasets (20 Oct 2026)

Built from SEC public-domain data (contract `sec_edgar`); stored outside git under `/workspace/data-cache/sec/` with sha256 in `reports/data_vintages/sec_form345_2026-10-20.json` and `sec_derived_2026-10-20.json`. Fetch: 83 quarterly Insider Transactions Data Sets (2006q1–2026q3), one GET each, ≥ 1.2 s apart, declared User-Agent; companyfacts bulk (one GET, earlier).

| dataset | rows | PIT availability | content |
|---|---|---|---|
| `insider_events_v1` | 900,998 issuer × filing-date events (286,698 with open-market purchases) | filing date + 1 day 00:00 UTC (data sets carry the filing date, not the acceptance time) | Form 4/4A, codes P (acquired) and S (disposed): number of buy/sell filings, USD value, officer/director buyer flags, earliest transaction date. No insider names/addresses stored. |
| `corporate_events_v1` | 43,763 firm-years | 10-K filing date + 1 day | buyback intensity (repurchases / assets), net share issuance (ln cover-page shares vs one year earlier) |

Return tests H-EV1..H-EV5 are pre-registered with status **blocked** (no licensed price source). Limitations: Form 4 filings before 2006 not covered; ticker symbols are as reported on the filing (no historical mapping — OpenFIGI could resolve later); amendments (4/A) flagged, not de-duplicated.
