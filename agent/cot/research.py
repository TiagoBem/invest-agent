"""Weekly COT research engine (batch COT1, 21 Oct 2026).

Timing per market: report k is AVAILABLE at calendar.available_utc (release 15:30 ET). Decision/execution date E = first
price date strictly after the release date (ET); decision time = E 12:00 UTC (before the ECB 14:15 CET fix; Treasury/EIA
prices are end-of-day of E). At each distinct E the latest available report is used (shutdown catch-ups collapse).
Signals may only use COT rows with available_utc < decision time and prices dated < E; both are ASSERTED (LookAhead).
Position decided at E_j earns I(E_{j+1}) / I(E_j) - 1. Dev sample: E_{j+1} < 2024-10-01; holdout 2024-10..2026-09 and
anything later is never built into a panel."""
import math
from bisect import bisect_right
from datetime import date, datetime, timedelta
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo

from . import indicators as IND
from .calendar import release_date
from ..hypotheses import data as D1

HOLDOUT_FROM = "2024-10-01"
STATS = {"checks": 0, "violations": 0}
SPEC, HEDGE = "noncomm", "comm"


class LookAhead(Exception):
    pass


def _avail(r):
    if r.get("available_utc"):
        return r["available_utc"]
    return (date.fromisoformat(r["as_of"]) + timedelta(14)).isoformat() + "T00:00:00Z"   # pre-2000-10 rows: history only


class Panel:
    def __init__(self, code, cls, legacy, extra, index, policy=None, end=HOLDOUT_FROM, extra_report=None):
        self.code, self.cls = code, cls
        rows = sorted(legacy, key=lambda r: r["as_of"])
        self.rows = rows
        self.ind = IND.all_indicators(rows, (SPEC, HEDGE))
        ex = {r["as_of"]: r for r in extra}
        xrows = [ex.get(r["as_of"]) for r in rows]
        self.xind = {}
        # v2 (21 Oct, after the COT1 run; see reports/cot_redteam_2026-10-21.md): extra-report rows carry their own
        # availability incl. the first-publication rule; v1 behaviour (extra_report=None) is kept for reproducibility.
        from .calendar import available_utc_report
        from .calendar import FIRST_PUBLICATION
        fam = (extra_report or "").split("_")[0]
        self.xhist = (FIRST_PUBLICATION[fam][1].isoformat() + "T20:30:00Z") if extra_report and fam in FIRST_PUBLICATION else None
        self.xavail = [None if x is None else (available_utc_report(extra_report, x["as_of"]) if extra_report else _avail(x)) for x in xrows]
        if any(xrows):
            fill = [x or {"cat": {}, "oi": None, "as_of": r["as_of"]} for x, r in zip(xrows, rows)]
            cats = sorted({c for x in extra for c in x["cat"]})
            self.xind = IND.all_indicators(fill, cats)
        self.avail = [_avail(r) for r in rows]
        pd = sorted(index)
        self.pd, self.px = pd, [index[d] for d in pd]
        E, K = [], []
        for k, r in enumerate(rows):
            if r["as_of"] < "2000-10-01":
                continue
            rel = release_date(date.fromisoformat(r["as_of"])).isoformat()
            i = bisect_right(pd, rel)
            if i >= len(pd):
                break
            e = pd[i]
            if E and e <= E[-1]:
                K[-1] = k                   # catch-up: latest report available by that execution date
                continue
            E.append(e); K.append(k)
        keep = [j for j in range(len(E) - 1) if E[j + 1] < end]
        n = (keep[-1] + 2) if keep else 0
        self.E, self.K = E[:n], K[:n]
        self.pi = [bisect_right(pd, e) - 1 for e in self.E]              # index of E in price dates
        self.ret = [self.px[self.pi[j + 1]] / self.px[self.pi[j]] - 1 for j in range(len(self.E) - 1)]
        self.policy = policy

    def decision_utc(self, j):
        return self.E[j] + "T12:00:00Z"

    def k(self, j):
        """COT row index usable at decision j (asserted)."""
        k = self.K[j]
        STATS["checks"] += 1
        if not self.avail[k] < self.decision_utc(j):
            STATS["violations"] += 1
            raise LookAhead(f"{self.code} report {self.rows[k]['as_of']} available {self.avail[k]} >= decision {self.decision_utc(j)}")
        return k

    def x(self, cat, name, j, extra=False):
        src = self.xind if extra else self.ind
        if cat not in src:
            return None
        k = self.k(j)
        if extra and self.xavail[k] is not None:
            STATS["checks"] += 1
            if not self.xavail[k] < self.decision_utc(j):
                return None                       # not yet published at decision time -> signal unavailable
            if self.xhist and self.decision_utc(j) < self.xhist:
                return None                       # trailing windows would use backcast history not yet released
        return src[cat][name][k]

    def price_before(self, j, lag_weeks=0):
        """Index level at the last price date strictly before E_{j-lag} (asserted < E_j)."""
        jj = j - lag_weeks
        if jj < 0:
            return None
        i = self.pi[jj] - 1
        STATS["checks"] += 1
        if self.pd[i] >= self.E[j]:
            STATS["violations"] += 1
            raise LookAhead("price")
        return self.px[i]

    def mom(self, j, n=12):
        a, b = self.price_before(j), self.price_before(j, n)
        return None if a is None or b is None else a / b - 1

    def vol(self, j, n=26):
        r = self.ret[max(0, j - n - 1):max(0, j - 1)]         # returns ending at or before E_{j-1}
        return pstdev(r) if len(r) >= n // 2 else None


