"""Study F1v2 (21 Oct 2026, ~02:05 Lisbon): registered before any F1v2 result. New ids; F1 (H-SF1-*) untouched."""
from .spec import HypothesisSpec as H

_C = dict(horizon="1 fiscal year, at each 10-K filing", universe=("US SEC 10-K filers, revenue >= $10M (F1 rows)",),
          entry_rule="forecast at 10-K filing date", exit_rule="outcome at next 10-K",
          risks=("NT/10-K/A flags are firm types", "survivorship of filers", "early NT window incomplete (2009)"),
          est_costs={"note": "accuracy only"}, data_requirements=("sec_edgar companyfacts bulk 2026-10-20", "EDGAR full-index 2009-2023", "F1 rows"),
          pit_basis="strict", notes="agent/studies/fundamental_v2.py; test years 2013-2023; vault origins >= 2024 untouched")
SPECS = [
    H("H-SF1V2-rev-point", 1, "equity", thesis="Adding the NT late-filing flag to F1-M3 lowers out-of-sample revenue-growth MAE", **_C,
      invalidation=("relative MAE V2/M3 >= 1", "Holm(3) year-clustered one-sided p >= 0.05", "better than M3 in < 8 of 11 years"),
      benchmark="F1-M3 (as published)", param_grid={"model": ["M3+NT"]}, signal="f1v2_point"),
    H("H-SF1V2-rev-int", 1, "equity", thesis="Conditional past-OOS residual quantiles (size tercile x 10-K/A-or-NT flag) give better 80% revenue intervals than F1's in-sample quantiles", **_C,
      invalidation=("interval score not lower", "Holm(3) p >= 0.05", "coverage not closer to 80% in >= 8 of 11 years"),
      benchmark="F1-M3 in-sample residual quantiles", param_grid={"cells": ["size_tercile x flag"]}, signal="f1v2_int"),
    H("H-SF1V2-eps-int", 1, "equity", thesis="Same conditional quantiles improve 80% EPS-change intervals around F1-M3", **_C,
      invalidation=("interval score not lower", "Holm(3) p >= 0.05", "coverage not closer to 80% in >= 8 of 11 years"),
      benchmark="F1-M3 in-sample residual quantiles", param_grid={"cells": ["size_tercile x flag"]}, signal="f1v2_int"),
]
PLAN = {"plan_id": "F1V2-2026-10-21", "ids": [s.hypothesis_id for s in SPECS], "trials": 3,
        "baselines": "random walk (y_hat 0), F1-M3 point, F1 in-sample-quantile intervals; diagnostic: pooled past-OOS quantiles",
        "red_team": "scripts/f1v2_redteam.py: NT-flag permutation placebo within year, subperiods 2013-17/2018-23, NT vs non-NT rows, "
                    "beta_NT sign across refits, coverage by size tercile and year, conditional vs pooled past-OOS quantiles"}
