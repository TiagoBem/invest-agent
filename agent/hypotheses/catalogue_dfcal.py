"""DFCAL (21 Oct 2026, ~09:50 Lisbon): retrospective calibration of the daily routine's two deterministic forecast rules,
registered before any result. Development = evaluation dates <= 2024-09-30; later data untouched (holdout)."""
from .spec import HypothesisSpec as H

_C = dict(horizon="30 calendar days", entry_rule="one forecast per weekday as_of at 08:30 Lisbon using the routine's input window",
          exit_rule="last official observation dated <= as_of + 30 days", est_costs={"note": "forecast accuracy only, no trading"},
          pit_basis="strict", notes="agent/studies/daily_rules_backtest.py calls agent.daily.forecasts unchanged")
SPECS = [
    H("H-DFX1-CAL", 1, "fx", thesis="DF-FX/1 (zero-drift lognormal 80% interval from 90-day realised vol) is calibrated and beats the 90-day min-max range on interval score",
      universe=("ECB EUR/USD reference rate",), risks=("overlapping 30-day outcomes", "vol clustering", "1999-2000 euro launch"),
      invalidation=("80% coverage outside [0.75, 0.85]", "mean relative interval-score difference vs range >= 0 or its 95% moving-block (63) bootstrap upper bound >= 0",
                    "better than the range in < 75% of calendar years"),
      data_requirements=("ecb_eurofxref:hist (studies snapshot 2026-10-20)",), benchmark="min-max range of the same 90-day window",
      param_grid={"rule": ["DF-FX/1"]}, signal="dfx1", **_C),
    H("H-DFR1-BRIER", 1, "rates_duration", thesis="DF-RATES/1 (Laplace-smoothed YTD frequency of 21-row increases) has lower Brier than p = 0.5 for 'UST 10Y above latest in 30 days'",
      universe=("US Treasury 10-year par yield",), risks=("overlapping outcomes", "trend regimes (1990-2020 secular decline)", "short YTD windows early in the year"),
      invalidation=("mean Brier difference vs 0.5 >= 0 or its 95% moving-block (63) bootstrap upper bound >= 0", "better than the coin in < 75% of calendar years"),
      data_requirements=("us_treasury_par_yield:1990..2024 (studies snapshots 2026-10-20)",), benchmark="random walk p = 0.5",
      param_grid={"rule": ["DF-RATES/1"]}, signal="dfr1", **_C),
]
PLAN = {"plan_id": "DFCAL-2026-10-21", "ids": [s.hypothesis_id for s in SPECS], "trials": 2,
        "windows": {"fx": ["1999-04-01", "eval <= 2024-09-30"], "rates": ["1990-01-01", "eval <= 2024-09-30"]},
        "decision": "failure => propose to Tiago replacing/relabelling the rule after the 27 Oct test week (no daily change now); pass => keep, still no skill claim for returns",
        "multiplicity": "2 separate decisions; 95% two-sided CI = one-sided 2.5% each (Bonferroni 5%/2)",
        "red_team": "scripts/dfcal_redteam.py: PIT/no-post-2024-09 data, non-overlapping subsample (every 22nd origin), halves, vol terciles (FX), reliability (rates), "
                    "long-window vol variant (diagnostic only, not a new trial)"}
