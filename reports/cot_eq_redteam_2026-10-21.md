# Red team — COTEQ (2026-10-21)

Generated 2026-10-21T01:48:17+01:00 (Lisbon), code `ccd4b39`. Rule (pre-declared): eligible else best WF NW t; target(s): H-COTEQ3-emerging.

| hypothesis | WF ann (t) | extra 1-month lag | costs ×3 | block-shuffle placebo p | OOS years positive |
|---|---|---|---|---|---|
| H-COTEQ3-emerging | +1.50% (0.98) | +2.21% | +1.44% | 0.285 | 39% |

Per grid point (full dev sample, net 2 bp):

| grid | ann | RW p | 2001-11 | 2012-23 | active months |
|---|---|---|---|---|---|
| `{"cat": "noncomm", "w": 3}` | +0.20% | 1.000 | +0.00% | +0.39% | 121 |
| `{"cat": "noncomm", "w": 5}` | +0.66% | 0.999 | +0.00% | +1.27% | 102 |
| `{"cat": "lev_money", "w": 3}` | -0.94% | 1.000 | +0.00% | -1.80% | 121 |
| `{"cat": "lev_money", "w": 5}` | +0.48% | 0.999 | +0.00% | +0.93% | 102 |
| `{"cat": "asset_mgr", "w": 3}` | +1.83% | 0.785 | +0.00% | +3.52% | 121 |
| `{"cat": "asset_mgr", "w": 5}` | +0.84% | 0.975 | +0.00% | +1.62% | 102 |

IC sanity: the yearly rank-IC column uses only months with s ≠ 0 and years with ≥ 6 such months and both signs; hypotheses with < 10 usable years: H-COTEQ1-usa (2), H-COTEQ1-jpn (2), H-COTEQ1-emerging (0). Those IC values (e.g. COTEQ1-jpn +0.248 on few years) are not informative; IC was never a gate.

Note: OOS-years-positive counts years with no signal (e.g. EM before ~2014) as not positive.

Verdict: nothing to promote; the red team is recorded for completeness (no hypothesis passed the gates).
