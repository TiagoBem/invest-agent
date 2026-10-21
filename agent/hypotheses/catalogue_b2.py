"""Batch 2 (20 Oct 2026): FX carry (batch 1-R H-F2R, fixed n=2, rate_lag=1, NOT re-tuned) with pre-registered BLS
macro regime filters. Filters and thresholds fixed from literature conventions before any filtered result was seen."""
from .catalogue_1r import F_COST
from .spec import HypothesisSpec as H

DATA = ("ecb_fx", "bis_policy_rates (lag 1m)", "bls: CUUR0000SA0 (unrevised), LNS14000000 (latest vintage; revision bias) — usable from month+2")
INVAL = ("walk-forward active return vs unfiltered carry <= 0", "Romano-Wolf adjusted p >= 0.05", "deflated Sharpe < 0.95")
FILTERS = {"unemp_not_rising": "US unemployment 3m avg not above its value 3 months earlier (risk-on / no labour-market deterioration)",
           "sahm_ok": "Sahm-style indicator < 0.5pp (Sahm 2019): no recession signal",
           "cpi_yoy_below_4": "US CPI-U NSA y/y < 4% (Lustig-Roussanov-Verdelhan: carry crashes cluster in stress/high-uncertainty regimes)"}
B2 = [H(f"H-B2-{k}", 1, "fx", f"Carry crashes cluster in bad macro states; holding carry only when {d} improves carry net of costs",
        "monthly", ("G10 vs EUR (ECB reference rates)",), "carry n=2 when filter on", "EUR cash when filter off",
        ("filter lag (BLS month+2)", "few regime switches", "revision bias in unemployment"), F_COST, INVAL, DATA,
        "signal:fx_carry_n2", {"filter": [k]}, "fx_carry_regime", "assumption_lagged",
        notes="References H-F2R (batch 1-R). No parameter tuning: one trial per filter.") for k, d in FILTERS.items()]
PLAN_B2 = {"plan_id": "B2-2026-10-20", "references": "BATCH1R-2026-10-20 H-F2R (n=2, rate_lag=1)",
           "benchmark": "unfiltered carry n=2 (same costs)", "trials": 3, "mt": "MT v2 Romano-Wolf, SPA, White RC; gate RW p<0.05",
           "gates": "RW p<0.05, DSR>=0.95 (n_trials=3), WF CI90 lower>0, stress>0", "development_window": "fx 2004-03..2024-09 (sealed at 2024-10)",
           "holdout": "never touched", "pit": "AuditedView: BLS month k used only when first day of k+2 <= decision time"}
