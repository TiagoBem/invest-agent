# Hypothesis factory and decision engine (`agent/hypotheses/`, 20 Oct 2026)

Standalone research. Not used by the daily routine (`agent/daily`, `scripts/daily_routine.sh`); results never promote
anything into the daily path. **No output is investment advice; the default decision is "wait / do not invest".**

## Pipeline
1. **Spec** (`spec.py`, frozen `HypothesisSpec`): thesis, horizon, universe, entry/exit, risks, estimated costs,
   invalidation, family, data requirements, benchmark, parameter grid, signal, PIT basis (`strict` | `assumption`),
   status (`blocked` needs `blocked_by`). `digest()` = sha256 of the canonical spec.
2. **Registry** (`registry.py`, hash-chained JSONL `studies/hypotheses/registry.jsonl`): `register` (pre-registration
   timestamp; a changed spec under the same id is refused → new version), `record_trial` for EVERY parameter set run
   (development only), `touch_holdout` at most once per hypothesis (after which no more trials), `record_holdout_result`,
   `record_verdict`. A `plan` record (gates, windows, holdout rule) is written before any result.
3. **Data** (`data.py`): monthly panels. Month m return = last obs of m−1 → last obs of m.
   - *Rates*: US Treasury par yields 1990–2026 (3M, 2Y, 5Y, 10Y, 30Y). Constant-maturity bond return approximation
     `r = y0·Δt − D·Δy + ½·C·Δy²` with par-bond modified duration/convexity at y0; roll-down and coupon timing ignored;
     **not validated against a total-return index** (FRED excluded; no licensed index available). Cash = 3M yield·Δt.
   - *FX* (EUR investor): ECB reference rates 1999–2026 (USD JPY GBP CHF SEK NOK AUD CAD NZD); excess return of a long
     foreign-deposit position `rx = (S0/S1)(1+i_F·Δt) − (1+i_EUR·Δt)` with BIS monthly policy rates as deposit proxies
     (no deposit spreads). BIS has no release timestamps → **pit_basis "assumption"** (end-of-month policy rate assumed
     known at month end; true for announced rates, data_quality 0.7 in ranking).
4. **Engine** (`engine.py`): `View` exposes only completed returns ≤ m−2, signal levels at the second-to-last
   observation of m−1, policy rates at end of m−1; anything later raises `LookAhead` (a static test also forbids raw
   panel reads in strategies). `backtest` charges `bps × turnover`; unused weight earns cash.
   `walk_forward`: expanding training ≥ 120 months, 36-month test blocks, purge 1 + embargo 1, parameter chosen by
   training Sharpe.
5. **Multiple testing** (`multiple_testing.py`, stationary bootstrap, mean block 6, 2000 draws, shared indices):
   White Reality Check, Hansen SPA (consistent/lower/upper p, HAC sd), Romano–Wolf stepdown adjusted p per trial;
   deflated Sharpe (Bailey–López de Prado) with n_trials = family trials.
6. **Gates** (pre-registered): RW adj. p < 0.10; DSR ≥ 0.95; WF active CI90 lower > 0 after base costs; WF active > 0
   after stress costs; then — survivors only — ONE touch of the **locked holdout** (last 24 complete months,
   2024-10..2026-09): pass = active > 0 and max DD not worse than 1.5× development.
7. **Decision engine** (`decision.py`): ranking by evidence, explicit `wait / do not invest` unless every gate passed;
   12-month **scenario ranges** (bootstrap p5/p50/p95 of past active returns) instead of point targets; ES, max DD,
   data quality.
8. **Error learning** (`errors.py`): failure-statistics table from studies snapshots (source failures), the registry
   (failed gates per family), learning forecasts and daily manifests (read-only).

## Costs (base / stress)
Rates 2 / 10 bp per unit of turnover (Treasury futures/ETF-like execution); FX 3 / 15 bp (EUR crosses incl. spread +
slippage). Commission/FX conversion is included in these per-turnover figures; no taxes, no financing spread, no
deposit spread — all optimistic for a retail EUR investor.

## Benchmarks
Rates: buy-and-hold 10Y (cash also reported). FX: EUR cash (zero excess, i.e. "no change"/random-walk for the excess
return), also an equal-weight long basket. Equity (blocked): buy-and-hold index, equal-weight universe.

## Equities
H-E1 (12-1 cross-sectional momentum) and H-E2 (quality) are registered as `blocked` (data_source: no validated,
licence-cleared price history; Alpha Vantage free tier = last 100 unadjusted daily bars, adjusted/full premium,
storage terms unanswered). Their signal code is tested on a synthetic fixture only.

## Batch 1 (20 Oct 2026) — see `reports/hypothesis_batch1_2026-10-20.md`
25 trials (13 rates, 12 FX) all recorded; 0 survivors; 0 holdout touches; decision WAIT.

## Batch t13u (21 Oct 2026)
Registered before results (plan records in the registry): COT1-2026-10-21 (21 hyp / 68 trials), COT6R, S2-2026-10-21
(27 trials), F2SUR-2026-10-21 (7), RT-S2-2026-10-21 (H-J8R, 4). Registry after the batch: 97 hypotheses, 229 trials,
0 holdout touches. Survivors: F2 (accuracy only, not returns). Fragile (grade C): J8 world_ex_us:value. Everything
else not supported. Red-team scripts are separate (`scripts/cot_redteam.py`, `scripts/jkp_redteam_s2.py`) and the
post-hoc addendum is labelled uncounted. Original specs were never re-tuned; corrected re-runs get new ids.
Evidence grades used in reports: A (replicated + red team + after costs + implementable) … X (not evaluable); only A
may be called an opportunity (`scripts/daily_report_v2.py`).

## Batch COTEQ + pending (21 Oct 2026, ~01:45–02:00 Lisbon)
COTEQ-2026-10-21 (17 hyp / 63 trials) and PENDING-2026-10-21 (H-AUC, H-NT, H-RST, H-GD1, H-F2REV) registered before
results. Run: COTEQ (0/17), H-AUC (not supported), H-RST (passes; red team reduces it to a firm-type flag). Blocked:
H-NT (EDGAR full-index not fetched), H-GD1 (taxonomy/history), H-F2REV (no historical 8-K panel; vault needs Tiago).
Registry: 119 hypotheses, 295 trials, 0 holdout touches.

## Batch CALNT (21 Oct 2026, ~01:55 Lisbon)
H-CAL1 (3 trials) and H-NT2 (2 trials; supersedes blocked H-NT) registered before results. Registry: 121 hypotheses,
300 trials, 0 holdout touches. Red team for H-NT2 in `scripts/nt_redteam.py` (written before the run).
Next (not registered yet): F1 model v2 with the NT flag as a feature, pre-registered as a NEW model id.

## F1v2 (21 Oct 2026, ~02:05 Lisbon)
Plan F1V2-2026-10-21 (3 trials) registered before results; red-team script committed before the run. Registry: 124
hypotheses, 303 trials, 0 holdout touches. Result 0/3 (see D-069). Note: the interval gate counted years "of 11"
but only 9 test years had ≥ 1000 past OOS residuals (2015–2023); reported as is.

## F2 holdout + DFCAL (21 Oct 2026, 09:34–09:50 Lisbon)
F2 one-shot holdout: protocol frozen before opening; holdout_touch ×3 (H-SF2-OLS/SRWD/RW) written before computing, then
holdout_result ×3 (all pass). DFCAL plan (2 trials) registered at `17cdfc5` before results; DF-FX/1 supported in development,
DF-RATES/1 not supported. Registry after both: 126 hypotheses, 305 trials, 3 holdout touches (all H-SF2-*).