# ------------------------------------------------------------------ raw signals s in [-1, 1] per market & decision
def _sgn(v):
    return None if v is None else (v > 0) - (v < 0)


def s_contra(P, j, g):
    p = P.x(SPEC, "pct3y" if g["W"] == 156 else "pct5y", j)
    return None if p is None else (-1 if p >= 0.9 else 1 if p <= 0.1 else 0)


def s_spec_trend(P, j, g):
    return _sgn(P.x(SPEC, "d1" if g["n"] == 1 else "d4", j))


def s_hedger(P, j, g):
    z = P.x(HEDGE, "z3y" if g["W"] == 156 else "z5y", j)
    return None if z is None else max(-1.0, min(1.0, z / 2))


def s_divergence(P, j, g):
    m, d = _sgn(P.mom(j)), _sgn(P.x(SPEC, "d4", j))
    if m is None or d is None:
        return None
    return d if (m and d and m != d) else 0


def s_mom_filter(P, j, g):
    m, p = _sgn(P.mom(j)), P.x(SPEC, "pct3y", j)
    if m is None or p is None:
        return None
    return m if 0.1 < p < 0.9 else 0


def s_am_lev(P, j, g):
    a, b = P.x("asset_mgr", "z3y", j, True), P.x("lev_money", "z3y", j, True)
    return None if a is None or b is None else max(-1.0, min(1.0, (a - b) / 2))


def s_pmom(P, j, g):
    return _sgn(P.mom(j))


def s_long(P, j, g):
    return 1


def s_zero(P, j, g):
    return 0


SIGNALS = {f.__name__: f for f in (s_contra, s_spec_trend, s_hedger, s_divergence, s_mom_filter, s_am_lev, s_pmom, s_long, s_zero)}


# ------------------------------------------------------------------ cross-sectional carry (FX) and its COT filter
def _rate(P, j, cc):
    d = P.E[j]
    y, m = int(d[:4]), int(d[5:7]) - 1
    pm = f"{y - (m == 0)}-{(m - 1) % 12 + 1:02d}"
    pol = P.policy
    for back in range(0, 72):          # forward-fill (BIS gaps), previous month only (lag 1)
        yy, mm = int(pm[:4]), int(pm[5:7]) - back
        while mm <= 0:
            yy, mm = yy - 1, mm + 12
        v = pol.get(cc, {}).get(f"{yy}-{mm:02d}")
        if v is not None:
            return v
    return None


