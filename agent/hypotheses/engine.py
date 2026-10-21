"""Monthly backtest engine with an enforced point-in-time view, costs, walk-forward selection with purge/embargo,
and a locked holdout window.

View(i) for deciding month i exposes ONLY: completed returns of months <= i-2, 'sig' level observations of month i-1
(second-to-last observation, published before the execution close), end levels of months <= i-2, and policy rates at
end of month i-1 (assumption-based availability). Any other access raises LookAhead."""
from statistics import fmean, pstdev


class LookAhead(Exception):
    pass


class View:
    def __init__(self, panel: dict, i: int):
        self.p, self.i = panel, i

    def ret(self, series: str, key: str, k: int):
        if k > self.i - 2:
            raise LookAhead(f"return of month {k} not complete before deciding month {self.i}")
        return self.p[series][key][k] if key else self.p[series][k]

    def rets(self, series: str, key: str, n: int):
        return [self.ret(series, key, k) for k in range(self.i - 1 - n, self.i - 1)]

    def sig(self, series: str, key: str):
        return self.p[series][key][self.i - 1]

    def level(self, series: str, key: str, k: int):
        if k > self.i - 2:
            raise LookAhead(f"end level of month {k} not available before deciding month {self.i}")
        return self.p[series][key][k]

    def rate(self, ccy: str):
        return self.p["rate"][ccy][self.i - 1]


def backtest(panel: dict, assets: list, asset_ret, cash_ret, signal, params: dict, start: int, end: int,
             bps_per_turnover: float, cash_weight: bool = True) -> dict:
    """Run months start..end-1. signal(view, params) -> {asset: weight}. asset_ret(asset, i) -> return of month i;
    cash_ret(i). Long-only asset classes put the remainder in cash (cash_weight=True); FX overlays hold base cash."""
    prev = {a: 0.0 for a in assets}
    net, gross, rf, to, wts, months = [], [], [], [], [], []
    for i in range(start, end):
        w = signal(View(panel, i), params) or {}
        w = {a: w.get(a, 0.0) for a in assets}
        rs = {a: asset_ret(a, i) for a in assets}
        if cash_ret(i) is None:
            continue
        w = {a: (w[a] if rs[a] is not None else 0.0) for a in assets}     # no data for an asset -> no position
        c = cash_ret(i)
        g = sum(w[a] * (rs[a] or 0.0) for a in assets)
        g += (1 - sum(w.values())) * c if cash_weight else c
        turnover = sum(abs(w[a] - prev[a]) for a in assets)
        n = g - turnover * bps_per_turnover / 1e4
        net.append(n), gross.append(g), rf.append(c), to.append(turnover), wts.append(w), months.append(panel["months"][i])
        prev = w
    return {"net": net, "gross": gross, "rf": rf, "turnover": to, "weights": wts, "months": months}


def _sr(x):
    s = pstdev(x) if len(x) > 1 else 0
    return fmean(x) / s if s else -1e9


def walk_forward(run, grid: list, start: int, end: int, train_min: int = 120, test_len: int = 36, purge: int = 1,
                 embargo: int = 1, select_on=lambda r: _sr([a - b for a, b in zip(r["net"], r["rf"])])) -> dict:
    """Expanding-window walk-forward: for each test block [t0, t0+test_len), select the grid point with the best
    training score on [start, t0 - purge - embargo), then run it on the test block. Returns the concatenated OOS run
    and the selections. With a single grid point this is just the fixed rule over the same OOS blocks."""
    segs, sel = [], []
    t0 = start + train_min
    while t0 < end:
        t1 = min(end, t0 + test_len)
        tr_end = t0 - purge - embargo
        if len(grid) > 1:
            best = max(grid, key=lambda g: select_on(run(g, start, tr_end)))
        else:
            best = grid[0]
        segs.append(run(best, t0, t1))
        sel.append({"test": [t0, t1], "train": [start, tr_end], "params": best})
        t0 = t1
    out = {k: [x for s in segs for x in s[k]] for k in ("net", "gross", "rf", "turnover", "weights", "months")}
    out["selections"] = sel
    return out
