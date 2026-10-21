"""Panels v2 (batch 1-R, 20 Oct 2026) — corrections from reports/batch1_audit_2026-10-20.md. v1 (data.py) is kept
unchanged so batch-1 records stay reproducible.

Changes vs v1:
  * Bonds: EXACT holding-period return of a constant-maturity par bond (semi-annual coupon = y0, bought at par at the
    end of month m-1, sold at the end of month m at the par yield INTERPOLATED at the remaining maturity T-dt, dirty
    price) -> includes coupon carry AND roll-down; v1 used y0*dt - D*dy + C/2*dy^2 at constant maturity (no roll-down).
    Still a synthetic instrument: 'rate-movement study on synthetic constant-maturity bonds, not an investable return'.
  * FX: money-market day counts (ACT/360 EUR USD JPY CHF SEK NOK; ACT/365 GBP AUD CAD NZD); forward-equivalent excess
    return F0/S1 - 1 with F0 = S0 (1+i_F dt_F)/(1+i_EUR dt_E) (covered-interest-parity forward from policy rates).
  * Availability timestamps for every value a signal can read (UTC ISO strings) + a decision time per month, so the
    AuditedView can assert publication <= decision for every access:
      Treasury obs d: available d+1 00:00 America/New_York (conservative; Treasury posts end of day).
      ECB obs d: available d 16:00 Europe/Berlin (publication ~16:00 CET); decision/execution = last fix of month m-1
        at 14:15 Europe/Berlin (FX) or 17:00 America/New_York of the last Treasury date (rates).
      BIS end-of-period monthly policy rate of month j: available first day of month j+1 00:00 UTC (no release
        timestamps; value effective on the last calendar day). Signals read month (i-1-rate_lag): lag 0 (= v1) is
        NOT available at the decision time -> flagged; pre-registered 1-R uses rate_lag=1.
  * `seal(panel, end)` truncates every array at the end of the development window: holdout months do not exist in
    any object a strategy or a statistic can touch."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import data as D1
from ..adapters import treasury as T
from ..snapshots import SnapshotStore
from ..studies import STUDIES_BASE

NY, CET, UTC = ZoneInfo("America/New_York"), ZoneInfo("Europe/Berlin"), ZoneInfo("UTC")
ALL_TENORS = {"1Yr": 1.0, "2Yr": 2.0, "3Yr": 3.0, "5Yr": 5.0, "7Yr": 7.0, "10Yr": 10.0, "3Mo": 0.25, "30Yr": 30.0, "20Yr": 20.0}
ACT360 = {"EUR", "USD", "JPY", "CHF", "SEK", "NOK"}


def _iso(d, t, tz):
    return datetime.combine(date.fromisoformat(d), t, tz).astimezone(UTC).isoformat()


def dirty_price(y, c, tau):
    """Per 100 face; semi-annual coupons c/2 at tau, tau-0.5, ... > 0; street-convention discounting."""
    v = 1 + y / 2
    pv, t = 0.0, tau
    while t > 1e-9:
        pv += 50 * c * v ** (-2 * t)
        t -= 0.5
    return pv + 100 * v ** (-2 * tau)


def interp(curve: dict, tau: float):
    pts = sorted((ALL_TENORS[k], v) for k, v in curve.items() if v is not None and k in ALL_TENORS and k != "3Mo")
    for (t0, y0), (t1, y1) in zip(pts, pts[1:]):
        if t0 <= tau <= t1:
            return y0 + (y1 - y0) * (tau - t0) / (t1 - t0)
    return None


def load_treasury_all(base=STUDIES_BASE) -> dict:
    st = SnapshotStore(base)
    daily = defaultdict(dict)
    for y in range(1990, 2027):
        e = st.latest_ok(f"us_treasury_par_yield:{y}")
        if e:
            for o in T.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]):
                t = o.series_id.split(":")[-1]
                if t in ALL_TENORS and o.value is not None:
                    daily[t][o.observation_time[:10]] = o.value / 100
    return {"daily": daily}


def bond_panel(tr: dict) -> dict:
    ends, sigs = {}, {}
    for t, dd in tr["daily"].items():
        ends[t], sigs[t] = D1._monthly(dd)
    months = sorted(set(ends["10Yr"]) & set(ends["3Mo"]))
    n = len(months)
    ret = {t: [None] * n for t in ("2Yr", "10Yr")}
    ret_v1 = {t: [None] * n for t in ("2Yr", "10Yr")}
    cash = [None] * n
    y_end = {t: [ends[t].get(m, (None, None))[1] for m in months] for t in ALL_TENORS}
    y_sig = {t: [(sigs[t].get(m) or (None, None))[1] for m in months] for t in ALL_TENORS}
    end_date = [ends["3Mo"][m][0] for m in months]
    sig_date = [(sigs["3Mo"].get(m) or (None,))[0] for m in months]
    for i in range(1, n):
        m0, m1 = months[i - 1], months[i]
        dt = (date.fromisoformat(end_date[i]) - date.fromisoformat(end_date[i - 1])).days / 365
        cash[i] = ends["3Mo"][m0][1] * dt
        curve1 = {t: (ends[t].get(m1) or (None, None))[1] for t in ALL_TENORS if t in ends}
        for t in ("2Yr", "10Yr"):
            if m0 not in ends[t] or m1 not in ends[t]:
                continue
            Tn, y0, y1 = ALL_TENORS[t], ends[t][m0][1], ends[t][m1][1]
            yi = interp(curve1, Tn - dt)
            if yi is not None:
                ret[t][i] = dirty_price(yi, y0, Tn - dt) / 100 - 1
            Dm, C = D1.duration_convexity(y0, Tn)
            ret_v1[t][i] = y0 * dt - Dm * (y1 - y0) + 0.5 * C * (y1 - y0) ** 2
    close = time(17, 0)
    avail_end = [_iso((date.fromisoformat(d) + timedelta(days=1)).isoformat(), time(0, 0), NY) for d in end_date]
    avail_sig = [_iso((date.fromisoformat(d) + timedelta(days=1)).isoformat(), time(0, 0), NY) if d else None for d in sig_date]
    decision = [_iso(d, close, NY) for d in end_date]                     # month i decided/executed at end of i-1
    return {"months": months, "ret": ret, "ret_v1": ret_v1, "cash": cash, "y_end": y_end, "y_sig": y_sig,
            "avail": {"ret": avail_end, "level": avail_end, "sig": avail_sig}, "decision_time": decision,
            "end_date": end_date}


def fx_panel(fx: dict, pol: dict, rate_lag: int = 1) -> dict:
    ends, sigs = {}, {}
    for c, dd in fx["daily"].items():
        ends[c], sigs[c] = D1._monthly(dd)
    months = sorted(set(ends["USD"]))
    n = len(months)
    P = pol["monthly"]
    rx = {c: [None] * n for c in D1.FX_CCY}
    eur_cash = [None] * n
    rate = {c: [P.get(D1.BIS_AREA[c], {}).get(m) for m in months] for c in ("EUR",) + D1.FX_CCY}
    sig = {c: [(sigs[c].get(m) or (None, None))[1] for m in months] for c in D1.FX_CCY}
    end_date = [ends["USD"][m][0] for m in months]
    sig_date = [(sigs["USD"].get(m) or (None,))[0] for m in months]
    for i in range(1, n):
        m0, m1 = months[i - 1], months[i]
        days = (date.fromisoformat(end_date[i]) - date.fromisoformat(end_date[i - 1])).days
        ie = rate["EUR"][i - 1]
        de = days / (360 if "EUR" in ACT360 else 365)
        if ie is not None:
            eur_cash[i] = ie * de
        for c in D1.FX_CCY:
            if m0 in ends[c] and m1 in ends[c] and ie is not None and rate[c][i - 1] is not None:
                s0, s1 = ends[c][m0][1], ends[c][m1][1]
                dc = days / (360 if c in ACT360 else 365)
                f0 = s0 * (1 + rate[c][i - 1] * dc) / (1 + ie * de)
                rx[c][i] = f0 / s1 - 1
    first_next = []
    for m in months:
        y, mo = int(m[:4]), int(m[5:7]) + 1
        y, mo = y + (mo - 1) // 12, (mo - 1) % 12 + 1
        first_next.append(datetime(y, mo, 1, tzinfo=UTC).isoformat())
    avail_end = [_iso(d, time(16, 0), CET) for d in end_date]
    avail_sig = [_iso(d, time(16, 0), CET) if d else None for d in sig_date]
    decision = [_iso(d, time(14, 15), CET) for d in end_date]
    return {"months": months, "rx": rx, "eur_cash": eur_cash, "rate": rate, "sig": sig, "rate_lag": rate_lag,
            "avail": {"ret": avail_end, "level": avail_end, "sig": avail_sig, "rate": first_next},
            "decision_time": decision, "end_date": end_date}


def seal(panel: dict, end: int) -> dict:
    """Copy of the panel with every per-month array cut at index `end` (exclusive)."""
    def cut(x):
        if isinstance(x, list):
            return x[:end]
        if isinstance(x, dict):
            return {k: cut(v) for k, v in x.items()}
        return x
    out = cut(panel)
    out["sealed_at"] = panel["months"][end - 1]
    return out
