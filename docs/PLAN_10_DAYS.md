# 10-day plan: 19–28 October 2026

> Superseded for the multi-asset phase by `docs/IMPLEMENTATION_ROADMAP.md` (19 Oct, afternoon). Kept for traceability.

Rules for every day: zero cost, public keyless data only, no trading or broker access, nothing in `/workspace/invest-research` changes while the pilot runs (20–26 Oct). Every deliverable is a commit in `/workspace/invest-agent` with passing tests. "Done" means its acceptance criteria are checked, not just written.

## Blockers and dependencies (known now)
| # | Blocker | Affects | Mitigation in this plan |
|---|---|---|---|
| B1 | **No validated free price source.** Yahoo works but is unofficial; Stooq serves a JS bot challenge; the Nasdaq API times out with an honest User-Agent; Alpha Vantage/FMP need sign-up keys. | Valuation vs price, multiples, any forecast scoring | Day 6: add a `user_supplied` price input (e.g. Tiago reads the quote from his broker) with provenance. Keep Yahoo flagged. |
| B2 | **FRED terms** (read 2026-10-19) prohibit storing/caching/archiving FRED content and its use "in connection with" AI systems. Both repos store FRED CSV snapshots. | Risk-free rate input; the pilot also stores FRED snapshots | Day 2: switch the risk-free rate to the US Treasury daily par yield curve (US-government data; tested 200 OK). **Tiago decides** whether to purge stored FRED snapshots (history rewrite, so his approval is needed) and whether the pilot keeps FRED after 26 Oct. |
| B3 | **Non-US fundamentals.** SEC covers US filers only. ESEF via filings.xbrl.org is reachable, but IFRS mapping is untested and coverage is incomplete (e.g. Germany and Ireland are missing per the site). | "Global" scope | Day 7 spike on one EU/PT issuer; failure is an acceptable, documented outcome. |
| B4 | **Assumptions not reviewed.** `A:AAPL:v1` is a Grok Bot draft. | Any valuation conclusion | Day 4: Tiago reviews. Changes become `v2` (a new file plus a superseding registry record), never edits. |
| B5 | **Annual data only.** The AAPL FY ended 2025-09-27. The FY2026 10-K is probably due around late Oct / early Nov (*inference*). | Recency of the analysis | Day 3 adds TTM. If the 10-K lands before Day 10, re-run and register `v2` superseding `v1`. This is a real point-in-time test. |
| B6 | **No text understanding yet.** Item 1/1A/7 and 8-K are not parsed; qualitative sections are thin by design. | Report usefulness | Day 9: filing-event listing. LLM-based text analysis waits for a measured-quota decision. |

## Day-by-day
| Day | Date | Deliverable | Acceptance criteria | Depends on |
|---|---|---|---|---|
| 1 | Mon 19 | **D1 company pipeline (AAPL)**: snapshots, point-in-time facts, quality checks, metrics, DCF/reverse-DCF/multiples, cited report, registry with analysis + honest forecast placeholder; docs | Report lints with 0 uncited numbers and 0 unknown URLs; registry and manifest verify; full test suite passes; re-analysis reproduces the registered core hash. **Done**, see VALIDATION_STATUS. | — |
| 2 | Tue 20 | **Done early on 19 Oct (d88257a)**: Risk-free from US Treasury par yield curve (primary), FRED only as a non-stored cross-check; record the difference | Parser plus fixture tests; report cites Treasury; the 10y difference vs DGS10 is logged; no FRED bytes written by the new code path | B2 |
| 3 | Wed 21 | TTM fundamentals from 10-Q year-to-date facts: TTM = FY + YTD(current) − YTD(prior) | Hand-checked fixture test; AAPL TTM revenue/FCF reconcile to filed 10-Q values; report shows TTM next to FY with refs; point-in-time preserved (filed ≤ as_of) | — |
| 4 | Thu 22 | Sensitivity grid (discount rate × terminal growth), SBC treatment table; **Tiago's assumption review session** | Grid values cited and tested on a hand case; any assumption change → `A:AAPL:v2` + registry `v2` superseding `v1` | B4 (needs Tiago) |
| 5 | Fri 23 | Generality: second US company with different fiscal year/tags (Tiago picks; default proposal: a June fiscal-year company) | Runs with **no ticker-specific code**; any fix is general and tested; quality checks have 0 unexplained fails | Tiago's pick (optional) |
| 6 | Sat 24 | Price provenance: `user_supplied` price input (value, time, source, screenshot hash) + cross-check logic; decision memo on Yahoo | Report shows the cross-check status from a real second source when supplied; tests for disagreement > 1% | B1 (needs Tiago for real quotes) |
| 7 | Sun 25 | Non-US spike: one ESEF filing via filings.xbrl.org xBRL-JSON → IFRS concept map for revenue, net income, OCF, capex, equity | Facts extracted with provenance for at least two years, **or** a written failure analysis; no invented values | B3 |
| 8 | Mon 26 | Forecast evaluation: `evaluation` records appended for due forecasts (tested on fixtures); scoring only where a probability/interval exists | Tamper-evident append; fixture forecast scored by hand-checked Brier; real placeholder stays unscored (null reason) | — |
| 9 | Tue 27 | **Pilot day-7 evaluation** (in the pilot repo, read-only evaluator) + decision memo; filing-event lister (new 10-K/10-Q/8-K since the last snapshot) | Pilot memo with pass/fail per criterion; lister tested on the submissions fixture | Pilot ended 26 Oct |
| 10 | Wed 28 | Consolidation: freeze baseline `m0.1.x`, update VALIDATION_STATUS, propose (not perform) the pilot↔agent merge, define the report-quality rubric for later single- vs multi-agent comparison | Rubric written with measurable items; merge proposal awaiting Tiago's approval | Days 1–9 |

## Explicitly out of scope for these 10 days
Live or paper trading, broker connections, paid data, new accounts or API keys, scheduling new routines (unless Tiago asks), automatic methodology changes, multi-agent LLM orchestration.
