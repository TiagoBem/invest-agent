# F2 one-shot holdout protocol (frozen before opening)

Written 21 Oct 2026, 09:35 Lisbon (WEST), before any holdout outcome was computed. Authorised by Tiago **exactly once**
(directive t14u). Scope: **forecast accuracy only** (no stock returns, no trading claims). The frozen machine-readable
hashes are in `docs/protocols/F2_HOLDOUT_FROZEN.json`; the runner refuses to start if any hash differs, if this file
changed after freezing, if the code paths are uncommitted, or if any H-SF2-* holdout touch already exists.

## 1. Model under test (unchanged from development)
- Hypotheses: **H-SF2-OLS** (primary), H-SF2-SRWD and H-SF2-RW (secondary), plan `F2SUR-2026-10-21`
  (registered 21 Oct 01:33 Lisbon, registry indices 400–415; development trials index 410/412/414).
- Model as tested on 21 Oct: development code commit `8bb157f` (script `scripts/study_f2_sur.py`);
  `agent/studies/fundamental_quarterly.py` changed since only by adding the optional `keep_unresolved=False` argument in
  `a4b8499` (default behaviour identical). Holdout code commit `f01fc74`
  (`agent/studies/f2_holdout.py`, `scripts/f2_holdout_run.py`, `scripts/f2_holdout_redteam.py`).
- Equivalence proof (development data only): `f2_holdout.dev_equivalence()` reproduces the committed development
  results exactly — n = 133,628; MASE RW 0.686536, SRWD 0.707507, OLS 0.621612 (identical to
  `reports/study_F2_SUR_2026-10-21.json` to 6 dp).
- Target: y = ln(R_{q+1} / R_{q−3}), next quarter's YoY revenue growth, each on the first filing that reports R_{q+1}; clipped to [−1, 1].
- Features at origin (values as filed on or before the origin date): g = ln(R_q/R_{q−4}), g1 = ln(R_{q−1}/R_{q−5}),
  lvl = ln(R_q/R_{q−3}), each clipped to [−1, 1]; MIN_Q_REV = 2.5e6 USD; revenue tags in `fundamental_forecast.REVENUE` order;
  derived fiscal Q4 = FY − (Q1+Q2+Q3), stamped with the 10-K filing date.
- Forecasts: SRW ŷ = 0 (pre-registered baseline); RW ŷ = lvl; SRWD ŷ = g; OLS ŷ = b·[1, g, g1, lvl].
- Hyperparameters / refit rule: for origin calendar year Y, OLS is fit on all rows with outcome_filed < Y-01-01 and g1 present
  (minimum 2,000 rows); no regularisation; 80% intervals = training-residual 10%/90% quantiles per model. Nothing is tuned.

## 2. Data snapshot
- `/workspace/data-cache/sec/companyfacts.zip` sha256 `01e4045aa34d7224d1ba33522c9026401621181309c01bec1789c75526e459d1`
  (SEC bulk, retrieved 20 Oct 2026 22:13 Lisbon; vintage record `reports/data_vintages/sec_companyfacts_2026-10-20.json`).
- Derived `/workspace/data-cache/sec/derived/quarterly_rev_v1.jsonl.gz` sha256
  `73007b19ecd834af5ced46f9ea8ebeaa6dc5f6fcd8cb707bfd0efd18569ba2cf` (built by `agent/studies/sec_quarterly.py`).

## 3. Holdout window (precise)
- Evaluated rows: origin (first filing date of quarter q's 3-month revenue) in **[2024-10-01, 2026-09-30]** AND
  outcome_filed ≤ **2026-09-30** AND g1 present.
- Targets not filed by 2026-09-30 (mostly origins in 2026Q3, plus late filers) are **excluded and counted**; this
  can bias toward timely filers and is reported, not corrected.
- Origins 2024-01-01..2024-09-30 are neither development nor holdout: never scored (they enter training only as realised
  outcomes, under the same expanding-window rule as development).
- PIT: every feature uses values filed ≤ origin; the training set for year Y only contains outcomes filed before Y-01-01
  (≤ every origin in Y). Holdout rows whose outcome was filed before 1 Jan 2025/2026 legitimately enter later fits.

## 4. Metrics
- Primary: relative MAE (MASE) of OLS vs SRW on all evaluated rows; 95% CI by firm-cluster bootstrap (2,000 draws,
  seed 20261021); per origin calendar quarter and per origin year ratios.
- Secondary (reported, not gating the primary): SRWD/SRW, RW/SRW (same rule, recorded per hypothesis), OLS vs SRWD,
  OLS vs RW (relative MAE + CI), 80% interval coverage per model, direction accuracy.

## 5. Decision rule (stated before opening)
Mapped from the development gate "MASE < 1 AND Holm(3) p < 0.05 AND ≥ 9/12 years (75%)". A model **passes** the holdout iff
1. ratio vs SRW < 1, AND
2. upper bound of the 95% firm-cluster bootstrap CI < 1, AND
3. at least 4 origin quarters with ≥ 500 rows, of which ≥ ceil(75%) have ratio < 1.
The primary verdict is H-SF2-OLS, a single pre-specified primary test, so no multiplicity adjustment applies to it;
secondary verdicts are recorded for SRWD and RW without adjustment. Criterion 2 is a one-sided 2.5% test per model, i.e.
less strict than Holm(3)'s first step (1.67%); secondary passes must be read with that caveat. Firm-cluster bootstrap
ignores cross-firm correlation within a quarter; criterion 3 is the time-consistency check that covers it.
(Amended 09:37 before opening: the first frozen version, commit f9706a0, misdescribed this comparison; rule 1–3 unchanged.)
Pre-stated consequences: PASS → F2-OLS accuracy may be described in reports as "validated once on an untouched
2024-10..2026-09 holdout" (accuracy only). FAIL → F2 stays development-only evidence and reports must say so.
Either way: no refit, no new variant on this window; any F2 change needs a new id and future data (origins ≥ 2026-10-01).
Interval coverage is reported; a value outside [0.70, 0.90] is flagged as miscalibrated (not a gate).

## 6. Attestation (holdout untouched)
- Registry `studies/hypotheses/registry.jsonl`: 0 holdout_touch records of any kind before this run; H-SF2-* records are
  only hypothesis/trial(window=development)/verdict (indices 400–415).
- Every scoring path filters origins < 2024-01-01: `fundamental_quarterly.evaluate` (line 122, `VAULT_FROM`),
  `interval_flag.f2_cases` (line 75), `surprise.py` (line 23), `fundamental_v2.py` (line 30). The S2/F2 red-team addendum
  uses `FQ.evaluate` (filtered).
- Disclosed exposures, none scored: (a) row counts by origin year (2024: 12,486; 2025: 12,095; 2026: 5,888) were printed in
  the development report; (b) `scripts/daily_report_v2.py` printed live F2 point forecasts for a few firms' latest quarters
  (fit on outcomes filed < 2024-01-01) without comparing them to outcomes. No F2 decision (features, refit rule, intervals,
  gates) was made after 21 Oct 01:33, and none used holdout outcomes.

## 7. Procedure
1. Commit this file + `F2_HOLDOUT_FROZEN.json`. 2. `scripts/f2_holdout_run.py` (preflight → holdout_touch ×3 written
before computing → compute once → holdout_result ×3 → `reports/F2_holdout_2026-10-21.json`, forecasts stored outside the
repo with sha256). 3. `scripts/f2_holdout_redteam.py` (independent recompute, PIT/lookahead truncation test, registry
ordering). 4. Report `reports/F2_holdout_2026-10-21.md`. Results are append-only; a failed or crashed run is not repeated
without Tiago.
