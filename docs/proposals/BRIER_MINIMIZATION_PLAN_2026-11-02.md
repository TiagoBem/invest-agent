# Brier minimization plan (D-144 proposal), 2 Nov 2026

Requested by Tiago (chat t234u): concrete solutions to bring Brier toward 0.00 on the lived hist-sim and the live DAC. Proposal only; no runner, prompt or role change is made by this document. Paper / Westworld stack only; free, licence-cleared, point-in-time data only.

## 1. The bound

Brier = REL − RES + UNC (Murphy decomposition).

- UNC = base rate × (1 − base rate) is fixed by the question. Daily direction of EURUSD / UST10y / US market is ≈ 50/50, so UNC ≈ 0.249.
- REL (miscalibration) can be driven to ≈ 0 by calibration and shrinkage.
- RES (resolution) is the only term that moves Brier materially below UNC, and it requires real predictive information.
- Brier 0.00 means p = 1 on every event that happens and p = 0 on every event that does not: perfect foresight. Under PIT with public data on liquid markets this is not attainable; any pipeline reporting ≈ 0 on market direction is leaking the future or answering a trivial question.
- Reference: a calibrated forecaster with hit rate h at constant confidence p = h has Brier h(1 − h): h 0.52 → 0.2496; 0.55 → 0.2475; 0.60 → 0.240; 0.70 → 0.210; 0.80 → 0.160.

The honest objective is: minimize Brier per question, report Brier skill score (BSS) vs PIT climatology, and never trade Brier for leakage.

## 2. Measured state (lived tree, 2959 outcomes settled 2000-01-04 → 2005-12-23)

`python3 -m scripts.historical_sim.brier_decompose --write` → `advanced_lived/backtest/BRIER_DECOMPOSITION.md`.

| strategy | Brier | REL | RES | BSS vs PIT climatology | sharpness (RMS p−0.5) |
|---|---|---|---|---|---|
| BLEND_50 | 0.24958 | 0.00036 | 0.00068 | +0.0026 | 0.038 |
| ACTUAL (host) | 0.24974 | 0.00008 | 0.00004 | +0.0019 | 0.016 |
| FLAT | 0.25000 | 0.00010 | 0 | +0.0009 | 0 |
| BASE_M0 | 0.25114 | 0.00187 | 0.00073 | −0.0037 | 0.066 |
| ROLE_QNT | 0.25241 | 0.00282 | 0.00005 | −0.0087 | 0.051 |

Reading:
- The host is well calibrated but almost without resolution (RES 0.00004): it hugs 0.5. Calibration is not the bottleneck; signal is.
- BASE_M0 has the most resolution (0.00073) but is badly calibrated (REL 0.00187): its signal is real-ish but over-confident. Shrinking it toward climatology is the cheapest available gain (BLEND_50 already shows it).
- Rule QNT/MAC alone add miscalibration without resolution (D-143 `worse`, t 3.28 / 2.71).
- ust10y has ties (unchanged par yield) resolving "not up": base rate 0.463, not 0.5. Centering at 0.5 is a small systematic reliability cost.

Offline probe (`scripts/historical_sim/brier_question_probe.py`, online logistic, fit strictly on prior observations, evaluated 2000–2005):

| series | question | Brier | climatology | BSS |
|---|---|---|---|---|
| ust10y | next-day direction | 0.2486 | 0.2441 | −0.019 |
| ust10y | next \|Δ\| > trailing-250 median | 0.2436 | 0.2464 | +0.011 |
| eurusd | next-day direction | 0.2531 | 0.2499 | −0.013 |
| eurusd | next \|Δ\| > trailing-250 median | 0.2483 | 0.2500 | +0.007 |

Same features and learner: direction has negative skill, volatility has positive skill (volatility clustering). Question design matters as much as the model.

## 3. Ranked solutions

Each item: what to build · why it lowers Brier · effort · PIT caveat · expected effect.

