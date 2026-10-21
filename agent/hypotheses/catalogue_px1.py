"""Plan PX1-2026-10-21 (pre-registered 21 Oct 2026 ~17:40 Lisbon, BEFORE any return was computed on these data).

First price-based tests on FREE licence-cleared prices (D-095): IEX HIST month-end closes (IEX venue last
regular-session trade; validated vs the SEC fails-to-deliver official close: median abs error 0.08 %, liquid names
0.04 %; reports/iex_hist_validation_2026-10-21.json), SEC identity (Form 4 issuerTradingSymbol -> CIK, point in time)
and SEC fundamentals/events already in the cache. Monthly calendar-time versions of the blocked daily event specs
H-EV1/H-EV3/H-EV4/H-NT (those stay blocked as specified: daily, size/BM-matched) plus revenue surprise, momentum and
reversal controls.

Common design (frozen):
- universe at formation month-end t: IEX symbols mapped to an SEC CIK at t, IEX close >= $5, >= 20 IEX regular-session
  trades that day; equal-weighted; return = next month-end close / close - 1, split-adjusted by SEC cover-page shares,
  unconfirmed jumps dropped, NO dividends (price returns).
- development window: formation 2017-12 .. holding months ending <= 2024-09-30. Locked holdout 2024-10..2026-09 sealed.
- event portfolios (H-EV1M, H-EV3M, H-NTM): active = signed (portfolio - EW universe); overlapping cohorts for h > 1
  (Jegadeesh-Titman: each month holds the last h formation cohorts equally).
- spread portfolios (H-EV4M, H-SURM, H-MOMM, H-REVM): active = signed (top - bottom quantile).
- costs: 25 bps per unit one-way turnover of the active book (stress 50 bps).
- delisting: baseline = symbol-months without a next close are dropped; stress = -30 % for names that vanish from IEX
  for good during the holding month. Both must pass.
- gate SUPPORTED-in-dev (all): net active mean > 0 with Newey-West t > 2 (lag h), Romano-Wolf adjusted p < 0.05 across
  the 16 PX1 trials, same sign in both halves (formation <= 2021-03 vs later), passes the -30 % delisting stress and the
  50 bps cost stress. Batch PBO (CSCV, S=8) reported; PBO > 0.5 flags the batch as overfit-prone.
- anything else = NOT SUPPORTED. No re-tuning on these data; a new version needs a new id."""
from .spec import HypothesisSpec as H

PLAN = {"plan_id": "PX1-2026-10-21", "trials": 16, "dev_window": ["2017-12", "2024-09"], "holdout": ["2024-10", "2026-09"],
        "gate": "net active mean>0, NW t>2, Romano-Wolf p<0.05 (16 trials), same sign both halves, -30% delist stress, 50bps stress",
        "data": ["IEX HIST month-end bars (D-095)", "SEC insider data sets (symbol->CIK, insider events)", "SEC companyfacts (shares, revenue)",
                 "SEC full-index NT filings", "SEC corporate events (buyback, net issuance)"],
        "results_before_registration": "none: no returns computed on IEX data before this record"}
COST = {"bps_per_unit_turnover": 25, "stress_bps": 50}
DATA = ("iex_hist month-end bars 2016-12..2024-09", "sec insider data sets (issuerTradingSymbol)", "sec companyfacts dei shares")
UNI = ("US stocks traded on IEX at t, mapped to an SEC CIK, close >= $5, >= 20 IEX trades on the formation day",)
RISKS = ("IEX last trade != official close (validated ~0.08% median)", "no dividends", "unknown delisting returns",
         "2017-2024 is one regime-heavy sample (COVID)", "small/illiquid names")
INV = ("net active mean <= 0 or NW t <= 2", "Romano-Wolf p >= 0.05", "sign flips between halves", "fails -30% delisting or 50bps stress")


def _h(i, thesis, entry, exitr, horizon, grid, signal, bench="ew_universe", notes=""):
    return H(i, 1, "equity", thesis, horizon, UNI, entry, exitr, RISKS, COST, INV, DATA, bench, grid, signal, "strict", "active", (), notes)


SPECS = [
    _h("H-EV1M", "Clusters of officer/director open-market purchases (>= 2 buy filings by officers/directors in the month) predict positive "
       "abnormal returns (Lakonishok & Lee 2001; Cohen, Malloy & Pomorski 2012) - monthly IEX version of H-EV1",
       "long EW at month-end t the names whose cluster became available (filed + 1 day) in month t", "hold h months (overlapping cohorts)",
       "1, 3, 6 months", {"horizon_m": [1, 3, 6]}, "px1_insider_cluster"),
    _h("H-NTM", "Late-filing notices (NT 10-K / NT 10-Q) signal distress and predict negative abnormal returns - monthly IEX version of H-NT",
       "short (signed -1) EW at month-end t the names that filed an NT form in month t", "hold h months (overlapping cohorts)",
       "1, 3, 6 months", {"horizon_m": [1, 3, 6]}, "px1_nt"),
    _h("H-EV3M", "High buyback intensity (repurchases/assets in the latest 10-K available at t) predicts positive abnormal returns "
       "(Ikenberry, Lakonishok & Vermaelen 1995) - monthly IEX version of H-EV3", "long EW top quantile of buyback_to_assets at t",
       "rebalance monthly", "1 month, rebalanced", {"quantile": [5, 10]}, "px1_buyback"),
    _h("H-EV4M", "High net share issuance (ln shares ratio, latest 10-K at t) predicts negative returns (Pontiff & Woodgate 2008) - "
       "monthly IEX version of H-EV4", "long bottom-quantile minus top-quantile net issuance at t", "rebalance monthly",
       "1 month, rebalanced", {"quantile": [5, 10]}, "px1_issuance", bench="spread"),
    _h("H-SURM", "Standardized unexpected revenue (seasonal-difference SUR, Jegadeesh & Livnat 2006) from the latest 10-Q/10-K filed in the "
       "last 3 months predicts returns (revenue drift)", "long top-quantile minus bottom-quantile SUR at t", "rebalance monthly",
       "1 month, rebalanced", {"quantile": [5, 10]}, "px1_sur", bench="spread"),
    _h("H-MOMM", "12-1 month price momentum (Jegadeesh & Titman 1993) persists in 2017-2024 US stocks (control; expected weak)",
       "long top-quantile minus bottom-quantile of the t-12..t-1 return", "rebalance monthly", "1 month, rebalanced",
       {"quantile": [5, 10]}, "px1_mom", bench="spread"),
    _h("H-REVM", "1-month short-term reversal (Jegadeesh 1990; Lehmann 1990) persists (control; expected to be eaten by costs)",
       "long bottom-quantile minus top-quantile of the month-t return", "rebalance monthly", "1 month, rebalanced",
       {"quantile": [5, 10]}, "px1_rev", bench="spread"),
]
