"""Plan ML4T-2026-11-22 (pre-registered 22-23 Nov 2026, Lisbon, BEFORE any factor return, rank or score was computed
on these data). Owner request t579u: apply the ML4T proposal (docs/proposals/ML4T_FACTOR_SOURCE.md, commit 520ca9f).

Provenance and licences. Factor definitions are re-implemented from the published sources only: Kakushadze (2016),
"101 Formulaic Alphas", Wilmott 84 (alphas #12, #33, #41, #101), the original academic papers cited per factor, and
the descriptions in Jansen, *Machine Learning for Trading* (book text: descriptions only, nothing copied). No code is
copied from stefan-jansen/machine-learning-for-trading (neither `main`, MIT, nor `second-edition`, unlicensed) and no
dataset from that repository is used. Data: IEX HIST month-end bars (D-095) and SEC EDGAR companyfacts with
filing-date point-in-time (approved, `docs/DATA_SOURCES_AND_LICENSES.md`). Nothing else.

Results seen before registration (disclosed): on this same IEX/SEC panel only PX1 (12-1 momentum H-MOMM, 1-month
reversal H-REVM, buyback, issuance, SUR, insider, NT; H-EV3M SUPPORTED-in-dev after amendment A1, the others NOT
SUPPORTED) -- those factors are not re-tested here. On a DIFFERENT dataset (JKP global factor data, batch J1) the published theme portfolios for
low_risk, investment, profitability, accruals and value were summarised; that knowledge is part of the prior and is
the reason the DSR trial count includes every equity-family trial ever recorded (197) plus the 24 trials here.

Common design (frozen):
- Panel: `agent.studies.px_monthly.Panel(first="2016-12", last_month="2024-09")` -- IEX month-end bars, SEC CIK via
  Form 3/4/5 issuerTradingSymbol point in time, close >= $5, >= 20 IEX trades on the formation day, survivorship-free,
  split-adjusted by SEC cover-page shares, price returns (no dividends). Prices after 2024-09 are never loaded
  (asserted). The locked holdout 2024-10..2026-09 is NOT touched by this plan (owner rule).
- Daily-horizon alphas are NOT testable: dense daily IEX bars exist only from 31 Jul 2026 (inside/after the holdout)
  and the HIST index has returned HTTP 403 since ~10 Nov 2026. Kakushadze alphas are therefore evaluated as monthly
  cross-sectional signals computed on the formation month-end DAY bar (and month-end to month-end deltas); this is an
  adaptation of the published daily formulas, pre-declared here, not a test of the original daily alphas.
- Portfolios: each month-end t, rank eligible names by the signal (point in time); long top quantile minus short
  bottom quantile (sign per factor), equal weights, held to t+1. Grid: quantile in {5, 10} -> 2 trials per factor,
  12 factors -> 24 trials (every grid point is a counted trial).
- Costs: 25 bp per unit one-way turnover of each leg (stress 50 bp). Delisting: baseline drop; stress -30 % for
  names that vanish for good.
- Benchmarks: (i) long-short spread vs 0 (primary); (ii) long top quantile, net of its own turnover cost, minus the
  EW eligible universe ("EW"); (iii) SPY buy-and-hold (IEX month-end, price return; reported); (iv) random walk:
  a random sort of the same universe (permutation placebo, 500 draws) and, for scoring, the 0.5 coin / climatology.
- Gate SUPPORTED-in-dev (ALL required), dev window formation 2016-12..2024-08 (holding months <= 2024-09):
  G1 net spread mean > 0, Newey-West t > 2 (lag 1);
  G2 Romano-Wolf (MT v2) adjusted p < 0.05 across the 24 trials;
  G3 deflated Sharpe >= 0.95 with n_trials = 197 prior equity-family trials + 24 = 221;
  G4 same sign of the net spread in both halves (formation <= 2021-03 vs later);
  G5 net spread NW t > 2 under the 50 bp cost stress AND under the -30 % delisting stress;
  G6 long leg net minus EW universe: mean > 0;
  G7 placebo: one-sided permutation p < 0.05 (actual net spread mean vs 500 cross-sectional shuffles, seed fixed);
  G8 walk-forward: quantile chosen each month by the expanding trailing net Sharpe of the two grid points (>= 24
     months of history), the resulting out-of-sample series has NW t > 1.645 (CI90 lower bound > 0);
  G9 scoreable question "does stock i beat the cross-sectional median next month?": walk-forward logistic on the
     cross-sectional rank of the signal (refit monthly on all completed months, >= 24 months), out-of-sample Brier
     skill vs the expanding climatology > 0 with month-block bootstrap one-sided p < 0.05 (D-148/D-151 rule: BSS > 0
     out of sample).
- Batch PBO (CSCV, S=8) reported; > 0.5 flags the batch as overfit-prone.
- Outcome: SUPPORTED-in-dev = eligible to be listed as a SHADOW candidate channel (flagged, never traded, never
  promoted automatically, holdout untouched; owner decision needed). Anything else = NOT SUPPORTED, recorded.
- No re-tuning on these data; a new version needs a new id."""
from .spec import HypothesisSpec as H

