"""Daily total returns from RAW closes + splits + cash dividends (provider-neutral, PIT-stable).
r_t = (C_t * s_t + D_t) / C_{t-1} - 1, where s_t = split ratio with ex-date t (1 otherwise) and D_t = cash dividend
with ex-date t on the post-split share basis (EODHD convention; other providers must convert to it).
Sanity guards: a raw close jump consistent with an UNRECORDED split (|ln(C_t/C_{t-1})| > ln(1.8) on a day with no
split/dividend) is flagged, not silently returned. Delisting: if the last bar is before the series end the caller
must supply the delisting return (CRSP-style); missing ones are reported, and `delist_fill` lets studies apply a
conservative assumption (e.g. -30% for performance-related delistings, Shumway 1997)."""
import math


def total_returns(bars, splits=(), dividends=(), jump_ln=math.log(1.8)):
    sp = {s.date: s.ratio for s in splits}
    dv = {}
    for d in dividends:
        dv[d.ex_date] = dv.get(d.ex_date, 0.0) + d.amount
    out, flags = [], []
    for a, b in zip(bars, bars[1:]):
        if a.close <= 0 or b.close <= 0:
            flags.append({"date": b.date, "issue": "non-positive close"})
            continue
        s = sp.get(b.date, 1.0)
        r = (b.close * s + dv.get(b.date, 0.0)) / a.close - 1
        if b.date not in sp and b.date not in dv and abs(math.log(b.close / a.close)) > jump_ln:
            flags.append({"date": b.date, "issue": "jump without corporate action", "ln": math.log(b.close / a.close)})
        out.append((b.date, r))
    for d in sp:
        if bars and not (bars[0].date < d <= bars[-1].date) and bars[0].date <= d:
            flags.append({"date": d, "issue": "split outside bar range"})
    return out, flags


def apply_delisting(returns, last_bar_date, series_end, delist_return=None, delist_fill=None):
    """Append the delisting return the day after the last bar when the security stops trading before series_end."""
    if last_bar_date >= series_end:
        return returns, None
    r = delist_return if delist_return is not None else delist_fill
    if r is None:
        return returns, {"issue": "delisted without delisting return", "last_bar": last_bar_date}
    return returns + [(last_bar_date + "+1", r)], {"issue": "delisting return applied", "value": r, "assumed": delist_return is None}