1. **Calibration/decomposition tracker in every pass (S1).** Wire `brier_decompose` into `backtest.py` aggregation and the host packet (`bt:murphy`), plus JUI live scoring. Lowers Brier indirectly: shows whether loss is REL or lack of RES, so roles stop guessing. Effort: small. PIT: outcomes settled before the as-of only. Effect: diagnostic; prerequisite for the rest.
2. **PIT recalibration layer over the final probability (S2).** Per series, an online map p_final = c_t + k_t·(p_raw − 0.5), with c_t = expanding PIT base rate (fixes the ust10y tie bias) and k_t ∈ [0, 1] fitted by rolling least squares on settled outcomes only, k shrunk toward 0 when n is small or its t-stat < 2. Logistic/Platt or isotonic once n per bin is enough. Lowers REL toward 0 and never adds confidence the data does not support. Effort: small–medium. PIT: fit only on outcomes settled strictly before the made-day; recorded as a new strategy `ACTUAL_RECAL` in the D-143 menu first, promoted only after |t| ≥ 2 vs ACTUAL. Effect: small (REL is already low for ACTUAL; large for BASE_M0/QNT).
3. **Abstain-to-climatology gate (S3).** If no second channel and no demonstrated edge for the role/series/regime, p = PIT climatology, not the role's p. Lowers REL; removes the D-143 `worse` cases. Effort: small (rule in STANDING_RULES + post-processor). PIT: the gate uses only the running D-143 verdicts. Effect: removes ≈ +0.002–0.003 Brier penalties of QNT/MAC alone.
4. **Stacked ensemble with shrinkage (S4).** Online convex combination of BASE_M0, host, rule, ROLE_* with weights from rolling Brier on settled outcomes (exponentiated-gradient / Hedge), with a floor weight on climatology. BLEND_50 already beats ACTUAL by −0.00016 (not demonstrated); a learned weight should capture BASE_M0 resolution without its miscalibration. Effort: medium. PIT: weights updated only after settlement; fixed learning rate chosen in advance, not by grid on outcomes. Effect: small–moderate.
5. **Add predictable questions, scored separately (S5).** Volatility / range events (|Δ| > trailing median, realized-vol regime up/down, Δ within a ±k·σ band), multi-day horizons (5d/20d, where time-series momentum has documented persistence), and scheduled-event questions (FOMC target change on meeting days using the PIT target series; CPI surprise sign vs trailing trend). Lowers Brier on those questions because RES is larger (probe: BSS +0.007…+0.011 with a naive model). Effort: medium (each scored target costs host tokens; start with model-only targets that do not need the host). PIT: thresholds from trailing windows only; results reported per question with BSS. Caveat: a lower raw Brier from an easy or lopsided question is not edge; the headline must stay BSS per question, never one pooled Brier. Effect: moderate on the new questions; zero on the existing direction targets.
6. **Regime filter / meta-labeling (S6).** Secondary model predicts whether the primary signal will be right (features: vol regime, curve slope, EFFR vs target, release day, COT extremes from 2006-06). Bet away from climatology only where the secondary says the primary has edge. Raises RES locally, keeps REL low elsewhere. Effort: medium. PIT: trained on settled outcomes only, walk-forward; multiple-testing control with the existing White RC / SPA / Romano-Wolf (`agent/hypotheses/multiple_testing`). Effect: unknown; may be zero on daily FX.
7. **Restore missing channels with history (S7).** GDELT 1979+ event files (free) on disk so the news channel is IN; historical BEA/BLS release calendars (published schedules); SEC 8-K timestamps for equity days. More information → more RES possible. Effort: medium–large (download, parse, storage). PIT: publication timestamps must be later-or-equal (D-141 rule). Polymarket/X stay OUT before their existence; never backfilled. Effect: uncertain; daily-direction RES from news is typically small.
8. **Conformal / interval layer (S8).** Split-conformal intervals on Δ using trailing residuals; convert to band-event probabilities (S5) with guaranteed marginal coverage. Improves calibration of interval-type questions, not direction. Effort: small–medium (`agent/studies/interval_flag.py`, `interval_coverage` exist). PIT: calibration set strictly prior. Effect: calibration of band questions.
9. **Host leakage control (S9).** Every lived host day carries `parametric_leakage_risk`. Any Brier improvement attributed to the host must be confirmed on the rule tree / model-only strategies or on post-training-cutoff live data. Effort: small (reporting). Effect: protects against a false Brier drop.

