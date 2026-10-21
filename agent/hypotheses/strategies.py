"""Signal implementations for pre-registered hypotheses. Each takes (View, params) -> weights; only View accessors
may be used (look-ahead raises)."""
from statistics import median


def _cum(rs):
    g = 1.0
    for r in rs:
        if r is None:
            return None
        g *= 1 + r
    return g - 1


# ------------------------------------------------------------------ rates / duration (USD Treasuries)
def bh_10y(v, p):
    return {"10Yr": 1.0}


def cash_only(v, p):
    return {}


def tsmom_10y(v, p):
    """Long 10Y if its trailing L-month return in excess of cash (months i-1-L .. i-2) is positive, else cash."""
    L = p["lookback"]
    b, c = _cum(v.rets("ret", "10Yr", L)), _cum(v.rets("cash", None, L))
    return {"10Yr": 1.0} if b is not None and c is not None and b > c else {}


def yield_trend_10y(v, p):
    """Long 10Y if the 10Y yield (sig obs of month i-1) is below its mean over the previous W month-ends."""
    W = p["window"]
    lv = [v.level("y_end", "10Yr", k) for k in range(v.i - 1 - W, v.i - 1)]
    y = v.sig("y_sig", "10Yr")
    return {"10Yr": 1.0} if None not in lv and y is not None and y < sum(lv) / W else {}


def slope_carry_10y(v, p):
    """Long 10Y when the 10Y-3M slope (sig obs) exceeds a threshold, else cash."""
    y10, y3 = v.sig("y_sig", "10Yr"), v.sig("y_sig", "3Mo")
    return {"10Yr": 1.0} if y10 is not None and y3 is not None and y10 - y3 > p["threshold"] else {}


def yield_reversion_10y(v, p):
    """Long 10Y after a large rise in yields: 10Y yield change over the last 12 months (sig vs month-end 12m ago)
    above `jump` (decimal), else hold the benchmark weight `base`."""
    y, y0 = v.sig("y_sig", "10Yr"), v.level("y_end", "10Yr", v.i - 13)
    if y is None or y0 is None:
        return {}
    return {"10Yr": 1.0} if y - y0 > p["jump"] else ({"10Yr": p["base"]} if p["base"] else {})


def easing_regime_10y(v, p):
    """Macro regime filter: long 10Y only when the 3M bill yield fell over the last K months (easing proxy)."""
    y, y0 = v.sig("y_sig", "3Mo"), v.level("y_end", "3Mo", v.i - 1 - p["k"])
    return {"10Yr": 1.0} if y is not None and y0 is not None and y < y0 else {}


def curve_rotation(v, p):
    """Duration rotation: hold 10Y when the 2s10s slope is above its trailing W-month median, else 2Y."""
    a, b = v.sig("y_sig", "10Yr"), v.sig("y_sig", "2Yr")
    if a is None or b is None:
        return {}
    s = a - b
    hist = [v.level("y_end", "10Yr", k) - v.level("y_end", "2Yr", k) for k in range(v.i - 1 - p["window"], v.i - 1)]
    return {"10Yr": 1.0} if s > median(hist) else {"2Yr": 1.0}


# ------------------------------------------------------------------ FX (EUR base; excess returns vs EUR deposit)
CCY = ("USD", "JPY", "GBP", "CHF", "SEK", "NOK", "AUD", "CAD", "NZD")


def _avail(v, n):
    out = []
    for c in CCY:
        rs = v.rets("rx", c, n)
        if None not in rs:
            out.append((c, _cum(rs)))
    return out


def fx_tsmom(v, p):
    xs = _avail(v, p["lookback"])
    if not xs:
        return {}
    w = 1.0 / len(xs)
    return {c: (w if r > 0 else -w) for c, r in xs}


def fx_carry(v, p):
    """Long the N highest-policy-rate currencies, short the N lowest (EUR included as a zero-excess leg)."""
    ie = v.rate("EUR")
    xs = [(c, v.rate(c) - ie) for c in CCY if v.rate(c) is not None and ie is not None] + ([("EUR", 0.0)] if ie is not None else [])
    if len(xs) < 2 * p["n"]:
        return {}
    xs.sort(key=lambda t: t[1])
    w = 0.5 / p["n"]
    out = {c: -w for c, _ in xs[:p["n"]]}
    out.update({c: w for c, _ in xs[-p["n"]:]})
    out.pop("EUR", None)
    return out


def fx_reversal(v, p):
    """Cross-sectional reversal: long the N worst performers over the last L months, short the N best."""
    xs = sorted(_avail(v, p["lookback"]), key=lambda t: t[1])
    n = p["n"]
    if len(xs) < 2 * n:
        return {}
    w = 0.5 / n
    return {**{c: w for c, _ in xs[:n]}, **{c: -w for c, _ in xs[-n:]}}


def fx_xs_momentum(v, p):
    """Cross-sectional momentum: long the N best over L months, short the N worst."""
    r = fx_reversal(v, p)
    return {c: -w for c, w in r.items()}


