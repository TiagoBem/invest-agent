# Study: 21-business-day direction of US Treasury par yields — purged CV (2026-10-20)

Generated 2026-10-20T21:04:25+01:00 (Lisbon), code 6d94220. Standalone study; not part of the daily routine.
Data: U.S. Treasury daily par yield curve CSVs 2016–2026 (CC0), pinned in `studies/data/snapshots`.

**Status: exploratory, retrospective.** Declared in `studies/experiments.jsonl` immediately before the run (not pre-registered weeks ahead). Purged CV is *not* forward out-of-sample evidence; the forward hold-out is a single look with overlapping 21-day labels, so its effective sample is roughly n/21. Nothing here is a trading signal or a recommendation.

Acceptance rule: accept a model only if (a) purged-CV mean Brier difference vs coin < 0 with the 90% block-bootstrap CI upper bound < 0 AND (b) the single forward hold-out mean Brier difference < 0. Otherwise: no evidence of skill.

| series | model vs coin | CV mean ΔBrier | CV 90% CI | hold-out ΔBrier (n) | accepted |
|---|---|---|---|---|---|
| 2Yr | base_rate | +0.0129 | [+0.0080, +0.0173] | -0.0083 (220) | no |
| 2Yr | sign_conditional | +0.0044 | [-0.0028, +0.0107] | -0.0047 (220) | no |
| 10Yr | base_rate | +0.0042 | [+0.0010, +0.0070] | -0.0090 (220) | no |
| 10Yr | sign_conditional | +0.0041 | [+0.0008, +0.0071] | -0.0101 (220) | no |

ΔBrier < 0 means the model beat the coin. Folds, per-fold losses and CIs are in the JSON next to this file.
Trials disclosed: 4 (all recorded in the registry).

- 2Yr: 2657 samples 2016-02-04–2026-09-18, share of 'higher in 21 days' = 0.537
- 10Yr: 2657 samples 2016-02-04–2026-09-18, share of 'higher in 21 days' = 0.539
