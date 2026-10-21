# Continuous learning: what exists vs what is designed (updated 2026-10-20)

**20 Oct update:** `agent/learning/` implements maturity rule mat/1 (settle 1 day, grace 7), outcome statuses
(observed/missing/ambiguous; unvalidated source → ambiguous), scoring vs machine-readable baselines (Brier, log loss,
interval score, pinball, CRPS, directional), diagnosis records, pre-registered chronological experiments (one look,
paired bootstrap CI, must beat the baseline), promotion (needs a passed result), activation (needs `approved_by`),
rollback as a new record, a monitor that recommends but never auto-rolls back, and PIT memory recalled into packets.
Wired: `daily` runs `evaluate_due` with an official outcome resolver (Treasury/ECB) each run; `research` recalls
memory. Real forecasts: `FC:UST10Y:above_latest:2026-10-20:v1`, `FC:EURUSD:interval80:2026-10-20:v1` (evaluation
date 2026-11-19). **No forecast has matured; no learning is claimed.**


**No learning has happened yet.** No real forecast has matured or been scored, no prompt or model has been changed because of measured results, and nothing in the system adapts itself. Statements below are labelled *exists* (code + tests) or *designed* (not built).

| Piece | State | Where |
|---|---|---|
| Pre-registered forecasts (forecast/2) with cutoff, baseline, scoring method, versions | exists | `agent/registry.py`, `docs/FORECAST_EVALUATION.md` |
| Forecast abstention records with reasons | exists (1 real: `FCA:AAPL:agent_research:v1`) | `register_forecast_abstention` |
| Scoring metrics (Brier, log loss, calibration, directional, coverage, Wilson CI) | exists | `agent/evaluation/metrics.py` |
| Agent run records with spec/prompt versions and replay fixtures | exists (1 real run) | `research/`, registry |
| Forecast lifecycle (open → due → scored / unscorable), Brier skill and directional accuracy vs the pre-registered baseline (verdict inconclusive below n = 30), descriptive error categories and bias, PIT-filtered memory retrieval | exists as pure functions, hand-checked on synthetic data (`tests/test_lifecycle.py`, 6 tests). **Not wired** to the registry or to agent packets | `agent/evaluation/lifecycle.py` |
| Feeding past errors back into packets ("memory") | designed: only records available before the new run's cutoff may enter, labelled as past evaluations, never as facts | M2 |
| Controlled comparison of prompt/spec versions | designed | M6 |
| Automatic adoption of a better version | **will not be built**: adoption is a manual decision by Tiago, recorded in an ADR | — |

Minimum evidence before any "the system improved" claim: a pre-registered comparison, at least about 30 scored forecasts per question type, CIs reported, and a baseline beaten out of sample.

## Real-registry wiring (20 Oct 2026, ~20:50 Lisbon)

- `python -m agent learning declare` pre-registered, in the REAL `learning/learning.jsonl` (entries 2–3), before any
  test case exists: `EXP-DF-RATES-1-vs-RW` (DF-RATES/1 vs p = 0.5, Brier) and `EXP-DF-FX-1-vs-RANGE` (DF-FX/1 vs the
  90-day band, interval score). Test window starts 2026-10-21 00:00 Lisbon; the 20 Oct forecasts are excluded.
- Cases are NON-OVERLAPPING (≥ 30 days apart) because daily 30-day forecasts overlap; `min_n` = 12 such cases.
  Earliest possible evaluation: after the 12th non-overlapping case matures (≈ late 2027). Until then
  `learning evaluate-ready` does nothing ("0/12 cases"). One look per experiment (enforced).
- Chain: daily run registers forecasts → `evaluate_due` (official resolver, each daily run) scores matured forecasts
  and their baselines → `learning status` builds cases → `evaluate-ready` (one look) → `promote` (only if passed) →
  `activate` (needs Tiago's approval) → `monitor` / `rollback` (append-only). Plumbing test:
  `tests/test_learning_real.py` (synthetic outcomes; NOT learning evidence).
- Status today: 2 real forecasts open, 0 evaluations, 0 eligible cases, no active config, no promotion.
