# Experiment matrix (pre-registration index) — 20 Oct 2026

Ranked by expected information value per unit of time and data. "Done" rows link to the registered run; every grid point is a counted trial in `studies/hypotheses/registry.jsonl`. The holdout/vault windows are never touched (owner rule). Gates for new batches: Romano-Wolf p < 0.05 (MT v2), deflated Sharpe ≥ 0.95, walk-forward CI90 lower bound > 0, stress costs > 0.

Data usable today (licensing review `/workspace/research-notes/data_sources_review_2026-10-20.md`): SEC EDGAR, US Treasury (rates + FiscalData), ECB, BIS, BLS, JKP (CC BY-NC 4.0), CFTC COT, GLEIF, OpenFIGI. Blocked: stock/ETF prices (Tiingo, Yahoo, Stooq, FMP, Polygon; AV is technical-tests only), Ken French (no licence; awaiting the owner), Nasdaq Data Link (from 1 Nov), FRED.

| rank | id | thesis (mechanism) | data | horizon | benchmark | costs | success | invalidation | status |
|---|---|---|---|---|---|---|---|---|---|
| — | J2b (done) | Factor momentum gain in J1 is not just "drop the cost-killed themes" | JKP | monthly | EW of low-cost themes (no STR/seasonality) | theme costs + 20 bp | WF CI90 > 0, DSR ≥ 0.95, RW p < 0.05 | active ≤ 0 vs the clean benchmark | runnable; **post-hoc-motivated by J1, must be disclosed** |
| 2 | J5 | Quality/profitability premium is robust across regions and post-2005 (quality-minus-junk) | JKP 93 countries | monthly | cash / market | theme costs | positive in ≥ 2/3 regions post-2005, RW p < 0.05 | post-2005 ≤ 0 | runnable |
| 3 | J6 (vol-managed done; valuation-spread timing open) | Factor timing by valuation spread / volatility (crowding) | JKP | monthly | static theme | theme costs | as J2b | active ≤ 0 | runnable (needs spread proxy from JKP portfolio returns only: volatility timing) |
| 4 | EV5 | Fundamental forecast (F1-M3 predicted revenue growth) earns returns | SEC + prices | 12 m | size/BM matched | 25 bp | abnormal > 0, RW p < 0.05 | ≤ 0 | **blocked: prices** |
| 5 | EV1 | Insider open-market purchase clusters → abnormal returns | SEC Form 4 data sets (built) + prices | 1–6 m | size/BM matched | 25 bp | as above | ≤ 0 | **blocked: prices** |
| 6 | EV3/EV4 | Buybacks (+) / net issuance (−) | SEC companyfacts (built) + prices | 12 m | matched | 25 bp | as above | ≤ 0 | firm level **blocked: prices**; factor level via JKP |
| 7 | F2 | Quarterly revenue/EPS forecasts vs seasonal RW (10-Q facts) | SEC companyfacts | 1 q | seasonal RW | n/a | rel MAE < 1, Holm p < 0.05 | ≥ 1 | runnable (extract 10-Q facts) |
| 8 | C1 | CFTC COT speculator positioning extremes → FX/rates reversals | CFTC COT + ECB/Treasury | weekly–monthly | carry / buy-and-hold | 3 bp | as gates | active ≤ 0 | **done 21 Oct → COT1–COT8, 0/21 eligible** |
| 9 | M1 | Macro surprise (BLS release vs ARS nowcast) → FX/Treasury moves | BLS + Treasury/ECB daily | 1–5 days | unconditional | 3 bp | as gates | none | runnable with daily ECB/Treasury; release-day timestamps assumed |
| 10 | EV2 | Insider net selling (weak) | SEC + prices | 3–6 m | matched | 25 bp | as gates | ≤ 0 | **blocked: prices** |
| 11 | G1 | News/geopolitical event studies (timestamped) | none licensed | days | unconditional | — | — | — | **blocked: no licensed timestamped news source** |
| 12 | KF | Replications on the Ken French library | Ken French | monthly | — | — | — | — | **blocked: owner decision on licence** |

## Done (20 Oct 2026)