## 4. Target ladder (per question, BSS headline)

| step | target | what it requires |
|---|---|---|
| L0 | direction Brier ≤ PIT climatology (BSS ≥ 0) on every series | S2 + S3 (no role ever below climatology without evidence) |
| L1 | direction Brier ≈ 0.248 (hit ≈ 53–54% at matched confidence) | S4 ensemble capturing BASE_M0 resolution, demonstrated |t| ≥ 2 |
| L2 | volatility/band questions BSS ≥ +0.02 (Brier ≈ 0.24 on 50/50 thresholds) | S5 + S8 with a real vol model (EWMA/GARCH, curve features) |
| L3 | 5d/20d horizon questions BSS ≥ +0.02 | S5 multi-horizon + S6 regime filter |
| L4 | scheduled-event questions (FOMC/CPI) well below 0.2 where base rates are lopsided, with BSS > 0 | S5 event targets + S7 calendars |

0.00 is not a step on the ladder.

## 5. Next three (this week, no wait)

1. S1 + S2 as a new D-143 menu strategy `ACTUAL_RECAL` (and `BASE_M0_RECAL`), computed inline at settlement, read-only for decisions until demonstrated.
2. S3 abstain-to-climatology rule in `host_queue/STANDING_RULES.md` and INJECT briefs (QNT/MAC: no second channel → PIT base rate, not 0.5; ust10y center 0.463 not 0.5), plus the JUI live equivalent.
3. S5 first step: model-only volatility question (`ust10y_vol`, `eurusd_vol`: next |Δ| > trailing-250 median) scored in the lived pass without host tokens, reported with BSS.

Implementation order respects the running drain: code lands behind tests, enters the runner only at the next restart between batches; no finished day is rewritten; `paused_quota` semantics unchanged.

## 6. Status (D-145, 2 Nov 2026)

- Item 1: `ACTUAL_RECAL` / `BASE_M0_RECAL` in `backtest.py` (inline at settlement from the next runner restart; offline recompute now). Through 2006-03-15 both are worse than ACTUAL but not demonstrated (t 1.49 / 1.90); `promotion_gate` false. Calibration is not the bottleneck; resolution is.
- Item 2: standing rule `Base rate (D-144)` in `role_rules.py`, `STANDING_RULES.md`, INJECT briefs and `DAC_OPERATIONS.md` §6.7; packet block `bt:climatology` with a running base-rate-vs-0.5 check (ust10y slightly better than 0.5, eurusd slightly worse).
- Item 3: `scripts/historical_sim/vol_questions.py`; BSS +0.0116 (ust10y_vol) and +0.0094 (eurusd_vol), t ≈ −1.5, not demonstrated yet.


## 7. Status (D-146, 2 Nov 2026): levers measured offline on the lived clock

Research basis (current practice, applied under PIT): proper-score-weighted linear pools and online stacking for forecast combination; temperature / Platt scaling fitted on an expanding window only (no full-sample fit); adaptive superior-model sets as a predictability gate; adaptive conformal inference (Gibbs and Candès 2021) for bands; Newey-West t for overlapping horizons; Romano-Wolf / Holm for multiple testing; time-series momentum (Moskowitz, Ooi and Pedersen 2012) as the documented multi-horizon candidate; short-rate market pricing (3m bill, 2y vs target) as the information channel for FOMC moves.

`python3 -m scripts.historical_sim.brier_levers --root lived --write` → `advanced_lived/backtest/BRIER_LEVERS.md`. Labels revealed through 2006-03-15.

