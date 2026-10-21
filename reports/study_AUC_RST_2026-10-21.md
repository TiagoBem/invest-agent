# Pending hypotheses run now: H-AUC and H-RST (2026-10-21)

Generated 2026-10-21T01:50:26+01:00 (Lisbon), code `7eba308`; specs registered in plan `PENDING-2026-10-21` before this code was written. Not run: H-NT (EDGAR full-index not fetched), H-GD1 (taxonomy/history), H-F2REV (no historical 8-K panel; vault).

## H-AUC — weak Treasury auctions (bid-to-cover < trailing 8 mean) → 5-day yield drift

Source: FiscalData auctions_query (public domain), auctions 2010-01..2023-12 only; outcome from the Treasury par curve. 1043 note/bond auctions (TIPS/FRN excluded), 536 weak.

- Weak − strong mean 5-day yield change: **-0.01 bp** (month-clustered t -0.02, 168 clusters); unconditional mean -0.84 bp.
- Subperiods: 2010-2016: +1.62 bp (t 1.48); 2017-2023: -1.49 bp (t -1.27)
- By tenor (weak − strong, bp): 10Yr +0.4 (n 170), 20Yr -4.4 (n 37), 2Yr -2.2 (n 158), 30Yr +1.4 (n 168), 3Yr +1.1 (n 167), 5Yr -1.6 (n 166), 7Yr +1.6 (n 177)
- Verdict: **not supported** (gate: diff > 0, t > 2, same sign in both subperiods).

## H-RST — prior 10-K/A (restatement proxy) → larger F1-M3 absolute errors

| target | years | mean |e| diff (amended − not) | years positive | t | p Holm | n amended / not | supported |
|---|---|---|---|---|---|---|---|---|
| rev | 11 | +0.0168 | 10/11 | 5.71 | 0.0002 | 3597 / 18363 | True |
| eps | 11 | +0.0251 | 8/11 | 2.27 | 0.0232 | 2826 / 14193 | True |

Caveats: H-AUC uses bid-to-cover, not auction tails (when-issued yields unavailable); the end-of-day curve already contains the same-day reaction. H-RST: a 10-K/A with annual revenue/EPS facts is only a proxy for a restatement; amended firms differ in size/age (no matching); accuracy statement only, no price or trading implication.
