"""Plan PX2-2026-10-21 (pre-registered 21 Oct 2026 ~17:30 Lisbon, before any timing-rule return was computed on these data).

Trend timing on newly licence-cleared free prices (D-095):
- crypto: Binance Vision daily closes (CC BY-NC-SA 4.0; research/backtests only), BTCUSDT and ETHUSDT;
- ETFs: IEX HIST month-end last-trade closes for SPY, QQQ, IWM, EFA, VGK, EEM, TLT, IEF, GLD, USO (price returns, no dividends).
Rule: hold the asset when its close is above its N-period simple moving average at the decision close, else cash (0 %
return; conservative: no T-bill interest). Decision at close t, position applies from close t to close t+1 (no look-ahead).
Active return = timed return - buy-and-hold return (so the test is: does timing ADD to simply holding?).
Costs: crypto 10 bps per switch, ETFs 5 bps per switch (stress x2).
Dev window: crypto 2017-08-17..2024-09-30 (daily, evaluated as monthly sums), ETFs 2017-01..2024-09 (monthly, pooled
equal-weight across the 10 ETFs). Locked holdout 2024-10..2026-09 sealed.
Gate SUPPORTED-in-dev: mean active > 0 with NW t > 2 (lag 3), Romano-Wolf p < 0.05 across the 9 PX2 trials, same sign in
both halves (split 2021-03), survives the 2x cost stress. Secondary (reported, not gating): max drawdown and Sharpe of
the timed vs buy-and-hold series (trend rules are often sold on drawdown reduction, not on extra return)."""
from .spec import HypothesisSpec as H

PLAN = {"plan_id": "PX2-2026-10-21", "trials": 9, "dev_window": ["2017-01", "2024-09"], "holdout": ["2024-10", "2026-09"],
        "gate": "active (timed - B&H) mean>0, NW t>2, Romano-Wolf p<0.05 (9 trials), same sign both halves, 2x cost stress",
        "results_before_registration": "none on the dev window (report-v3 views computed on current data only)"}
RISKS = ("one boom-bust regime per asset", "cash earns 0 in the test", "crypto: single venue (Binance USDT)", "ETFs: IEX last trade, no dividends")
INV = ("active mean <= 0 or NW t <= 2", "Romano-Wolf p >= 0.05", "sign flips between halves", "fails 2x cost stress")


def _h(i, fam, thesis, universe, grid, signal, data, costs):
    return H(i, 1, fam, thesis, "daily (crypto) / monthly (ETFs)", universe, "hold when close > SMA(N) at the decision close",
             "cash when close <= SMA(N)", RISKS, costs, INV, data, "buy_and_hold", grid, signal, "strict", "active", (), "")


SPECS = [
    _h("H-CRY-TREND-BTC", "macro_regime", "Bitcoin trends persist: holding BTC only above its N-day moving average beats buy-and-hold after costs",
       ("BTCUSDT (Binance Vision)",), {"sma_days": [50, 100, 200]}, "px2_crypto_trend", ("binance vision BTCUSDT 1d",), {"bps_per_switch": 10, "stress_bps": 20}),
    _h("H-CRY-TREND-ETH", "macro_regime", "Ether trends persist: holding ETH only above its N-day moving average beats buy-and-hold after costs",
       ("ETHUSDT (Binance Vision)",), {"sma_days": [50, 100, 200]}, "px2_crypto_trend", ("binance vision ETHUSDT 1d",), {"bps_per_switch": 10, "stress_bps": 20}),
    _h("H-ETF-TREND", "macro_regime", "Faber (2007) timing: holding each ETF only above its N-month moving average beats buy-and-hold (pooled over 10 ETFs)",
       ("SPY", "QQQ", "IWM", "EFA", "VGK", "EEM", "TLT", "IEF", "GLD", "USO"), {"sma_months": [6, 10, 12]}, "px2_etf_trend",
       ("iex_hist month-end closes",), {"bps_per_switch": 5, "stress_bps": 10}),
]