def carry_weights(panels, j_of, filt=False):
    """panels: {code: Panel}; j_of: {code: j}. Long top-3 / short bottom-3 by (i_f - i_US); filter drops crowded legs."""
    from .prices import FX
    xs = []
    for c, P in panels.items():
        j = j_of.get(c)
        if j is None:
            continue
        i_f, i_u = _rate(P, j, FX[c][1]), _rate(P, j, "US")
        if i_f is None or i_u is None:
            continue
        xs.append((i_f - i_u, c))
    if len(xs) < 6:
        return {}
    xs.sort()
    w = {c: -1 / 3 for _, c in xs[:3]}
    w.update({c: 1 / 3 for _, c in xs[-3:]})
    if filt:
        for c in list(w):
            p = panels[c].x(SPEC, "pct3y", j_of[c])
            if p is not None and ((w[c] > 0 and p >= 0.9) or (w[c] < 0 and p <= 0.1)):
                w[c] = 0.0
    return w


# ------------------------------------------------------------------ portfolio backtest on a common weekly calendar
def common_calendar(panels):
    """Use the first panel's execution dates as the family calendar; each market maps to its own nearest j <= date."""
    ref = max(panels.values(), key=lambda P: len(P.E))
    return ref.E[:-1]


def run(panels, sig, g, h, cost_bp, hold_bp, vol_target=0.10, cap=3.0, carry=None):
    cal = common_calendar(panels)
    maps = {c: {e: j for j, e in enumerate(P.E[:-1])} for c, P in panels.items()}
    hist = {c: [] for c in panels}
    prev_w = {c: 0.0 for c in panels}
    out_r, out_d, out_to = [], [], []
    for e in cal:
        j_of = {c: maps[c].get(e) for c in panels}
        if carry is not None:
            cw = carry_weights(panels, j_of, filt=carry)
        w = {}
        for c, P in panels.items():
            j = j_of[c]
            if j is None:
                continue
            if carry is not None:
                s = cw.get(c, 0.0) if cw else None
            else:
                s = SIGNALS[sig](P, j, g)
            hist[c].append(0.0 if s is None else s)
            pos = fmean(hist[c][-h:])
            v = P.vol(j)
            if not v:
                continue
            w[c] = pos * min(cap, (vol_target / math.sqrt(52)) / v) / len(panels)
        gross = sum(w.get(c, 0.0) * panels[c].ret[j_of[c]] for c in panels if j_of[c] is not None and c in w)
        to = sum(abs(w.get(c, 0.0) - prev_w[c]) for c in panels)
        cost = to * cost_bp / 1e4 + sum(abs(x) for x in w.values()) * hold_bp / 1e4
        prev_w = {c: w.get(c, 0.0) for c in panels}
        out_r.append(gross - cost); out_d.append(e); out_to.append(to)
    return {"dates": out_d, "net": out_r, "turnover": out_to}


# ------------------------------------------------------------------ statistics helpers
def nw_t(u, lag=12):
    """Newey-West t of the mean of u."""
    n, mu = len(u), fmean(u)
    e = [a - mu for a in u]
    v = sum(a * a for a in e) / n + 2 * sum((1 - L / (lag + 1)) * sum(e[t] * e[t - L] for t in range(L, n)) / n for L in range(1, lag + 1))
    return mu / math.sqrt(v / n) if v > 0 else 0.0


def alpha_t(y, x, lag=12):
    """Alpha of y over baseline x: OLS beta, then Newey-West t of mean(y - beta x) (beta estimation error ignored)."""
    mx, my = fmean(x), fmean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx if sxx else 0.0
    return nw_t([c - b * a for a, c in zip(x, y)], lag), my - b * mx, b


def _rank(x):
    """Average ranks for ties (a v1 bug ranked ties by input order; fixed 21 Oct 2026, see reports/cot_batch_2026-10-21.md)."""
    o = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and x[o[j + 1]] == x[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2
        i = j + 1
    return r


def spearman(a, b):
    if len(a) < 5:
        return None
    ra, rb = _rank(a), _rank(b)
    ma, mb = fmean(ra), fmean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return num / den if den else None
