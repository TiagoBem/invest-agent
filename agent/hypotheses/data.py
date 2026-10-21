"""Monthly research panels from pinned official data in studies/ (Treasury par yields, ECB reference rates, BIS
policy rates). Point-in-time construction (documented in docs/HYPOTHESIS_FACTORY.md):

  month m return window = last observation of month m-1 -> last observation of month m (execution at that close/fix)
  signals for month m may use: completed returns through m-2, level observations at the SECOND-TO-LAST observation of
  month m-1 ('sig' values: published before the execution close), and BIS policy rates at end of m-1 under the
  availability ASSUMPTION that policy rates are announced on or before their effective date (pit_basis='assumption').

Bond returns (approximation, not an index): constant-maturity par bond at tenor T bought at y0 and repriced at y1:
  r = y0 * days/365 - D(y0,T) * dy + 0.5 * C(y0,T) * dy^2       (D modified duration, C convexity of a par bond)
roll-down and the exact coupon schedule are ignored. Cash = 3-month bill: y0(3M) * days/365.
FX excess return of holding currency F vs EUR (S = F per EUR, ECB fix):
  rx = (S0/S1) * (1 + i_F * days/365) - (1 + i_EUR * days/365), policy rates as deposit-rate proxies."""
from collections import defaultdict
from datetime import date

from ..adapters import bis, ecb_fx, treasury as T
from ..analytics.rates_scenarios import par_price
from ..snapshots import SnapshotStore
from ..studies import STUDIES_BASE

TENORS = {"3Mo": 0.25, "2Yr": 2.0, "5Yr": 5.0, "10Yr": 10.0, "30Yr": 30.0}
FX_CCY = ("USD", "JPY", "GBP", "CHF", "SEK", "NOK", "AUD", "CAD", "NZD")
BIS_AREA = {"EUR": "XM", "USD": "US", "JPY": "JP", "GBP": "GB", "CHF": "CH", "SEK": "SE", "NOK": "NO", "AUD": "AU",
            "CAD": "CA", "NZD": "NZ"}


def duration_convexity(y, T, h=1e-4):
    p0 = par_price(y, y, T)
    pu, pd = par_price(y + h, y, T), par_price(y - h, y, T)
    return -(pu - pd) / (2 * h * p0), (pu + pd - 2 * p0) / (p0 * h * h)


def _month(d: str) -> str:
    return d[:7]


def _monthly(daily: dict) -> tuple:
    """daily {date: value} -> (end {month: (date, v)}, sig {month: (date, v)}): last and second-to-last observation."""
    by = defaultdict(list)
    for d in sorted(daily):
        by[_month(d)].append((d, daily[d]))
    end = {m: xs[-1] for m, xs in by.items()}
    sig = {m: xs[-2] if len(xs) > 1 else None for m, xs in by.items()}
    return end, sig


def load_treasury(base=STUDIES_BASE) -> dict:
    st = SnapshotStore(base)
    daily = defaultdict(dict)
    snaps = []
    for y in range(1990, 2027):
        e = st.latest_ok(f"us_treasury_par_yield:{y}")
        if not e:
            continue
        snaps.append(e["snapshot_id"])
        for o in T.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]):
            t = o.series_id.split(":")[-1]
            if t in TENORS and o.value is not None:
                daily[t][o.observation_time[:10]] = o.value / 100
    return {"daily": daily, "snapshots": snaps}


def load_fx(base=STUDIES_BASE) -> dict:
    st = SnapshotStore(base)
    e = st.latest_ok("ecb_eurofxref:hist")
    daily = defaultdict(dict)
    for o in ecb_fx.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]):
        c = o.series_id[-3:]
        if c in FX_CCY:
            daily[c][o.observation_time[:10]] = o.value
    return {"daily": daily, "snapshots": [e["snapshot_id"]]}


def load_policy(base=STUDIES_BASE) -> dict:
    st = SnapshotStore(base)
    e = st.latest_ok("bis:cbpol:m")
    out = defaultdict(dict)
    for o in bis.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]):
        if o.value is not None:
            out[o.series_id.split(":")[-1]][o.observation_time[:7]] = o.value / 100
    return {"monthly": out, "snapshots": [e["snapshot_id"]]}


def _days(d0, d1):
    return (date.fromisoformat(d1) - date.fromisoformat(d0)).days


def bond_panel(tr: dict) -> dict:
    """Monthly panel: months, ret[tenor][i], cash[i], y_sig[tenor][i], y_end[tenor][i] (i = month index)."""
    ends, sigs = {}, {}
    for t, d in tr["daily"].items():
        ends[t], sigs[t] = _monthly(d)
    months = sorted(set(ends["10Yr"]) & set(ends["3Mo"]))
    ret = {t: [None] * len(months) for t in TENORS if t != "3Mo"}
    cash = [None] * len(months)
    y_end = {t: [ends[t].get(m, (None, None))[1] for m in months] for t in TENORS}
    y_sig = {t: [(sigs[t].get(m) or (None, None))[1] for m in months] for t in TENORS}
    for i in range(1, len(months)):
        m0, m1 = months[i - 1], months[i]
        d0, d1 = ends["3Mo"][m0][0], ends["3Mo"][m1][0]
        dt = _days(d0, d1) / 365
        cash[i] = ends["3Mo"][m0][1] * dt
        for t, Tn in TENORS.items():
            if t == "3Mo" or m0 not in ends[t] or m1 not in ends[t]:
                continue
            y0, y1 = ends[t][m0][1], ends[t][m1][1]
            D, C = duration_convexity(y0, Tn)
            dy = y1 - y0
            ret[t][i] = y0 * dt - D * dy + 0.5 * C * dy * dy
    return {"months": months, "ret": ret, "cash": cash, "y_end": y_end, "y_sig": y_sig}


def fx_panel(fx: dict, pol: dict) -> dict:
    """Monthly FX panel (EUR base): rx[ccy][i] excess return of holding ccy deposit vs EUR deposit; eur_cash[i]."""
    ends, sigs = {}, {}
    for c, d in fx["daily"].items():
        ends[c], sigs[c] = _monthly(d)
    months = sorted(set(ends["USD"]))
    P = pol["monthly"]
    rx = {c: [None] * len(months) for c in FX_CCY}
    spot = {c: [None] * len(months) for c in FX_CCY}
    eur_cash = [None] * len(months)
    rate = {c: [P.get(BIS_AREA[c], {}).get(m) for m in months] for c in ("EUR",) + FX_CCY}
    sig = {c: [(sigs[c].get(m) or (None, None))[1] for m in months] for c in FX_CCY}
    for i in range(1, len(months)):
        m0, m1 = months[i - 1], months[i]
        dt = _days(ends["USD"][m0][0], ends["USD"][m1][0]) / 365
        ie = rate["EUR"][i - 1]
        if ie is not None:
            eur_cash[i] = ie * dt
        for c in FX_CCY:
            if m0 in ends[c] and m1 in ends[c]:
                s0, s1 = ends[c][m0][1], ends[c][m1][1]
                spot[c][i] = s0 / s1 - 1
                ic = rate[c][i - 1]
                if ic is not None and ie is not None:
                    rx[c][i] = (s0 / s1) * (1 + ic * dt) - (1 + ie * dt)
    return {"months": months, "rx": rx, "spot": spot, "eur_cash": eur_cash, "rate": rate, "sig": sig}
