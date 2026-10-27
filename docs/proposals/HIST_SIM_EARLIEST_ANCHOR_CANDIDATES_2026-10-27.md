# Earliest anchor: locked 27 Oct 2026

**Decision (ORQ, locked):** the simulation clock starts **1979-01-02**. That is the first US trading session after GDELT 1.0's nominal first day (1979-01-01 was a Monday and a US holiday). Reduced mode runs until **2016-12-11**. Full mode (IEX single-name bars allowed) starts **2016-12-12**.

This note replaces a longer candidate search. No stronger free source that is both licensed in this repo and point-in-time was found for news before GDELT. FRED, Yahoo, Stooq, Tiingo, Ken French and Shiller stay blocked.

## What "1979" does and does not mean

GDELT 1.0 **event dates** begin in 1979. The **release stamp is not the event date**.

Measured on the local file `1979.zip` (14,276,482 bytes; not a new URL probe): every parsed row has SQLDATE in 1979 and DATEADDED in **2013-02-03** or **2013-02-06**. The runner's publication rule, locked with the owner, is:

- publication = 00:00 UTC on the calendar day **after DATEADDED**
- SQLDATE is the event day only
- a row with no DATEADDED is dropped
- the 1979 clock therefore does **not** see these rows; they become visible on **2013-02-04** and **2013-02-07**

So 1979-01-02 is the start of the **clock**, not a claim that a live news feed existed that morning. Weeks before the release carry an explicit `gdelt_unpublished` gap. Counts are not filled with zeros and are not invented.

The HTTP `Last-Modified` on that zip is 2014-02-16 (a later rehost). The locked rule uses DATEADDED + 1 day, which is earlier than that rehost stamp. Both facts are recorded so the cut can be tightened later without rewriting history silently.

## Channels by decade (what this runner can actually load)

| Decade | US market (JKP `usa`/`mkt`, month-end + 1 day) | CPI-U NSA (BLS, month+2, if the fetch succeeds) | Treasury 10y par yield | ECB EURUSD | GDELT visible (DATEADDED+1) | IEX single names |
|---|---|---|---|---|---|---|
| 1970s | yes from 1926, so yes | only if BLS returned data | no (CSV empty before 1990; not taken from FRED) | no (euro reference rates from 1999) | no | no |
| 1980s | yes | if fetched | no | no | no | no |
| 1990s | yes | if fetched | from 1990 if fetched | from 1999 if fetched | no | no |
| 2000s | yes (reference checkpoint) | if fetched | yes if fetched | yes if fetched | no until 2013-02-04 | no |
| 2010s | yes | if fetched | yes if fetched | yes if fetched | 1979 sample only, from 2013-02-04; not a live 2010s feed | from 2016-12-12 **allowed**, bars not loaded |
| 2020s | through the vintage's last month (file ends 2025-12) | if fetched | through the fetched year | if fetched | sample does not contain 2020s event days | allowed, bars not loaded |

JKP is the approved US index/factor file (CC BY-NC 4.0). Characteristic-factor portfolios are not used: their definitions are ex post. Only the US market excess return is in the packet, with the repo's existing "available the day after month-end" rule.

The 6.5 GB GDELT master (1979–2013) and the daily files from 2013-04-01 onward are **not** required to start the weekly path. They are a later stream. Until they are aggregated, news after the 1979 sample is a gap.

## 2000 checkpoint

2000 stays inside reduced mode. It is a labeled week on the same grid (`checkpoint_2000_as_of` in the progress file), not a second clock.