def fx_basket_long(v, p):
    xs = _avail(v, 1)
    return {c: 1.0 / len(xs) for c, _ in xs} if xs else {}


def eq_xs_momentum(v, p):
    """EQUITY (blocked on validated prices; fixture-tested only): long the N best total-return names over months
    i-1-L .. i-2 (12-1 style skip), equal weight."""
    xs = []
    for t in v.p["tickers"]:
        rs = v.rets("ret", t, p["lookback"])
        if None not in rs:
            xs.append((t, _cum(rs)))
    xs.sort(key=lambda t: -t[1])
    top = xs[:p["n"]]
    return {t: 1.0 / len(top) for t, _ in top} if top else {}


def fx_none(v, p):
    return {}


SIGNALS = {f.__name__: f for f in (bh_10y, cash_only, tsmom_10y, yield_trend_10y, slope_carry_10y, yield_reversion_10y,
                                   easing_regime_10y, curve_rotation, fx_tsmom, fx_carry, fx_reversal, fx_xs_momentum,
                                   fx_basket_long, fx_none, eq_xs_momentum)}


# ------------------------------------------------------------------ JKP factor research (batch J1, 20 Oct 2026)
def jkp_static(v, p):
    """Hold the listed long-short portfolios equally weighted (weights sum to 1)."""
    a = p["assets"]
    return {k: 1.0 / len(a) for k in a}


def jkp_factor_tsmom(v, p):
    """Factor momentum: hold each listed theme (weight 1/N) only if its trailing L-month return (through i-2) > 0."""
    out = {}
    for k in p["assets"]:
        r = _cum(v.rets("ret", k, p["lookback"]))
        if r is not None and r > 0:
            out[k] = 1.0 / len(p["assets"])
    return out


def jkp_mom_crash_filter(v, p):
    """Momentum only when the region's trailing 24-month market excess return (through i-2) is positive."""
    m = _cum(v.rets("ret", p["market"], 24))
    return {p["asset"]: 1.0} if m is not None and m > 0 else {}


def jkp_country_xsmom(v, p):
    """Cross-country momentum: long top-n / short bottom-n country markets by L-month return through i-2."""
    xs = []
    for k in p["assets"]:
        rs = v.rets("ret", k, p["lookback"])
        if None not in rs:
            xs.append((k, _cum(rs)))
    n = p["n"]
    if len(xs) < 2 * n:
        return {}
    xs.sort(key=lambda t: t[1])
    w = 0.5 / n
    return {**{k: -w for k, _ in xs[:n]}, **{k: w for k, _ in xs[-n:]}}


SIGNALS.update({f.__name__: f for f in (jkp_static, jkp_factor_tsmom, jkp_mom_crash_filter, jkp_country_xsmom)})


# ------------------------------------------------------------------ batch 2: FX carry with BLS macro regime filters
def fx_carry_n2(v, p):
    return fx_carry(v, {"n": 2})


def _unemp(v, k):
    return v.macro("LNS14000000", k)


def fx_carry_regime(v, p):
    """Carry (n=2) only in the pre-registered macro regime; else EUR cash. Latest usable BLS month = i-3."""
    k = v.i - 3
    f = p["filter"]
    try:
        if f == "unemp_not_rising":       # 3m average unemployment not above its level 3 months earlier
            a = sum(_unemp(v, k - j) for j in range(3)) / 3
            b = sum(_unemp(v, k - 3 - j) for j in range(3)) / 3
            ok = a <= b
        elif f == "sahm_ok":              # Sahm-rule style: 3m avg minus min of prior 12 months' 3m avgs < 0.5pp
            avg = lambda kk: sum(_unemp(v, kk - j) for j in range(3)) / 3        # noqa: E731
            ok = avg(k) - min(avg(k - j) for j in range(1, 13)) < 0.5
        elif f == "cpi_yoy_below_4":
            ok = v.macro("CUUR0000SA0", k) / v.macro("CUUR0000SA0", k - 12) - 1 < 0.04
        else:
            raise KeyError(f)
    except TypeError:                     # missing BLS value (e.g. 2025-10 not published) -> stay in cash
        return {}
    return fx_carry(v, {"n": 2}) if ok else {}


SIGNALS.update({f.__name__: f for f in (fx_carry_n2, fx_carry_regime)})


# ------------------------------------------------------------------ batch J2 follow-up: volatility-managed factors
def jkp_vol_managed(v, p):
    """Barroso & Santa-Clara (2015) style: weight = trailing-120m sd / trailing-12m sd of the asset (through i-2), capped at 2."""
    from statistics import pstdev
    k = p["asset"]
    short, long_ = v.rets("ret", k, 12), v.rets("ret", k, min(120, v.i - 1))
    if None in short or None in long_ or not pstdev(short):
        return {}
    return {k: min(2.0, pstdev(long_) / pstdev(short))}


SIGNALS.update({jkp_vol_managed.__name__: jkp_vol_managed})