PRIOR_EQUITY_TRIALS = 197
N_TRIALS = 24
PLAN = {"plan_id": "ML4T-2026-11-22", "trials": N_TRIALS, "dev_window": ["2016-12", "2024-09"],
        "holdout": ["2024-10", "2026-09"], "holdout_rule": "not touched by this plan (owner rule); survivors only reported",
        "dsr_n_trials": PRIOR_EQUITY_TRIALS + N_TRIALS,
        "gate": "G1 net spread NW t>2; G2 RW p<0.05 (24); G3 DSR>=0.95 (n=221); G4 both halves >0; G5 50bp and -30% delist "
                "stresses NW t>2; G6 long-EW>0; G7 permutation placebo p<0.05; G8 walk-forward q-selection NW t>1.645; "
                "G9 OOS BSS>0 with bootstrap p<0.05",
        "data": ["IEX HIST month-end bars (D-095)", "SEC insider data sets (symbol->CIK)", "SEC companyfacts annual 10-K facts "
                 "(annual_v1 + annual_gp_v1, filing-date PIT)"],
        "provenance": "formulas from Kakushadze (2016) and the cited papers; no ML4T code or data copied",
        "results_before_registration": "none for these 12 factors on this panel; PX1 results (other factors) and JKP theme "
                                       "results (other dataset) were known and are disclosed"}
COST = {"bps_per_unit_turnover": 25, "stress_bps": 50, "basis": "both legs, one-way turnover; as PX1"}
UNI = ("US stocks traded on IEX at t, mapped to an SEC CIK at t, close >= $5, >= 20 IEX trades on the formation day",)
RISKS = ("IEX last trade != official close (validated ~0.08% median)", "IEX volume is ~2-3% of US volume (liquidity "
         "proxies are IEX-only)", "no dividends", "unknown delisting returns", "2017-2024 single regime-heavy sample",
         "small/illiquid names", "factor decay after publication")
INV = ("net spread mean <= 0 or NW t <= 2", "Romano-Wolf p >= 0.05", "DSR < 0.95", "sign flips between halves",
       "fails 50bp or -30% delisting stress", "long leg does not beat EW", "placebo p >= 0.05",
       "walk-forward NW t <= 1.645", "OOS BSS <= 0 or bootstrap p >= 0.05")
DATA_PX = ("iex_hist month-end bars 2016-12..2024-09", "sec insider data sets (issuerTradingSymbol)", "sec companyfacts dei shares")
DATA_FU = DATA_PX + ("sec companyfacts 10-K facts (annual_v1: NetIncomeLoss, NetCashProvidedByUsedInOperatingActivities, Assets; "
                     "annual_gp_v1: GrossProfit, CostOfRevenue, CostOfGoodsAndServicesSold, CostOfGoodsSold), as known at filing + 1 day",)
GRID = {"quantile": [5, 10]}


def _h(i, thesis, entry, signal, data=DATA_PX, notes=""):
    return H(i, 1, "equity", thesis, "1 month, rebalanced monthly", UNI, entry, "rebalance at the next month-end", RISKS,
             COST, INV, data, "spread; also EW universe, SPY buy-and-hold, random sort", GRID, signal, "strict", "active", (),
             notes)


