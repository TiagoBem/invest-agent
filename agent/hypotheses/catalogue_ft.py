"""Plan FT-2026-10-21 (JKP factor timing / selection), registered ~11:10 Lisbon before any result. 9 configs = 9 trials."""
from .spec import HypothesisSpec as H

MODELS = ("MOM", "RIDGE", "GBM")
QS = (0.10, 0.20, 0.33)
_C = dict(horizon="1 month", universe=("JKP 153 long-short factors, USA (primary); world ex-US and emerging regions (replication)",),
          entry_rule="start of month t+1, top-q of model score over eligible factors (60m history), equal weight",
          exit_rule="monthly rebalance", est_costs={"switch_bp_per_unit_one_way_turnover": 30, "stress": 60},
          risks=("factor definitions chosen ex post by the literature", "long-short paper portfolios, no implementable vehicle", "overlapping themes"),
          data_requirements=("jkp 2026-10-20 vintage (CC BY-NC 4.0)",), benchmark="equal-weight all eligible factors (EW); market reported",
          pit_basis="strict", notes="agent/studies/factor_timing.py; dev months <= 2023-12; holdout 2024-01..2025-12 untouched")
INV = ("mean net active return vs EW (USA 1990-2023) <= 0", "Romano-Wolf (9 configs) p >= 0.05", "DSR (9 trials) <= 0.95",
       "either half (1990-2006, 2007-2023) active <= 0", "stress-cost (60 bp) active <= 0", "plan PBO (CSCV, S=16) >= 0.5",
       "world ex-US 2000-2023 active <= 0 or Newey-West t <= 1.65")
SPECS = [H(f"H-FT-{m}-q{int(q * 100)}", 1, "equity", thesis={"MOM": "Factor momentum: factors with high past-12m returns keep outperforming the EW factor portfolio",
                                                            "RIDGE": "A regularised linear model on factor momentum, reversal, volatility, Sharpe and market state selects factors that beat EW",
                                                            "GBM": "Gradient boosting on the same features captures non-linear/state interactions and selects factors that beat EW"}[m],
           invalidation=INV, param_grid={"model": [m], "q": [q]}, signal=f"ft_{m.lower()}", **_C)
         for m in MODELS for q in QS]
PLAN = {"plan_id": "FT-2026-10-21", "ids": [s.hypothesis_id for s in SPECS], "trials": 9,
        "windows": {"usa_oos": ["1990-01", "2023-12"], "replication_oos": ["2000-01", "2023-12"], "holdout": ["2024-01", "2025-12"]},
        "gates": list(INV), "promotion": "all gates => supported_in_development only; holdout needs Tiago; never grade A without an implementable vehicle",
        "dsr": "n_trials 9 (also reported with 9 + 78 prior JKP trials)", "red_team": "scripts/ft_redteam.py: ML vs MOM increment, random-selection placebo, "
        "break-even cost, post-2010, emerging, look-ahead assertions"}
