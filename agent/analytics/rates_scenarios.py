"""Deterministic rate-scenario analytics on the official US Treasury par curve, and MODEL portfolios on generic
mandates (clearly labelled: not Tiago's holdings, not a recommendation, no sizing for any real person).

Bond maths (par bonds, semi-annual coupons, coupon = par yield, bond-equivalent yields):
  price(y', T) = sum_{k=1..2T} (c/2)/(1+y'/2)^k + 100/(1+y'/2)^(2T)     (exact repricing; no duration approximation)
  modified duration of a par bond = (1/y) * (1 - (1+y/2)^(-2T))
Bills (<= 1 year) are treated as single-period instruments at their bond-equivalent par yield (approximation, labelled).
Scenarios are instantaneous parallel / slope shocks; `one_year_carry_breakeven` is the parallel rise that offsets one
year of coupon income (y / modified duration) — a first-order figure, not a forecast."""
TENOR_YEARS = {"1Mo": 1 / 12, "2Mo": 2 / 12, "3Mo": 0.25, "4Mo": 4 / 12, "6Mo": 0.5, "1Yr": 1.0, "2Yr": 2.0, "3Yr": 3.0,
               "5Yr": 5.0, "7Yr": 7.0, "10Yr": 10.0, "20Yr": 20.0, "30Yr": 30.0}

MODEL_MANDATES = {   # generic, labelled model portfolios (weights by tenor); NOT personalised
    "MODEL-CASH-LIKE": {"label": "Model: cash-like (bills)", "weights": {"3Mo": 0.5, "6Mo": 0.5}},
    "MODEL-LADDER-1-10": {"label": "Model: 1–10y Treasury ladder", "weights": {"1Yr": 0.2, "2Yr": 0.2, "3Yr": 0.2, "5Yr": 0.2, "10Yr": 0.2}},
    "MODEL-BARBELL-2-30": {"label": "Model: 2y/30y barbell", "weights": {"2Yr": 0.5, "30Yr": 0.5}},
    "MODEL-BULLET-10": {"label": "Model: 10y bullet", "weights": {"10Yr": 1.0}},
}
SCENARIOS = {
    "parallel_up_100bp": lambda T: 0.01, "parallel_down_100bp": lambda T: -0.01,
    "parallel_up_50bp": lambda T: 0.005, "bear_steepener_10y_plus_50bp": lambda T: 0.005 * min(T, 10) / 10,
    "bull_flattener_long_minus_50bp": lambda T: -0.005 * min(T, 30) / 30,
}


def par_price(y_new: float, coupon: float, T: float) -> float:
    if T <= 1.0:                                   # bill approximation: one period of length T
        return 100 * (1 + coupon * T) / (1 + y_new * T)
    n = round(2 * T)
    v = 1 / (1 + y_new / 2)
    return sum(coupon / 2 * 100 * v ** k for k in range(1, n + 1)) + 100 * v ** n


def mod_duration(y: float, T: float) -> float:
    if T <= 1.0:
        return T / (1 + y * T)
    return (1 / y) * (1 - (1 + y / 2) ** (-2 * T))


def tenor_metrics(curve: dict) -> dict:
    """curve {tenor: par yield (decimal)} -> per tenor: yield, modified duration, DV01 per 100, breakeven, scenario P&L."""
    out = {}
    for t, y in curve.items():
        if t not in TENOR_YEARS or y is None:
            continue
        T = TENOR_YEARS[t]
        md = mod_duration(y, T)
        sc = {k: par_price(y + f(T), y, T) / 100 - 1 for k, f in SCENARIOS.items()}
        out[t] = {"years": T, "yield": y, "mod_duration": md, "dv01_per_100": md * 100 * 1e-4,
                  "one_year_carry_breakeven_bp": (y / md) * 1e4 if T > 1.0 else None, "scenario_price_change": sc}
    return out


def mandate_metrics(curve: dict) -> dict:
    tm = tenor_metrics(curve)
    out = {}
    for mid, m in MODEL_MANDATES.items():
        w = m["weights"]
        if any(t not in tm for t in w):
            out[mid] = {"label": m["label"], "status": "unavailable", "missing": [t for t in w if t not in tm]}
            continue
        agg = lambda f: sum(wt * f(tm[t]) for t, wt in w.items())  # noqa: E731
        out[mid] = {"label": m["label"], "status": "ok", "weights": w,
                    "yield": agg(lambda x: x["yield"]), "mod_duration": agg(lambda x: x["mod_duration"]),
                    "scenario_price_change": {k: agg(lambda x, k=k: x["scenario_price_change"][k]) for k in SCENARIOS},
                    "caveat": "model portfolio on a generic mandate; not personalised; ignores reinvestment, roll-down, "
                              "taxes and costs; instantaneous shocks"}
    return out
