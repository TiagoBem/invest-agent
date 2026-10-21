"""Batch J1 (20 Oct 2026): pre-registered factor research on JKP Global Factor Data (CC BY-NC 4.0).
Grids fixed from literature conventions before any JKP data was summarised (only coverage/dates were inspected)."""
from .jkp import DEVELOPED, THEMES
from .spec import HypothesisSpec as H

REGIONS = ("usa", "developed", "world_ex_us")
DATA = ("jkp_factors: all_regions/all_countries themes + mkt, monthly vw_cap, vintage 2026-10-20 (data through 2025-12)",)
C_T = {"bps_per_unit_turnover": 20, "stress_bps": 40, "theme_cost_bp_month": "10 (accruals..value), momentum 35, seasonality 50, STR 100; stress x2",
       "basis": "Novy-Marx & Velikov (2016) order of magnitude; long-short both legs; entering/exiting costs 20 bp per unit"}
C_C = {"bps_per_unit_turnover": 10, "stress_bps": 20, "hold_bps_month": 4, "stress_hold_bps_month": 8,
       "basis": "country index ETFs: spread+slippage 10 bp per unit turnover, ~0.4 %/yr fee+borrow"}
INVAL = ("walk-forward active return <= 0 after base costs", "Romano-Wolf adjusted p >= 0.05", "deflated Sharpe < 0.95")
UNI = ("JKP long-short theme portfolios (paper portfolios)",)


def _h(i, thesis, entry, exitr, signal, grid, bench, cost=C_T, notes=""):
    return H(i, 1, "equity", thesis, "monthly", UNI, entry, exitr, ("factor decay after publication", "paper portfolio vs implementable"),
             cost, INVAL, DATA, bench, grid, signal, "strict", notes=notes)


STATIC = [_h(f"H-J1-{r}", f"Static theme premia ({r}): published factor themes earn positive returns net of costs",
             "hold the long-short theme portfolio", "never (static)", "jkp_static",
             {"assets": [[f"{r}:{t}"] for t in THEMES] + [[f"{r}:{t}" for t in ("value", "momentum", "quality", "low_risk")]]},
             "cash", notes="13 themes + 1 combo (value+momentum+quality+low_risk) per region; family = all regions")
          for r in ("usa", "developed")]
TIMING = [_h(f"H-J2-{r}", f"Factor momentum ({r}): themes with positive trailing returns keep outperforming (Ehsani & Linnainmaa 2022)",
             "hold each theme (1/13) if trailing L-month return > 0", "drop it otherwise", "jkp_factor_tsmom",
             {"assets": [[f"{r}:{t}" for t in THEMES]], "lookback": [1, 12]}, f"ew_themes:{r}") for r in REGIONS] + \
         [_h(f"H-J3-{r}", f"Momentum crash filter ({r}): momentum fails after bear markets (Daniel & Moskowitz 2016)",
             "hold momentum if trailing 24m market excess return > 0", "cash otherwise", "jkp_mom_crash_filter",
             {"asset": [f"{r}:momentum"], "market": [f"{r}:mkt"]}, f"static:{r}:momentum") for r in ("usa", "developed")]
COUNTRY = [H("H-J4", 1, "equity", "Cross-country equity momentum (Asness, Moskowitz & Pedersen 2013): country markets trend relative to each other",
             "monthly", tuple(DEVELOPED), "long top-4 / short bottom-4 developed markets by L-month return", "rebalance monthly",
             ("crashes at reversals", "currency effects in USD returns"), C_C, INVAL, DATA, "cash",
             {"assets": [[f"{c}:mkt" for c in DEVELOPED]], "lookback": [6, 12], "n": [4]}, "jkp_country_xsmom", "strict")]
PLAN_J1 = {
    "plan_id": "J1-2026-10-20", "data": DATA[0], "development_window": "1989-01..2023-12 (panels sealed at 2023-12)",
    "locked_holdout": "2024-01..2025-12 — NEVER touched (owner rule t12u); eligible survivors only reported",
    "families": {"static": "H-J1-* (28 trials, bench cash)", "timing": "H-J2-*, H-J3-* (8 trials, bench = static counterpart)",
                 "country": "H-J4 (2 trials, bench cash)"},
    "gates": ["Romano-Wolf p < 0.05 (stricter than batch 1: MT v2 simulated size ~1.3-1.6x nominal)", "DSR >= 0.95 (n_trials = family)",
              "walk-forward active CI90 lower > 0 after base costs", "walk-forward active > 0 after stress costs"],
    "walk_forward": "expanding >= 120 months, 36-month blocks, purge 1 + embargo 1",
    "also_reported": "pre-2005 vs post-2005 split of WF active returns (publication-decay check), descriptive only"}
