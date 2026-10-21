"""First batch of pre-registered hypotheses (t11u, 20 Oct 2026). Parameters are fixed small grids chosen from the
literature's conventional values BEFORE any run; every grid point is a counted trial."""
from .spec import HypothesisSpec as H

R_COST = {"bps_per_unit_turnover": 2, "stress_bps": 10, "basis": "Treasury futures/ETF-like execution; FX not involved (USD local)"}
F_COST = {"bps_per_unit_turnover": 3, "stress_bps": 15, "basis": "G10 spot/forward execution vs ECB fix; ECB fixings are mid rates"}
R_DATA = ("us_treasury: par yields 1990-2026 (studies/)",)
F_DATA = ("ecb_eurofxref: reference rates 1999-2026 (studies/)", "bis: WS_CBPOL monthly policy rates (deposit-rate proxy)")
R_UNI = ("UST 10Y constant-maturity par bond (approx. returns)", "UST 3M bill (cash)")
F_UNI = ("USD", "JPY", "GBP", "CHF", "SEK", "NOK", "AUD", "CAD", "NZD")


def _r(i, thesis, entry, exitr, signal, grid, risks, inval, notes=""):
    return H(i, 1, "rates_duration", thesis, "monthly rebalance", R_UNI, entry, exitr, risks, R_COST, inval, R_DATA,
             "bh_10y", grid, signal, "strict", notes=notes)


def _f(i, thesis, entry, exitr, signal, grid, risks, inval, family="fx"):
    return H(i, 1, family, thesis, "monthly rebalance", F_UNI, entry, exitr, risks, F_COST, inval, F_DATA,
             "fx_none", grid, signal, "assumption",
             notes="FX excess returns use BIS policy rates as deposit proxies with assumed availability at month end")


INVAL_R = ("walk-forward active return vs buy-and-hold 10Y <= 0 after base costs",
           "multiple-testing adjusted p >= 0.10", "deflated Sharpe < 0.95")
INVAL_F = ("walk-forward excess return vs EUR cash <= 0 after base costs", "multiple-testing adjusted p >= 0.10",
           "deflated Sharpe < 0.95")

BATCH1 = [
    _r("H-R1", "Bond time-series momentum: trends in bond excess returns persist (Moskowitz-Ooi-Pedersen 2012)",
       "hold 10Y if its trailing L-month return exceeds cash", "switch to cash otherwise", "tsmom_10y",
       {"lookback": [3, 6, 12]}, ("whipsaw at turning points", "missing term premium while in cash"), INVAL_R),
    _r("H-R2", "Yield trend-following: yields below their moving average signal a falling-yield regime",
       "hold 10Y if 10Y yield < W-month average", "cash otherwise", "yield_trend_10y", {"window": [6, 12]},
       ("whipsaw", "regime shifts"), INVAL_R),
    _r("H-R3", "Curve carry: a steep curve compensates for duration risk (term premium / carry)",
       "hold 10Y if 10Y-3M slope > threshold", "cash otherwise", "slope_carry_10y", {"threshold": [0.0, 0.01]},
       ("inversions can persist while long yields fall", "slope proxies expectations not premia"), INVAL_R),
    _r("H-R4", "Mean reversion after large yield rises (overshooting)", "hold 10Y after a 12m rise > jump",
       "cash otherwise", "yield_reversion_10y", {"jump": [0.005, 0.01], "base": [0.0]},
       ("secular rising-yield regimes", "few events"), INVAL_R),
    _r("H-R5", "Macro regime filter: duration pays in easing cycles (3M bill falling)", "hold 10Y if 3M yield < its level K months ago",
       "cash otherwise", "easing_regime_10y", {"k": [3, 6]}, ("easing priced before it happens", "few cycles"), INVAL_R),
    _r("H-R6", "Duration rotation on curve steepness relative to history", "hold 10Y when 2s10s > trailing median",
       "hold 2Y otherwise", "curve_rotation", {"window": [12, 36]}, ("noisy slope", "lower carry in 2Y"), INVAL_R),
    _f("H-F1", "FX time-series momentum (carry-inclusive excess returns trend)", "long/short each currency by sign of trailing L-month excess return",
       "rebalance monthly", "fx_tsmom", {"lookback": [3, 12]}, ("crashes at reversals", "crowding"), INVAL_F),
    _f("H-F2", "FX carry: high-rate currencies earn a premium (forward-premium puzzle)", "long N highest, short N lowest policy rates",
       "rebalance monthly", "fx_carry", {"n": [2, 3]}, ("carry crashes in risk-off", "policy rate != deposit rate"), INVAL_F),
    _f("H-F3", "Short-horizon FX reversal (liquidity provision)", "long N worst / short N best over L months",
       "rebalance monthly", "fx_reversal", {"lookback": [1, 3], "n": [2, 3]}, ("momentum regimes",), INVAL_F),
    _f("H-F4", "Cross-sectional FX momentum (Menkhoff et al. 2012)", "long N best / short N worst over L months",
       "rebalance monthly", "fx_xs_momentum", {"lookback": [3, 12], "n": [3]}, ("reversals", "crowding"), INVAL_F),
    _f("H-F5", "Long-horizon FX value proxy: 3-5y reversal toward fair value", "long N worst / short N best over 36-60 months",
       "rebalance monthly", "fx_reversal", {"lookback": [36, 60], "n": [3]}, ("no PPP anchor; trend can persist",), INVAL_F),
]

BLOCKED = [
    H("H-E1", 1, "equity", "Cross-sectional equity momentum 12-1 (Jegadeesh-Titman)", "monthly", ("US large caps (SEC universe U/1)",),
      "long top-N by 12-1 total return", "rebalance monthly", ("momentum crashes", "survivorship"),
      {"bps_per_unit_turnover": 10}, ("no excess return net of costs OOS",), ("validated adjusted daily prices",),
      "equal_weight_universe", {"lookback": [12], "n": [5]}, "eq_xs_momentum", "strict", "blocked", ("data_source",),
      "Alpha Vantage free tier: TIME_SERIES_DAILY compact = last 100 bars, full/adjusted are premium; storage terms unclear"),
    H("H-E2", 1, "equity", "Quality: high FCF margin / ROIC firms outperform after costs", "quarterly", ("US large caps",),
      "long top quintile of SEC screen composite", "rebalance on filings", ("value/quality crowding",),
      {"bps_per_unit_turnover": 10}, ("no excess return OOS",), ("SEC fundamentals (have)", "validated prices (missing)"),
      "equal_weight_universe", {}, "", "strict", "blocked", ("data_source",)),
]