SPECS = [
    _h("H-ML4T-VOL", "Low-volatility anomaly (Ang, Hodrick, Xing & Zhang 2006; Blitz & van Vliet 2007): stocks with low "
       "trailing total volatility earn higher risk-adjusted returns than high-volatility stocks (leverage constraints, "
       "lottery demand)", "long bottom-quantile minus top-quantile of sd of the last 12 monthly returns (>= 10 present)",
       "ml4t_vol12", notes="sign -1"),
    _h("H-ML4T-AMIHUD", "Illiquidity premium (Amihud 2002): less liquid stocks earn a premium; proxy = mean over the last 3 "
       "month-ends of |monthly return| / IEX dollar volume on the month-end day", "long top-quantile minus bottom-quantile "
       "illiquidity", "ml4t_amihud3", notes="sign +1; IEX-only volume, one day per month (proxy)"),
    _h("H-ML4T-VSHOCK", "High-volume return premium (Gervais, Kaniel & Mingelgrin 2001): an unusual rise in trading activity "
       "raises visibility and predicts higher returns; shock = ln(IEX dollar volume at t / mean of the previous 6 month-end "
       "dollar volumes, >= 4 present)", "long top-quantile minus bottom-quantile volume shock", "ml4t_vshock6",
       notes="sign +1; dollar volume is split-invariant"),
    _h("H-ML4T-52WH", "52-week-high anchoring (George & Hwang 2004): stocks near their 12-month high keep outperforming; "
       "proximity = split-adjusted price index at t / max of the index over the last 12 month-ends (>= 10 returns)",
       "long top-quantile minus bottom-quantile proximity", "ml4t_52wh", notes="sign +1; month-end closes, not intramonth highs"),
    _h("H-ML4T-ACCR", "Accrual anomaly (Sloan 1996): high accruals (earnings not backed by cash) predict lower returns; "
       "accruals = (NetIncomeLoss - NetCashProvidedByUsedInOperatingActivities) / average Assets, as known at the 10-K "
       "filing date", "long bottom-quantile minus top-quantile accruals of the latest 10-K available (age <= 460 days)",
       "ml4t_accruals", data=DATA_FU, notes="sign -1"),
    _h("H-ML4T-EY", "Earnings yield / value (Basu 1977; Fama & French 1992): high E/P stocks earn higher returns; E/P = "
       "NetIncomeLoss of the latest 10-K / (cover-page shares known at t x IEX close at t)", "long top-quantile minus "
       "bottom-quantile E/P", "ml4t_ey", data=DATA_FU, notes="sign +1; negative earnings kept (rank low)"),
    _h("H-ML4T-AG", "Asset growth (Cooper, Gulen & Schill 2008): firms that grow total assets fast earn lower returns; "
       "growth = Assets_t / Assets_t-1 - 1, both as known at the 10-K filing date", "long bottom-quantile minus "
       "top-quantile asset growth", "ml4t_asset_growth", data=DATA_FU, notes="sign -1"),
    _h("H-ML4T-GP", "Gross profitability (Novy-Marx 2013): gross profit / assets predicts higher returns; gross profit = "
       "GrossProfit, else revenue - CostOfRevenue / CostOfGoodsAndServicesSold / CostOfGoodsSold, as known at the 10-K "
       "filing date", "long top-quantile minus bottom-quantile GP/A", "ml4t_gross_prof", data=DATA_FU, notes="sign +1"),
    _h("H-ML4T-A101", "Kakushadze (2016) alpha #101 = (close - open) / ((high - low) + 0.001): intraday momentum (the close "
       "location within the day's range) persists; adapted to the formation month-end day bar, monthly holding",
       "long top-quantile minus bottom-quantile alpha#101", "ml4t_alpha101", notes="sign +1 as published"),
    _h("H-ML4T-A33", "Kakushadze (2016) alpha #33 = rank(-1 x (1 - open / close)): intraday reversal; adapted to the "
       "formation month-end day bar, monthly holding", "long top-quantile minus bottom-quantile alpha#33",
       "ml4t_alpha33", notes="sign +1 as published"),
    _h("H-ML4T-A12", "Kakushadze (2016) alpha #12 = sign(delta(volume, 1)) x (-1 x delta(close, 1)): volume-confirmed "
       "reversal; adapted with month-end to month-end deltas, dollar volume (split-invariant) and the split-adjusted "
       "return in place of delta(close) (cross-sectional comparability)", "long top-quantile minus bottom-quantile alpha#12",
       "ml4t_alpha12", notes="sign +1 as published"),
    _h("H-ML4T-A41", "Kakushadze (2016) alpha #41 = (high x low)^0.5 - vwap: buying pressure relative to the range "
       "midpoint; adapted to the formation month-end day bar and divided by close (scale-free cross-section)",
       "long top-quantile minus bottom-quantile alpha#41", "ml4t_alpha41", notes="sign +1 as published"),
]
SIGN = {"H-ML4T-VOL": -1, "H-ML4T-AMIHUD": 1, "H-ML4T-VSHOCK": 1, "H-ML4T-52WH": 1, "H-ML4T-ACCR": -1, "H-ML4T-EY": 1,
        "H-ML4T-AG": -1, "H-ML4T-GP": 1, "H-ML4T-A101": 1, "H-ML4T-A33": 1, "H-ML4T-A12": 1, "H-ML4T-A41": 1}
assert len(SPECS) * 2 == N_TRIALS and set(SIGN) == {s.hypothesis_id for s in SPECS}
