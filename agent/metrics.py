"""Deterministic metrics computed from extracted facts. Every metric records
its formula, its input fact ids and either a value or null + reason.

Definitions (methodology m0.1.0):
  gross_margin        = gross_profit / revenue
  operating_margin    = operating_income / revenue
  net_margin          = net_income / revenue
  fcf                 = operating_cash_flow - capex         (capex = payments for PP&E, reported positive)
  fcf_margin          = fcf / revenue
  fcf_conversion      = fcf / net_income
  fcf_after_sbc       = fcf - sbc
  total_debt          = lt_debt_total (or lt_debt_current + lt_debt_noncurrent if total not tagged)
                        + commercial_paper + short_term_borrowings (components not reported are excluded and listed)
  net_debt            = total_debt - cash - securities_current            (narrow: liquid assets only)
  net_debt_incl_lt    = net_debt - securities_noncurrent                    (broad: incl. long-term marketable securities)
  effective_tax_rate  = income_tax / pretax_income
  roe                 = net_income / average(equity_begin, equity_end)      (null if either missing)
  roic_approx         = operating_income * (1 - effective_tax_rate) / average(invested_capital_begin, invested_capital_end)
                        invested_capital = equity + total_debt - cash - securities_current
                        (approximation: ignores leases, goodwill nuances, non-operating assets other than cash/current securities)
  dividend_payout     = dividends_paid / net_income
  total_payout        = (dividends_paid + buybacks) / net_income
  buybacks_to_fcf     = buybacks / fcf
  sbc_to_revenue      = sbc / revenue
  share_change_yoy    = shares_outstanding_t / shares_outstanding_{t-1} - 1  (balance-sheet shares; split-restated values as selected)
  CAGR(x, n)          = (x_end / x_start) ** (1/n) - 1, n = number of fiscal years between the two period ends;
                        null if either value missing or <= 0
"""
from .facts import get, value as fval


def _m(mid, name, formula, unit, value, inputs, reason=None, period_end=None):
    return {"metric_id": mid, "name": name, "formula": formula, "unit": unit,
            "value": value, "inputs": inputs, "null_reason": None if value is not None else (reason or "insufficient inputs"),
            "period_end": period_end}


def _v(f):
    return fval(f)


