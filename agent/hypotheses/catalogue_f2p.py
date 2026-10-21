"""H-SF2P-OLS (21 Oct 2026, ~11:01 Lisbon): prospective F2. Forecasts registered in studies/forecasts/f2_prospective.jsonl
(batch F2P-2026-10-21, 2,830 forecasts) before their target filings; scored as filings arrive."""
from .spec import HypothesisSpec as H

SPECS = [H("H-SF2P-OLS", 1, "equity",
           thesis="The holdout-validated F2 OLS keeps beating the seasonal random walk on next-quarter YoY revenue growth when forecasts are registered before the filings (Q3 2026 season)",
           horizon="1 fiscal quarter", universe=("US SEC filers with an unresolved latest quarter on 2026-10-21 (2,830)",),
           entry_rule="forecast registered 2026-10-21 from the SEC bulk of 21 Oct (filings to 2026-10-20)",
           exit_rule="first filing reporting the target quarter; filed on/before 2026-10-21 => void",
           risks=("late/delinquent filers never resolve", "tag changes across filings", "single season = one common macro shock"),
           est_costs={"note": "accuracy only"}, invalidation=("OLS/SRW MAE ratio >= 1", "firm-bootstrap 95% upper bound >= 1"),
           data_requirements=("sec companyfacts bulk vintages after 2026-10-21",), benchmark="SRW (y_hat 0); secondary SRWD, RW",
           param_grid={"model": ["F2-OLS/holdout-2026-10-21"]}, signal="f2_prospective",
           notes="final verdict on the 2027-01-15 vintage; interim scores reported only")]