| id | result | report |
|---|---|---|
| Batch 1-R (rates, FX) | 0/11 eligible; carry WF +1.54%/yr (CI90 +0.01…+3.02) fails DSR/RW | `reports/hypothesis_batch1R_2026-10-20.md` |
| J1 (JKP static/timing/country) | 0 eligible; factor momentum ex-US WF +1.00% (DSR 0.90) fails DSR only; caveat in rank 1 | `reports/hypothesis_batch_J1_2026-10-20.md` |
| F1 (SEC fundamental forecasting) | 6/10 pass: OLS on last growth (+ size/ROA/accruals/issuance) beats RW by 5–8% MAE (revenue) and 3–5% (EPS) in 10–11 of 11 years | `reports/study_F1_fundamentals_2026-10-20.md` |
| N1 (BLS nowcasts) | CPI AR + month dummies beats RW by 25% (seasonality, expected); payrolls: nothing | `reports/study_N1_bls_2026-10-20.md` |
| J2b (post-hoc, disclosed) | factor momentum vs EW of 11 low-cost themes: −0.3…−1.2%/yr; **the J1 factor-momentum result was a benchmark artefact** | `reports/hypothesis_batch_J2b_2026-10-20.md` |
| J6 (vol-managed momentum) | 0/3; −0.8…+0.2%/yr, stress negative | same report |
| B2 (FX carry × BLS regimes) | 0/3; best CPI<4% filter +0.09%/yr WF vs carry, RW p 0.28 | `reports/hypothesis_batch_B2_2026-10-20.md` |

## Done (21 Oct 2026, t13u)

| id | result | report |
|---|---|---|
| C1 → COT1–COT8 (21 hyp / 68 trials) | 0/21 eligible; FX best COT7 +0.12%/yr (CI −0.05…+0.31); rates COT6 +1.70% was a TFF backcast look-ahead → COT6R +1.13% (CI90 −0.45…+2.82, DSR 0.35, RW 0.72); commodities −0.73…+0.31% | `reports/cot_batch_2026-10-21.md`, `reports/cot_redteam_2026-10-21.md` |
| J5 quality ex-US post-2005 (9 trials) | NOT replicated: dev ex-US +2.00%/yr (t 1.77, RW 0.096); 7/9 positive | `reports/jkp_batch_S2_2026-10-21.md` |
| J7 value ex-US post-2005 (9) | NOT replicated: dev ex-US +1.05% (t 0.68) | same |
| J8 spanning vs quality+market (9) | 4/9 pass Holm (world ex-US & EM value/low-risk) | same |
| J8R red team (4) | pre-2005 replicates world_ex_us:value only (+5.74%, Holm p 0.028); fails 2x costs (t 1.39) and all-theme spanning (−0.80%, t −2.51) → grade C | `reports/jkp_redteam_S2_2026-10-21.md`, addendum |
| F2 quarterly revenue vs SRW (3) | 3/3 pass: OLS MASE 0.62, SRWD 0.71, RW 0.69, 12/12 years; OLS beats SRWD by 12% MAE (12/12 yrs); robust ex-COVID and ex-derived-Q4 | `reports/study_F2_SUR_2026-10-21.md` |
| SUR1/SUR2 surprise persistence (4) | 0/4: rev IC +0.02 (t 0.57), EPS −0.04; adding last surprise worsens MAE | same |
| H-EV1..5 | still blocked (prices); engine ready with synthetic tests | `agent/studies/event_study.py` |

