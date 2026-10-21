"""AuditedView (batch 1-R): every read is checked against the panel's availability timestamps; a value published
after the decision time raises LookAhead. Counts checks so reports can state how many assertions passed."""
from .engine import LookAhead, View

STATS = {"checks": 0, "violations": 0}


class AuditedView(View):
    def _chk(self, kind, k):
        STATS["checks"] += 1
        if k < 0:
            raise IndexError(f"{kind}: index {k} before the panel start (negative indices would wrap around)")
        a, dt = self.p["avail"][kind][k], self.p["decision_time"][self.i - 1]
        if a is None or a > dt:
            STATS["violations"] += 1
            raise LookAhead(f"{kind}[{self.p['months'][k]}] available {a} > decision {dt} for {self.p['months'][self.i]}")

    def ret(self, series, key, k):
        self._chk("ret", k)
        return super().ret(series, key, k)

    def sig(self, series, key):
        self._chk("sig", self.i - 1)
        return super().sig(series, key)

    def level(self, series, key, k):
        self._chk("level", k)
        return super().level(series, key, k)

    def rate(self, ccy):
        k = self.i - 1 - self.p.get("rate_lag", 0)
        self._chk("rate", k)
        return self.p["rate"][ccy][k]


def macro(self, name, k):
    """Macro value of reference month k (e.g. BLS CPI) — availability per panel['avail_macro'][name][k]."""
    STATS["checks"] += 1
    a, dt = self.p["avail_macro"][name][k], self.p["decision_time"][self.i - 1]
    if a is None or a > dt:
        STATS["violations"] += 1
        raise LookAhead(f"macro {name}[{self.p['months'][k]}] available {a} > decision {dt}")
    return self.p["macro"][name][k]


AuditedView.macro = macro


def backtest(panel, assets, asset_ret, cash_ret, signal, params, start, end, bps_per_turnover, cash_weight=True,
             hold_bps_month=0.0, view=AuditedView):
    """As engine.backtest, with an audited view and an optional holding/roll cost per month on gross exposure
    (FX forwards are rolled monthly: the spread is paid on the whole position, not only on weight changes)."""
    prev = {a: 0.0 for a in assets}
    out = {k: [] for k in ("net", "gross", "rf", "turnover", "weights", "months", "gross_exposure")}
    for i in range(start, end):
        w = signal(view(panel, i), params) or {}
        w = {a: w.get(a, 0.0) for a in assets}
        rs = {a: asset_ret(a, i) for a in assets}
        c = cash_ret(i)
        if c is None:
            continue
        w = {a: (w[a] if rs[a] is not None else 0.0) for a in assets}
        g = sum(w[a] * (rs[a] or 0.0) for a in assets)
        g += (1 - sum(w.values())) * c if cash_weight else c
        to = sum(abs(w[a] - prev[a]) for a in assets)
        ge = sum(abs(x) for x in w.values())
        n = g - to * bps_per_turnover / 1e4 - ge * hold_bps_month / 1e4
        for k, v in (("net", n), ("gross", g), ("rf", c), ("turnover", to), ("weights", w),
                     ("months", panel["months"][i]), ("gross_exposure", ge)):
            out[k].append(v)
        prev = w
    return out
