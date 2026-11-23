"""Plan E1-HARVOL-2026-11-23 (pre-registered 23 Nov 2026, before any HAR result was computed on these data).

Source: reports/research_brier_reduction_2026-11-23.md, experiment E1 (Corsi 2009 HAR realised-volatility model as
a probability learner). Owner rules applied: decisive test on recent data (t588u: 2020+ window decides; the older
part of the development window is support only and never approves alone), locked holdout 2024-10..2026-09 never
loaded, no new data source, negatives recorded.

Questions (10 trials = 5 series x 2 horizons):
  <s>_vol_<H>d, s in {ust10y, eurusd, ust2y, us2s10s, usdjpy}, H in {5, 20}:
  y = 1 iff the realised variance of the next H daily changes (sum of squares; log changes for eurusd/usdjpy, level
  changes for yields and the 10y-2y spread) exceeds the median of the trailing 250 H-day realised variances whose
  windows end on or before the made-day (>= 100 needed). For H = 5 these are exactly the production rows of
  `scripts.historical_sim.brier_levers.series_questions` (asserted in tests); the vol_20d questions are new.

Arms (identical rows, labels, learner and delayed-label queue; only the feature vector differs):
  PROD  the current vol learner: x = [log(H sd_ewma^2 / m_H), log(rv_H,last / m_H) / 3] (for H = 20 the same
        construction with H = 20; that is the "current learner" analogue for the new questions).
  HAR   x = [c(log((a_1 + e) / s_H) - k), c(log((a_5 + e) / s_H) - k), c(log((a_22 + e) / s_H) - k), sign(d_last),
             flag_H]
        a_j = mean |change| over the last j days known at the made-day; s_H = sqrt(m_H / H) (per-day scale of the
        threshold); e = 0.01 s_H; k = log(sqrt(2/pi)) (centres a normal |change| at the threshold); c = clip +-4;
        sign(d_last) in {-1, 0, 1}; flag_H = 1 iff a scheduled FOMC decision (Federal Reserve Board calendar) or a
        CPI release (Cleveland Fed release days, known from 2013-09-17; before that only the FOMC part exists,
        disclosed) falls in (made, made + H weekdays].
  Learner (both): brier_levers.walk = online logistic, offset logit(PIT expanding climatology), SGD LR 0.02,
  L2 1e-3 toward 0, clip [0.02, 0.98], label enters only when its settle day <= the made-day of the row forecast.
  Both arms walk the whole truncated history (series start .. 2024-09-30) and are scored only in the windows below.

Windows: FULL 2014-09-29 .. 2024-09-30 (made >= 2014-09-29, settle <= 2024-09-30); RECENT (decisive) made >=
  2020-01-01, settle <= 2024-09-30. Holdout guard: every observation dated > 2024-09-30 is dropped while parsing,
  before any computation, and the maximum date is asserted; FOMC / CPI calendars are truncated at the same cutoff.

Metric: per row d = Brier_PROD - Brier_HAR (positive = HAR better). BSS vs production = 1 - sum B_HAR / sum B_PROD.
  Graph series (D-177): d averaged over consecutive non-overlapping blocks of H rows in RECENT (a trailing partial
  block is dropped), Newey-West (Bartlett, automatic lag) t on the block means. Row-level HAC t with lag
  max(auto, 2H) is reported for FULL and RECENT (overlapping labels).

Gates, ALL required for PROMOTE-ELIGIBLE (per question, never pooled):
  G1 BSS vs PROD > 0 in RECENT
  G2 block HAC t >= 2 in RECENT
  G3 n_rows >= 30 and n_blocks >= 30 in RECENT
  G4 Holm-adjusted one-sided p < 0.05 over every trial ever logged in experiments/hyp_graph/trials.jsonl
  G5 D-177 fresh-context verifier passes (correct / current-PIT / source_real; vetoes for licence, holdout, lookahead)
  G6 BSS vs PROD > 0 in FULL (regime support; a sign flip on the full window blocks)
  PROMOTE-ELIGIBLE changes nothing by itself: production keeps the current learner until a decision-log entry and
  the owner's OK; anything else = NOT SUPPORTED, recorded with its numbers.

Results seen before registration (disclosed): the PROD vol_5d BSS vs climatology on the full corpus (D-146/D-148/
D-153: ust2y +0.113, us2s10s +0.105, usdjpy +0.091, ust10y +0.049) and the research report's expectation of +0.01..
+0.04 BSS for HAR on ust10y/eurusd. No HAR forecast, no vol_20d row and no paired loss was computed before this plan
was committed. No re-tuning: a changed feature or constant needs a new trial id.
"""
from __future__ import annotations

PLAN_ID = "E1-HARVOL-2026-11-23"
SERIES = {"ust10y": False, "eurusd": True, "ust2y": False, "us2s10s": False, "usdjpy": True}  # name -> log changes
HORIZONS = (5, 20)
CUTOFF = "2024-09-30"
FULL = ("2014-09-29", CUTOFF)
RECENT = ("2020-01-01", CUTOFF)
HOLDOUT = ("2024-10-01", "2026-09-30")
SOURCES = {"ust10y": ["us_treasury"], "ust2y": ["us_treasury"], "us2s10s": ["us_treasury"],
           "eurusd": ["ecb_eurofxref"], "usdjpy": ["ecb_eurofxref"]}
CAL_SOURCES = ["fed_ddp", "frb_cleveland_nowcast"]  # FOMC calendar: federalreserve.gov terms (same as fed_ddp)
HAR_LAGS = (1, 5, 22)
EPS_FRAC = 0.01
CLIP_Z = 4.0
GRAPH_CFG = {"min_n": 30, "t_min": 2.0, "alpha": 0.05, "max_rounds": 1, "patience": 1}
GATES = {"G1": "BSS vs PROD > 0 in RECENT", "G2": "block HAC t >= 2 in RECENT", "G3": "n_rows >= 30 and n_blocks >= 30",
         "G4": "Holm adj one-sided p < 0.05 over all trials in experiments/hyp_graph/trials.jsonl",
         "G5": "D-177 verifier pass", "G6": "BSS vs PROD > 0 in FULL"}


def trial_id(series: str, h: int) -> str:
    return f"E1-HARVOL-{series}_vol_{h}d"


def spec(series: str, h: int) -> dict:
    return {"plan_id": PLAN_ID, "question": f"{series}_vol_{h}d", "series": series, "log_changes": SERIES[series],
            "horizon": h, "threshold": "median of trailing 250 H-day realised variances (>= 100)",
            "prod_features": ["log(H*sd_ewma^2/m_H)", "log(rv_H_last/m_H)/3"],
            "har_features": ["c(log((a_1+e)/s_H)-k)", "c(log((a_5+e)/s_H)-k)", "c(log((a_22+e)/s_H)-k)",
                             "sign(d_last)", "fomc_or_cpi_in_(made,made+H wd]"],
            "har_lags": list(HAR_LAGS), "eps_frac": EPS_FRAC, "clip_z": CLIP_Z,
            "learner": "brier_levers.walk LR=0.02 L2=1e-3 offset=logit(clim) clip=[0.02,0.98]",
            "windows": {"full": list(FULL), "recent_decisive": list(RECENT)}, "holdout_never_loaded": list(HOLDOUT),
            "graph_series": "RECENT block means of d=B_PROD-B_HAR over non-overlapping blocks of H rows",
            "gates": GATES, "sources": SOURCES[series] + CAL_SOURCES}


TRIALS = [(s, h) for s in SERIES for h in HORIZONS]