| lever | question | BSS vs PIT climatology | verdict | note |
|---|---|---|---|---|
| S5 event | fed_cut_20d | +0.441 (t −12.9) | better (Holm) | vs naive persistence +0.434 |
| S5 event | fed_hike_20d | +0.321 (t −5.1) | better (Holm) | negative 2001–2003, positive 2004–2006 |
| S5 vol | ust10y_vol_5d | +0.049 (t −2.7) | better | vs naive +0.028; up from +0.012 at 1 day (D-145) |
| S5 band | ust10y_band80 | +0.006 (t −2.5) | better | small |
| S5 event | cpi_yoy_up | +0.023 (t −3.9, n 73) | better | vs 0.5 only +0.006; RES ≈ 0 — weak |
| S5 vol/band | eurusd_vol_5d / eurusd_band80 | +0.010 / +0.003 | not_demonstrated | |
| S5 horizon | ust10y/eurusd dir 5d, 20d | −0.04 / −0.09 | worse | demoted: momentum does not help 2000–2006 |
| S8 | ACI band 80% | coverage 0.799 / 0.801 | — | vs 0.826 / 0.807 unscaled, same width |
| S2/S4/S6 | TEMP, EQ/BW pools, STACK, GATE_SMS on direction | −0.003 … +0.001 | none better | RW p_adj >= 0.74; nothing promoted |

Reading: the large, honest Brier gains are on questions with real information (policy path priced by the short end, volatility clustering). Direction combiners confirm D-144: the direction components carry no extractable resolution, so the direction target stays at ACTUAL / base rate until a new channel appears.

What enters the runner at the next restart: packet block `model_questions` (`bt:levers`), the `brier_levers` headline in `progress_advanced.json`. INJECT briefs already carry `## Brier levers (D-146)`. JUI live: `agent/evaluation/metrics.brier_skill` per question.

Remaining OUT: GDELT 1.0 archive (HTTP 500 from the box; backfile PIT status to review), Polymarket / X before their existence, historical BEA/BLS calendars, SEC 8-K in the lived window. Next candidates: score the fed/vol questions inside the runner state as targets the host also answers (host tokens), a vol model with curve / EFFR-target features, and live-side versions of `fed_*` and `*_vol_5d` in the DAC packet.


## 8. Status (D-148, 2 Nov 2026 evening): live questions and portfolio BSS

| question (live set) | BSS lived window (≤ 2006-03-15) | BSS 2000-now | live p_use rule |
|---|---|---|---|
| fed_cut_20d_pool | +0.419 | +0.389 (t −9.4) | model |
| fed_hike_20d_pool | +0.473 | +0.370 (t −7.0) | model |
| ust10y_vol_5d | +0.049 | +0.088 (t −7.1) | model |
| eurusd_vol_5d | +0.010 (n.d.) | +0.091 (t −7.1) | model while running verdict `better` |
| ust10y_dir_5d / eurusd_dir_5d | −0.04 / −0.04 (worse) | −0.03 / −0.03 (worse) | climatology (BSS 0) |
| **portfolio (each question once)** | **+0.123** | **+0.100** | |

What moved: the published FOMC schedule (no scheduled decision in the window → the cut / hike probability falls toward the inter-meeting rate). What did not: FOMC-week flag for 5-day vol, GDELT news tone for direction or vol. Direction remains at climatology: Brier ≈ 0.25 there is the honest floor with the current channels, so the overall number falls only through the weight of questions that carry information, scored by BSS rather than a pooled Brier.

Still OUT: GDELT daily 1.0 files after 2013-04 for a live news channel (≈ 50 GB; not needed after the negative offline result), historical BEA/BLS release-time calendars (CPI and payroll release days would be the next vol feature), Polymarket / X before their existence, SEC 8-K in the lived window, VIX (blocked). The hist-sim resume does not lower live Brier by itself; it lengthens the lived record on which host-answered questions can be scored.

