"""Batch 1-R (corrected re-run of batch 1, 20 Oct 2026). Same theses, signals and grids as batch 1 (no re-tuning);
ids suffixed 'R'; data/cost/PIT corrections per reports/batch1_audit_2026-10-20.md."""
from dataclasses import replace

from .catalogue import BATCH1

R_NOTE = ("Corrected re-run of {o} (batch 1). Exact par-bond holding-period returns incl. coupon carry and roll-down "
          "(data_v2). RATE-MOVEMENT STUDY ON SYNTHETIC CONSTANT-MATURITY BONDS, NOT AN INVESTABLE RETURN.")
F_NOTE = ("Corrected re-run of {o} (batch 1). Forward-equivalent excess returns, money-market day counts, policy-rate "
          "signals lagged 1 month (rate_lag=1), holding/roll cost 0.5 bp/month on gross exposure (stress 2 bp).")
F_COST = {"bps_per_unit_turnover": 3, "stress_bps": 15, "hold_bps_month": 0.5, "stress_hold_bps_month": 2.0,
          "basis": "spread+slippage on weight changes vs ECB fix; monthly forward roll on gross exposure"}

BATCH1R = []
for s in BATCH1:
    if s.family == "rates_duration":
        BATCH1R.append(replace(s, hypothesis_id=s.hypothesis_id + "R", notes=R_NOTE.format(o=s.hypothesis_id),
                               universe=("UST 10Y/2Y synthetic constant-maturity par bonds (exact pricing)", "UST 3M bill (cash)")))
    else:
        BATCH1R.append(replace(s, hypothesis_id=s.hypothesis_id + "R", notes=F_NOTE.format(o=s.hypothesis_id), est_costs=F_COST,
                               pit_basis="assumption_lagged" if s.signal == "fx_carry" else "strict"))
CARRY = next(s for s in BATCH1R if s.hypothesis_id == "H-F2R")
SENS = [replace(CARRY, hypothesis_id="H-F2R-L0", pit_basis="lookahead_prone_sensitivity",
                notes="Sensitivity only: rate_lag=0 (batch-1 timing; fails the PIT assertion, run with the unaudited view)"),
        replace(CARRY, hypothesis_id="H-F2R-L2", pit_basis="assumption_lagged",
                notes="Sensitivity only: rate_lag=2")]
PLAN_1R = {
    "plan_id": "BATCH1R-2026-10-20", "references": "BATCH1-2026-10-20 (records untouched)",
    "changes": ["exact bond pricing with carry + roll-down", "FX forward-equivalent excess return, ACT/360|365",
                "policy-rate signals lag 1 month (PIT assertion)", "FX holding cost 0.5 bp/month (stress 2)",
                "multiple testing v2 (bootstrap-sd studentization, (1+cnt)/(1+B))", "panels sealed at 2024-09",
                "holdout vault never touched (owner rule t12u): survivors reported as eligible only"],
    "gates": "unchanged from batch 1 (RW p<0.10, DSR>=0.95 with n_trials incl. sensitivity runs, WF CI90 lower>0, stress>0)",
    "development_window": "rates 1993-05..2024-09; fx 2004-03..2024-09"}
