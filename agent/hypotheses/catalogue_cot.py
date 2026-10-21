"""Batch COT1 (21 Oct 2026): pre-registered COT positioning experiments. Registered BEFORE any COT signal or result was
computed (only data coverage/validation was inspected). Large-trader direction is NOT assumed: contrarian and
trend-following versions are both tested and counted."""
from .spec import HypothesisSpec as H

FAMS = {"fx": ("CME FX futures vs USD: EUR, JPY, GBP, CHF, CAD, AUD, NZD (ECB-fix futures proxy incl. carry)",),
        "rates": ("CBT Treasury futures 2Y, 5Y, 10Y note, Bond (YIELD-CHANGE PROXY: synthetic par bonds 2/5/7/20Y minus 3M bill)",),
        "commodity": ("NYMEX WTI, Henry Hub natural gas (EIA SPOT PROXY; no roll yield)",)}
COST = {"fx": {"bps_per_unit_turnover": 2, "stress_bps": 6, "hold_bps_week": 0.1, "stress_hold_bps_week": 0.4},
        "rates": {"bps_per_unit_turnover": 2, "stress_bps": 6, "hold_bps_week": 0.1, "stress_hold_bps_week": 0.4},
        "commodity": {"bps_per_unit_turnover": 5, "stress_bps": 15, "hold_bps_week": 0.5, "stress_hold_bps_week": 1.5}}
DATA = ("cftc_cot legacy futures-only + TFF/disaggregated futures-only, historical compressed files, vintage 2026-10-21",
        "prices: ECB reference rates + BIS policy rates (FX); US Treasury par yields (rates); EIA spot (commodities)")
INV = ("Romano-Wolf adjusted p >= 0.05 (family)", "deflated Sharpe < 0.95", "walk-forward CI90 lower bound <= 0",
       "stress-cost return <= 0", "alpha vs price-momentum baseline Newey-West t <= 1.65")
SPECS = [
    ("COT1", "Contrarian at positioning extremes: speculators (non-commercials) at 3y/5y extremes of net/OI are crowded -> fade",
     "s_contra", {"W": [156, 260], "h": [1, 4, 12]}, "zero"),
    ("COT2", "Positioning trend (flow momentum): rising speculator net/OI predicts continued price move (follow the flow)",
     "s_spec_trend", {"n": [1, 4], "h": [1, 4, 12]}, "zero"),
    ("COT3", "Hedger signal: commercials' net/OI z-score (3y/5y) predicts direction (hedgers informed / liquidity providers paid)",
     "s_hedger", {"W": [156, 260], "h": [4, 12]}, "zero"),
    ("COT4", "Price-positioning divergence: when 12w price momentum and the 4w speculator flow disagree, follow the flow",
     "s_divergence", {"h": [4, 12]}, "zero"),
    ("COT5", "COT as filter: 12w price momentum only when speculators are NOT at a 3y extreme beats plain price momentum",
     "s_mom_filter", {"h": [4, 12]}, "pmom"),
    ("COT6", "Real money vs fast money (TFF): asset-manager minus leveraged-fund z-score predicts direction (FX/rates; 2006+)",
     "s_am_lev", {"h": [4, 12]}, "zero"),
    ("COT7", "FX carry with crowding filter: drop carry legs where speculators are at a 3y extreme in the carry direction "
     "(Brunnermeier, Nagel & Pedersen 2008) beats unfiltered weekly carry", "carry_filter", {"h": [1]}, "carry"),
    ("COT8", "Crowding predicts volatility: |z3y| of speculator net/OI adds to trailing realised volatility in forecasting "
     "the next 4 weeks' mean absolute return (out-of-sample MAE, Diebold-Mariano)", "vol_forecast", {"h": [4]}, "trailing_vol"),
]
APPLIES = {"fx": ["COT1", "COT2", "COT3", "COT4", "COT5", "COT6", "COT7", "COT8"],
           "rates": ["COT1", "COT2", "COT3", "COT4", "COT5", "COT6", "COT8"],
           "commodity": ["COT1", "COT2", "COT3", "COT4", "COT5", "COT8"]}


def specs():
    out = []
    for fam, ids in APPLIES.items():
        for sid, thesis, sig, grid, bench in SPECS:
            if sid not in ids:
                continue
            out.append(H(f"H-{sid}-{fam}", 1, "macro_regime" if fam == "commodity" else ("fx" if fam == "fx" else "rates_duration"),
                         thesis, "weekly decisions; holding 1-12 weeks (overlapping)", FAMS[fam],
                         "position at the first price date after the COT release (15:30 ET)", "overlapping h-week holding; weekly rebalance",
                         ("positioning is public, may already be priced", "proxy prices (see universe)", "regime dependence"),
                         COST[fam], INV, DATA, bench, grid, sig, "assumption_lagged",
                         notes="COT availability: CFTC release schedule rule + documented delays (agent/cot/calendar.py); vol-targeted 10%/yr per market, cap 3x"))
    return out


PLAN = {"plan_id": "COT1-2026-10-21", "dev_window": "decisions 2001-01..2024-09 (E_{j+1} < 2024-10-01)",
        "holdout": "2024-10..2026-09 LOCKED and never built into a panel; post-2026-09 data also unused",
        "trial_count": "every grid point counted: fx 24, rates 23, commodity 21 (68 incl. the three COT8 forecast trials)",
        "baselines": "zero (excess returns), buy-and-hold long, price-only 12w momentum, weekly FX carry (COT7), trailing vol (COT8)",
        "walk_forward": "expanding train >= 260 weeks, test blocks 104 weeks, purge+embargo 12 weeks; grid chosen on train mean",
        "mt": "MT v2 Romano-Wolf per family (block 12 weeks), White RC, Hansen SPA; gate RW p<0.05; DSR with family n_trials",
        "gates": list(INV), "stability": "subperiods 2001-08 / 2009-16 / 2017-24, rolling 52w IC",
        "costs": COST}


# ---- COT6R (21 Oct 2026, after COT1 ran): PIT correction found by the red team — TFF history before 2010-07-20 was
# backcast and only released 2010-12-03; v1 treated it as available on the normal schedule. Same thesis/grid/costs.
def specs_6r():
    from dataclasses import replace
    return [replace(s, hypothesis_id=s.hypothesis_id.replace("COT6", "COT6R"),
                    notes=s.notes + "; RE-RUN of " + s.hypothesis_id + " with TFF first-publication availability (backcast history "
                    "usable only from 2010-12-03); original records kept")
            for s in specs() if s.hypothesis_id.startswith("H-COT6-")]


PLAN_6R = {"plan_id": "COT6R-2026-10-21", "references": "COT1-2026-10-21 H-COT6-fx/rates (records untouched)",
           "change": "TFF availability = max(release rule, 2010-12-03) for as-of < 2010-07-20; no signal before 2010-12-03",
           "mt": "Romano-Wolf recomputed over the family with COT6R in place of COT6; all other trials identical (not re-recorded)",
           "trials": 4}
