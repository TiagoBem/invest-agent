"""Transparent FCF-based DCF, reverse DCF and own-history multiples.

Model (methodology m0.1.0), all inputs explicit:
  FCF_0                = base free cash flow (latest fiscal year, from metrics)
  years 1..N1          : FCF_t = FCF_{t-1} * (1 + g1)
  years N1+1..N1+N2    : growth fades linearly from g1 to gT
                         g_t = g1 + (gT - g1) * k / N2, k = 1..N2
  terminal value at N  = FCF_N * (1 + gT) / (r - gT),  N = N1 + N2
  r                    = risk_free (DGS10 latest) + equity_risk_premium (assumption)
  PV                   = sum FCF_t / (1+r)^t + TV / (1+r)^N
  equity value         = PV + net_cash   (net_cash definition given by caller)
  value per share      = equity value / shares
Simplifications (stated in the report): annual end-of-year discounting from the
valuation date; FCF_0 is the last reported fiscal year (not TTM); no explicit
beta; no dilution modelling beyond the share count used.
"""
from dataclasses import dataclass


class ValuationError(Exception):
    pass


def growth_path(g1: float, n1: int, n2: int, gT: float) -> list[float]:
    path = [g1] * n1
    for k in range(1, n2 + 1):
        path.append(gT if k == n2 else g1 + (gT - g1) * k / n2)
    return path


def dcf(fcf0: float, g1: float, n1: int, n2: int, gT: float, r: float,
        net_cash: float, shares: float) -> dict:
    if r <= gT:
        raise ValuationError(f"discount rate {r} must exceed terminal growth {gT}")
    if shares <= 0:
        raise ValuationError("shares must be positive")
    if n1 + n2 <= 0:
        raise ValuationError("need at least one projection year")
    flows, pv_sum, f = [], 0.0, fcf0
    for t, g in enumerate(growth_path(g1, n1, n2, gT), start=1):
        f = f * (1 + g)
        pv = f / (1 + r) ** t
        pv_sum += pv
        flows.append({"year": t, "growth": g, "fcf": f, "pv": pv})
    n = n1 + n2
    tv = f * (1 + gT) / (r - gT)
    pv_tv = tv / (1 + r) ** n
    ev = pv_sum + pv_tv
    eq = ev + net_cash
    return {"flows": flows, "pv_explicit": pv_sum, "terminal_value": tv, "pv_terminal": pv_tv,
            "enterprise_value": ev, "equity_value": eq, "per_share": eq / shares,
            "terminal_share_of_value": pv_tv / ev if ev else None}


def reverse_dcf_growth(price: float, fcf0: float, n1: int, n2: int, gT: float, r: float,
                       net_cash: float, shares: float, lo: float = -0.5, hi: float = 1.0,
                       tol: float = 1e-7, max_iter: int = 300) -> float | None:
    """Stage-1 growth g1 such that dcf(...).per_share == price. None if no root in [lo, hi]."""
    def f(g):
        return dcf(fcf0, g, n1, n2, gT, r, net_cash, shares)["per_share"] - price
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        return None
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(fm) < tol or (hi - lo) < tol:
            return mid
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def percentile_rank(values: list[float], x: float) -> float | None:
    v = [a for a in values if a is not None]
    if not v:
        return None
    return sum(1 for a in v if a <= x) / len(v)


def median(values):
    v = sorted(a for a in values if a is not None)
    if not v:
        return None
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2