def ratio(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


def cagr(start, end, years):
    if start is None or end is None or years <= 0 or start <= 0 or end <= 0:
        return None
    return (end / start) ** (1.0 / years) - 1.0


def total_debt(facts, t, end):
    f_tot = get(facts, t, "lt_debt_total", end)
    parts, inputs, excluded = 0.0, [], []
    if f_tot is not None:
        parts += f_tot["value"]; inputs.append(f_tot["fact_id"])
    else:
        c, n = get(facts, t, "lt_debt_current", end), get(facts, t, "lt_debt_noncurrent", end)
        if c is None or n is None:
            return None, inputs, "term debt not available (neither total nor both components)"
        parts += c["value"] + n["value"]; inputs += [c["fact_id"], n["fact_id"]]
    for k in ("commercial_paper", "short_term_borrowings"):
        f = get(facts, t, k, end)
        if f is None:
            excluded.append(k)
        else:
            parts += f["value"]; inputs.append(f["fact_id"])
    return parts, inputs, (f"not reported, excluded: {excluded}" if excluded else None)


def compute(extraction: dict, ticker: str) -> dict:
    facts, ends = extraction["facts"], extraction["fiscal_year_ends"]
    t = ticker
    out = {}

    def add(m):
        out[m["metric_id"]] = m

    for i, e in enumerate(ends):
        g = lambda k: get(facts, t, k, e)
        rev, gp, oi, ni = g("revenue"), g("gross_profit"), g("operating_income"), g("net_income")
        ocf, capex, sbc = g("operating_cash_flow"), g("capex"), g("sbc")
        fy = e[:4]
        def ids(*fs):
            return [f["fact_id"] for f in fs if f is not None]
        add(_m(f"M:{t}:gross_margin:{e}", "Gross margin", "gross_profit / revenue", "ratio", ratio(_v(gp), _v(rev)), ids(gp, rev), period_end=e))
        add(_m(f"M:{t}:operating_margin:{e}", "Operating margin", "operating_income / revenue", "ratio", ratio(_v(oi), _v(rev)), ids(oi, rev), period_end=e))
        add(_m(f"M:{t}:net_margin:{e}", "Net margin", "net_income / revenue", "ratio", ratio(_v(ni), _v(rev)), ids(ni, rev), period_end=e))
        fcf = (_v(ocf) - _v(capex)) if ocf is not None and capex is not None else None
        add(_m(f"M:{t}:fcf:{e}", "Free cash flow", "operating_cash_flow - capex", "USD", fcf, ids(ocf, capex), period_end=e))
        add(_m(f"M:{t}:fcf_margin:{e}", "FCF margin", "fcf / revenue", "ratio", ratio(fcf, _v(rev)), ids(ocf, capex, rev), period_end=e))
        add(_m(f"M:{t}:fcf_conversion:{e}", "FCF conversion", "fcf / net_income", "ratio", ratio(fcf, _v(ni)), ids(ocf, capex, ni), period_end=e))
        add(_m(f"M:{t}:fcf_after_sbc:{e}", "FCF after SBC", "fcf - sbc", "USD",
               (fcf - _v(sbc)) if fcf is not None and sbc is not None else None, ids(ocf, capex, sbc), period_end=e))
        add(_m(f"M:{t}:sbc_to_revenue:{e}", "SBC / revenue", "sbc / revenue", "ratio", ratio(_v(sbc), _v(rev)), ids(sbc, rev), period_end=e))
        td, td_in, td_note = total_debt(facts, t, e)
        add(_m(f"M:{t}:total_debt:{e}", "Total debt", "term debt + commercial paper + short-term borrowings", "USD", td, td_in,
               reason=td_note, period_end=e) | ({"note": td_note} if td_note and td is not None else {}))
        cash, sc, snc = g("cash"), g("securities_current"), g("securities_noncurrent")
        nd = (td - _v(cash) - _v(sc)) if td is not None and cash is not None and sc is not None else None
        add(_m(f"M:{t}:net_debt:{e}", "Net debt (narrow)", "total_debt - cash - securities_current", "USD", nd, td_in + ids(cash, sc), period_end=e))
        ndl = (nd - _v(snc)) if nd is not None and snc is not None else None
        add(_m(f"M:{t}:net_debt_incl_lt:{e}", "Net debt incl. non-current securities", "net_debt - securities_noncurrent", "USD", ndl, td_in + ids(cash, sc, snc), period_end=e))
        tax, pti = g("income_tax"), g("pretax_income")
        etr = ratio(_v(tax), _v(pti))
        add(_m(f"M:{t}:effective_tax_rate:{e}", "Effective tax rate", "income_tax / pretax_income", "ratio", etr, ids(tax, pti), period_end=e))
        div, bb = g("dividends_paid"), g("buybacks")
        add(_m(f"M:{t}:dividend_payout:{e}", "Dividend payout", "dividends_paid / net_income", "ratio", ratio(_v(div), _v(ni)), ids(div, ni), period_end=e))
        add(_m(f"M:{t}:total_payout:{e}", "Total payout", "(dividends_paid + buybacks) / net_income", "ratio",
               ratio(_v(div) + _v(bb), _v(ni)) if div is not None and bb is not None else None, ids(div, bb, ni), period_end=e))
        add(_m(f"M:{t}:buybacks_to_fcf:{e}", "Buybacks / FCF", "buybacks / fcf", "ratio", ratio(_v(bb), fcf), ids(bb, ocf, capex), period_end=e))
        if i > 0:
            p = ends[i - 1]
            eq0, eq1 = get(facts, t, "equity", p), g("equity")
            avg_eq = (_v(eq0) + _v(eq1)) / 2 if eq0 is not None and eq1 is not None else None
            add(_m(f"M:{t}:roe:{e}", "Return on equity", "net_income / avg(equity_begin, equity_end)", "ratio", ratio(_v(ni), avg_eq), ids(ni, eq0, eq1), period_end=e))
            def ic(end):
                tdx, tin, _ = total_debt(facts, t, end)
                eq, c_, s_ = get(facts, t, "equity", end), get(facts, t, "cash", end), get(facts, t, "securities_current", end)
                if None in (tdx, eq, c_, s_):
                    return None, tin
                return eq["value"] + tdx - c_["value"] - s_["value"], tin + [eq["fact_id"], c_["fact_id"], s_["fact_id"]]
            ic0, in0 = ic(p)
            ic1, in1 = ic(e)
            nopat = _v(oi) * (1 - etr) if oi is not None and etr is not None else None
            avg_ic = (ic0 + ic1) / 2 if ic0 is not None and ic1 is not None else None
            roic = ratio(nopat, avg_ic) if avg_ic is not None and avg_ic > 0 else None
            add(_m(f"M:{t}:roic_approx:{e}", "ROIC (approximation)",
                   "operating_income*(1-effective_tax_rate) / avg(invested_capital); IC = equity + total_debt - cash - securities_current",
                   "ratio", roic, ids(oi, tax, pti) + in0 + in1,
                   reason="invested capital not positive or inputs missing", period_end=e))
            s0, s1 = get(facts, t, "shares_outstanding", p), g("shares_outstanding")
            add(_m(f"M:{t}:share_change_yoy:{e}", "Share count change YoY", "shares_t / shares_{t-1} - 1", "ratio",
                   (ratio(_v(s1), _v(s0)) - 1) if s0 is not None and s1 is not None and _v(s0) else None, ids(s0, s1), period_end=e))

    def series_val(key, e):
        if key == "fcf":
            m = out.get(f"M:{t}:fcf:{e}")
            return (m["value"] if m else None), (m["inputs"] if m else [])
        f = get(facts, t, key, e)
        if f is not None and f.get("split_status") == "unknown":
            return None, [f["fact_id"]]
        return _v(f), ([f["fact_id"]] if f else [])

    last = ends[-1]
    for key, label in (("revenue", "Revenue"), ("net_income", "Net income"), ("fcf", "Free cash flow"),
                       ("eps_diluted", "Diluted EPS"), ("shares_outstanding", "Shares outstanding")):
        for n in (3, 5, 10):
            if len(ends) <= n:
                continue
            first = ends[-1 - n]
            a, ia = series_val(key, first)
            b, ib = series_val(key, last)
            add(_m(f"M:{t}:{key}_cagr_{n}y:{last}", f"{label} CAGR {n}y", f"({key}_end/{key}_start)^(1/{n})-1", "ratio",
                   cagr(a, b, n), ia + ib, reason="start/end missing or non-positive", period_end=last)
                | {"window": [first, last]})
    return out
