"""Event-study engine for the BLOCKED SEC event hypotheses (H-EV1..5), ready for a licensed price source.

Nothing here fetches prices. A caller supplies `returns(security) -> [(YYYY-MM-DD, simple return)]` (daily, total
returns incl. delisting returns) and `bench(security) -> same` (market or size/BM-matched benchmark).
PIT: an event becomes tradable on the first return date STRICTLY AFTER its availability date (filing date + the
filer's acceptance time is not modelled, so same-day trading is never allowed). Returns from day 1..h after entry.
Statistics: CAR (sum of abnormal returns), BHAR (compounded stock - compounded benchmark), cross-sectional t, and
the date-clustered t (events averaged within their entry calendar month first, then t across months), which is the
headline statistic because events cluster in time. Also a calendar-time portfolio series for factor alphas."""
from bisect import bisect_right
from collections import defaultdict
from statistics import fmean


class LookAhead(AssertionError):
    pass


def window(series, avail_date, h):
    """-> (entry_date, [(date, r)] for h days starting at entry). entry = first date > avail_date."""
    ds = [d for d, _ in series]
    i = bisect_right(ds, avail_date)
    w = series[i:i + h]
    if w and w[0][0] <= avail_date:
        raise LookAhead(f"return dated {w[0][0]} not after availability {avail_date}")
    return (w[0][0] if w else None), w


def abnormal(ev, returns, bench, h):
    s, b = returns(ev["security"]), dict(bench(ev["security"]))
    entry, w = window(s, ev["avail_date"], h)
    if len(w) < h:
        return None
    ar = [(d, r - b[d]) for d, r in w if d in b]
    if len(ar) < h:
        return None
    cs, cb = 1.0, 1.0
    for d, r in w:
        cs *= 1 + r; cb *= 1 + b[d]
    return {"id": ev.get("id"), "entry": entry, "car": sum(a for _, a in ar), "bhar": cs - cb, "sign": ev.get("sign", 1)}


def _t(xs):
    n = len(xs)
    if n < 3:
        return None
    m = fmean(xs); sd = (sum((x - m) ** 2 for x in xs) / (n - 1)) ** 0.5
    return m / (sd / n ** 0.5) if sd else None


def summarise(results, stat="car", cost=0.0):
    """cost = round-trip cost as a return (e.g. 0.0050); subtracted per event in the signed direction."""
    rs = [r for r in results if r]
    v = [r["sign"] * r[stat] - cost for r in rs]
    by = defaultdict(list)
    for r, x in zip(rs, v):
        by[r["entry"][:7]].append(x)
    mv = [fmean(x) for _, x in sorted(by.items())]
    return {"n": len(v), "mean": fmean(v) if v else None, "t_cross": _t(v), "months": len(mv), "t_date_clustered": _t(mv)}


def calendar_portfolio(results_with_paths):
    """[(entry, [(date, ar)])] -> {date: mean ar of events held that day} (equal weight)."""
    acc = defaultdict(list)
    for _, path in results_with_paths:
        for d, a in path:
            acc[d].append(a)
    return {d: fmean(v) for d, v in sorted(acc.items())}