| COTEQ1–6 (17 hyp / 63 trials) | 0/17 eligible; best H-COTEQ3-emerging WF +1.50%/yr (t 0.98, DSR 0.11, placebo p 0.29); USA B&H +8.15%/yr, price-momentum timing +4.41% active | `reports/cot_eq_batch_2026-10-21.md`, `reports/cot_eq_redteam_2026-10-21.md` |
| H-AUC (1) | not supported: weak − strong auction 5-day yield drift −0.01 bp (t −0.02); 2010-16 +1.6 bp vs 2017-23 −1.5 bp | `reports/study_AUC_RST_2026-10-21.md` |
| H-RST (2) | gate passed (rev t 5.7, eps Holm p 0.023) but red-team placebo larger → firm-type flag only | same + `reports/rst_redteam_2026-10-21.md` |
| H-CAL1 (3) | F1-rev and F2 pass (flagged coverage 71.8→75.5%, 73.0→77.0%; score −0.2%/−0.1%, Holm p 0.022); F1-eps fails | `reports/study_CAL_NT_2026-10-21.md` |
| H-NT2 (2) | both pass; red team: revenue survives size/loss/subperiods and beats placebo; EPS ≈ placebo (firm type) | same + `reports/nt_redteam_2026-10-21.md` |
| F1v2 (3) | 0/3: NT feature rel MAE 0.9999 vs M3; conditional intervals score −3.6% (rev, Holm p 0.0007) but coverage gate missed (72.8%); EPS n.s. | `reports/study_F1v2_2026-10-21.md`, `reports/f1v2_redteam_2026-10-21.md` |
| F2 one-shot holdout (3, H-SF2-*) | PASS: origins 2024-10..2026-09 (20,520): OLS/SRW 0.657 (CI 0.641–0.673), 7/7 quarters; SRWD 0.720; RW 0.758; OLS/SRWD 0.912; coverage80 0.82; holdout consumed | `reports/F2_holdout_2026-10-21.md`, `docs/protocols/F2_HOLDOUT_PROTOCOL.md` |
| DFCAL (2: H-DFX1-CAL, H-DFR1-BRIER) | DF-FX/1 PASS (coverage 78.0%, IS −0.045 vs range, 25/26 yrs); DF-RATES/1 FAIL (Brier +0.038 vs coin, CI +0.022..+0.055, 6/35 yrs better) | `reports/study_DFCAL_2026-10-21.md`, `reports/dfcal_redteam_2026-10-21.md` |

## Done (22–23 Nov 2026, t579u)

| id | result | report |
|---|---|---|
| ML4T-2026-11-22 (12 hyp / 24 trials; IEX HIST month-end + SEC PIT; D-173) | 0/24 SUPPORTED; best H-ML4T-GP q10 net +10.5 %/yr, t 2.52, RW 0.037 but DSR 0.01 (n=221), WF t 1.47, OOS BSS −0.0002; alpha #101 (published sign) −17.5 %/yr; PBO 0.26; no shadow channel | `reports/study_ML4T_2026-11-22.md` |
| D181-VOL20D-LIVE-2026-11-23 (5 trials; D-181) | 2/5 PASS (eurusd RECENT BSS +0.344, block t 2.89, Holm 0.027; ust2y +0.317, t 3.10, Holm 0.015); ust10y / usdjpy fail Holm only, us2s10s fails t; live portfolio BSS RECENT +0.182 -> +0.203, FULL +0.137 -> +0.153 | `reports/D181_VOL20D_2026-11-23.md` |

## Proposed (21 Oct 2026) — now registered in PENDING-2026-10-21 (H-COTEQ, H-AUC, H-RST run; H-NT, H-GD1, H-F2REV blocked)

| id | idea | needs |
|---|---|---|
| H-COTEQ | COT asset-manager/lev-fund positioning in equity-index futures vs JKP monthly market returns | monthly aggregation pre-registration |
| H-AUC | Treasury auction tails / bid-to-cover (FiscalData) → next-week yield changes | FiscalData auction adapter |
| H-NT | NT 10-K/10-Q late-filing notices → subsequent fundamental deterioration (F1-style, no prices) | EDGAR form index parse |
| H-RST | Restatement frequency (10-K/A count) → forecast error size (F1 residuals) | companyfacts amendments |
| H-GD1 | GDELT metadata event counts (central-bank / tariff themes) → FX vol next week | event taxonomy + ECB FX |
| H-F2REV | F2 revenue forecast revisions as an earnings-surprise proxy vs subsequent 8-K EX-99.1 guidance | WC2 timestamps |

## Entry template

Each new entry in a catalogue module needs: thesis + mechanism, data and licence contract, horizon, benchmark, cost model (base and stress), success gates, invalidation, PIT availability rule, and status (runnable / blocked_by). Register it (and the plan record) and commit BEFORE the first run.
