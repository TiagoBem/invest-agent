"""Positioning indicators from parsed COT rows. All functions take a list of weekly rows for ONE market sorted by
as_of and return per-row values computed only from rows at or before that row (trailing windows) -> no look-ahead
inside a market's own history. Availability against decision time is enforced separately (research.Panel)."""
from statistics import fmean, pstdev


def net(r, cat):
    v = r["cat"].get(cat)
    return None if v is None or v[0] is None or v[1] is None else v[0] - v[1]


def gross(r, cat):
    v = r["cat"].get(cat)
    return None if v is None or v[0] is None or v[1] is None else v[0] + v[1] + 2 * (v[2] or 0)


def net_oi(r, cat):
    n = net(r, cat)
    return None if n is None or not r["oi"] else n / r["oi"]


def series(rows, cat, f=net_oi):
    return [f(r, cat) for r in rows]


def change(x, n):
    return [None if i < n or x[i] is None or x[i - n] is None else x[i] - x[i - n] for i in range(len(x))]


def _win(x, i, w):
    v = [a for a in x[max(0, i - w + 1):i + 1] if a is not None]
    return v if len(v) >= int(0.8 * w) and x[i] is not None else None


def percentile(x, w):
    out = []
    for i in range(len(x)):
        v = _win(x, i, w)
        out.append(None if v is None else sum(1 for a in v if a <= x[i]) / len(v))
    return out


def zscore(x, w):
    out = []
    for i in range(len(x)):
        v = _win(x, i, w)
        s = pstdev(v) if v else 0
        out.append(None if v is None or not s else (x[i] - fmean(v)) / s)
    return out


def cot_index(x, w):
    """Williams COT index: 100 * (x - min_w) / (max_w - min_w)."""
    out = []
    for i in range(len(x)):
        v = _win(x, i, w)
        out.append(None if v is None or max(v) == min(v) else 100 * (x[i] - min(v)) / (max(v) - min(v)))
    return out


def trend(x, n):
    """Positioning trend: sign of the n-week change."""
    return [None if c is None else (c > 0) - (c < 0) for c in change(x, n)]


def extremes(p, lo=0.1, hi=0.9):
    return [None if a is None else (1 if a >= hi else -1 if a <= lo else 0) for a in p]


def spread(za, zb):
    return [None if a is None or b is None else a - b for a, b in zip(za, zb)]


def all_indicators(rows, cats, w3=156, w5=260):
    out = {}
    for c in cats:
        x = series(rows, c)
        out[c] = {"net": series(rows, c, net), "gross": series(rows, c, gross), "net_oi": x, "d1": change(x, 1), "d4": change(x, 4),
                  "pct3y": percentile(x, w3), "pct5y": percentile(x, w5), "z3y": zscore(x, w3), "z5y": zscore(x, w5),
                  "cot_index3y": cot_index(x, w3), "trend4": trend(x, 4), "extreme3y": extremes(percentile(x, w3))}
    return out
