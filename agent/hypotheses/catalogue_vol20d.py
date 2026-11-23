"""Plan D181-VOL20D-LIVE-2026-11-23 (pre-registered 23 Nov 2026 before any computation of this plan; D-181).

Owner (Tiago, t592u, 23 Nov 2026): add the vol_20d questions to the live model questions if they are useful and lower
the Brier. Rules applied: decisive test on recent data (t588u), locked holdout 2024-10..2026-09 never loaded,
no new data source, negatives recorded, no re-tuning (a changed spec needs a new trial id and counts in Holm).

Question per series s in {ust10y, eurusd, ust2y, us2s10s, usdjpy}: `<s>_vol_20d`, y = 1 iff the realised variance of
the next 20 daily changes exceeds the median of the trailing 250 20-day realised variances ending on or before the
made-day (>= 100). Forecast = the production vol learner at H = 20 (`agent.evaluation.vol20d_questions`, identical
to the PROD arm of E1-HARVOL-2026-11-23 for H = 20). Reference = PIT expanding climatology of the same question.

Windows (dev only): FULL 2014-09-29 .. 2024-09-30; RECENT (decisive) made >= 2020-01-01, settle <= 2024-09-30.
Holdout guard: every observation dated > 2024-09-30 is dropped at parse time, before any computation (asserted).

Per-series gates, ALL required for PASS (never pooled):
  G1 BSS(p_model vs clim) > 0 in RECENT
  G2 HAC t >= 2 (debate_gate.hac_t, the D-177 graph statistic) on the means of consecutive NON-OVERLAPPING blocks of
     20 rows of d = B_clim - B_model in RECENT (trailing partial block dropped)
  G3 n_rows >= 30 and n_blocks >= 30 in RECENT
  G4 Holm-adjusted one-sided p < 0.05 over every trial ever logged in experiments/hyp_graph/trials.jsonl
  G5 D-177 fresh-context verifier passes (correct / current-PIT / source_real; licence, holdout, lookahead vetoes)
  G6 BSS(p_model vs clim) > 0 in FULL (regime support; a sign flip on the full window blocks)
Portfolio gate P (applied to the set S of series passing G1..G6):
  portfolio BSS = 1 - sum_q Brier_use_q / sum_q Brier_clim_q (each question once, as the live scoreboard), where
  p_use = p_model on rows whose running live verdict is `better` (brier_levers.score_rows from EVAL_FROM over labels
  settled before the first day of the row's month: verdict better, BSS > 0, n >= 30), else the climatology.
  BEFORE = the 13 current live questions (LIVE_QUESTIONS + D153_QUESTIONS); AFTER = BEFORE + S.
  P requires AFTER >= BEFORE in RECENT and in FULL. If P fails, drop the member of S with the lowest RECENT BSS and
  re-check, until P holds or S is empty. Promoted = the final S.
Promotion = the live p_use rule is unchanged (base-rate rule stays): a promoted question is printed in the packet
and registered/settled daily; its p_use equals p_model only while its running verdict is `better`.

Results seen before registration (disclosed): the E1 run (D-179, report reports/E1_HARVOL_2026-11-23.md) printed,
as a descriptive by-product, the RECENT BSS of this same learner vs climatology on these same rows: ust10y +0.181,
eurusd +0.344, ust2y +0.317, us2s10s +0.096, usdjpy +0.272. So this plan is not blind on G1; G2..G6 and P were not
computed for these questions before this commit. Holm counts the 10 E1 trials plus these 5.
"""
from __future__ import annotations

PLAN_ID = "D181-VOL20D-LIVE-2026-11-23"
SERIES = ("ust10y", "eurusd", "ust2y", "us2s10s", "usdjpy")
H = 20
CUTOFF = "2024-09-30"
FULL = ("2014-09-29", CUTOFF)
RECENT = ("2020-01-01", CUTOFF)
HOLDOUT = ("2024-10-01", "2026-09-30")
SOURCES = {"ust10y": ["us_treasury"], "ust2y": ["us_treasury"], "us2s10s": ["us_treasury"],
           "eurusd": ["ecb_eurofxref"], "usdjpy": ["ecb_eurofxref"]}
GRAPH_CFG = {"min_n": 30, "t_min": 2.0, "alpha": 0.05, "max_rounds": 1, "patience": 1}
GATES = {"G1": "BSS vs clim > 0 in RECENT", "G2": "non-overlapping 20-row block HAC t >= 2 in RECENT",
         "G3": "n_rows >= 30 and n_blocks >= 30 in RECENT",
         "G4": "Holm adj one-sided p < 0.05 over all trials in experiments/hyp_graph/trials.jsonl",
         "G5": "D-177 verifier pass", "G6": "BSS vs clim > 0 in FULL"}
PORTFOLIO_GATE = ("portfolio BSS (live p_use rule, monthly running verdict) AFTER >= BEFORE in RECENT and FULL; "
                  "else drop lowest-RECENT-BSS member and re-check")


def trial_id(series: str) -> str:
    return f"D181-VOL20D-{series}_vol_20d"


def spec(series: str) -> dict:
    return {"plan_id": PLAN_ID, "question": f"{series}_vol_20d", "series": series, "horizon": H,
            "threshold": "median of trailing 250 20-day realised variances (>= 100)",
            "learner": "brier_levers.walk LR=0.02 L2=1e-3 offset=logit(clim) clip=[0.02,0.98]",
            "features": ["log(20*sd_ewma^2/m_20)", "log(rv_20_last/m_20)/3"], "reference": "PIT expanding climatology",
            "windows": {"full": list(FULL), "recent_decisive": list(RECENT)}, "holdout_never_loaded": list(HOLDOUT),
            "graph_series": "RECENT means of non-overlapping 20-row blocks of d = B_clim - B_model",
            "gates": GATES, "portfolio_gate": PORTFOLIO_GATE, "sources": SOURCES[series]}
