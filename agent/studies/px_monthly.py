"""Plan PX1 engine: monthly calendar-time portfolios on the free IEX/SEC panel (see catalogue_px1 for the frozen design).

All signals are point in time: an SEC record is usable at month-end t only if its availability date (filed + 1 day,
or the record's available_utc) is <= t. Prices beyond `last_month` are never loaded (asserted)."""
from __future__ import annotations

import gzip, json, math
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean, pstdev

from ..prices import equity_panel as EP
from .factor_timing import nw_t

DER = EP.SEC_DERIVED
REV_TAGS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "RevenuesNetOfInterestExpense"]


def _d(s):
    return date.fromisoformat(s[:10])


class Panel:
    def __init__(self, first="2016-12", last_month="2024-09", min_px=5.0, min_trades=20):
        self.days = EP.month_ends(first, last_month)
        assert all(d[:7] <= last_month for d in self.days), "look-ahead: price beyond the development window"
        self.prices = EP.load_prices(self.days)
        self.symmap, self.shares = EP.SymbolMap(), EP.Shares()
        self.stats = defaultdict(int)
        self.rets = EP.monthly_returns(self.days, self.prices, self.symmap, self.shares, self.stats)
        self.keysym = EP.key_symbol_on(self.days, self.prices, self.symmap)
        self.elig = {}
        for d in self.days:
            e = {}
            for k, s in self.keysym[d].items():
                b = self.prices[d][s]
                if not k.startswith("SYM:") and b["close"] >= min_px and b["trades"] >= min_trades:
                    e[k] = s
            self.elig[d] = e
        present = defaultdict(set)
        for d in self.days:
            for k in self.keysym[d]:
                present[k].add(d)
        self.last_seen = {k: max(v) for k, v in present.items()}

    def next_ret(self, key, i, delist=None):
        """Return over (days[i], days[i+1]]; delist=-0.30 assigns that return to names that vanish for good."""
        if i + 1 >= len(self.days):
            return None
        r = self.rets.get(key, {}).get(self.days[i + 1])
        if r is None and delist is not None and self.last_seen.get(key) == self.days[i] and i + 1 < len(self.days):
            return delist
        return r


# ---------------- signals (point in time) ----------------
def insider_clusters(days):
    ev = defaultdict(lambda: defaultdict(int))
    with gzip.open(DER / "insider_events_v1.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            if r.get("cik") is None or r.get("amend") or not (r.get("officer_buy") or r.get("director_buy")) or not r.get("buy_usd"):
                continue
            ev[r["available_utc"][:10]][str(int(r["cik"]))] += max(1, int(r.get("n_buy_filings") or 1))
    out = {}
    avail = sorted(ev)
    for d0, d1 in zip(days, days[1:]):
        c = defaultdict(int)
        for a in avail[bisect_right(avail, d0):bisect_right(avail, d1)]:
            for k, n in ev[a].items():
                c[k] += n
        out[d1] = {k for k, n in c.items() if n >= 2}
    return out


def nt_events(days):
    ev = defaultdict(set)
    with gzip.open(DER / "nt_filings_v1.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            a = (_d(r["filed"]) + timedelta(1)).isoformat()
            ev[a].add(str(int(r["cik"])))
    avail = sorted(ev)
    out = {}
    for d0, d1 in zip(days, days[1:]):
        s = set()
        for a in avail[bisect_right(avail, d0):bisect_right(avail, d1)]:
            s |= ev[a]
        out[d1] = s
    return out


def corporate_latest(days, field, max_age_days=460):
    by = defaultdict(list)
    with gzip.open(DER / "corporate_events_v1.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            if r.get(field) is not None and r.get("cik") is not None:
                by[str(int(r["cik"]))].append((r["available_utc"][:10], r[field]))
    for v in by.values():
        v.sort()
    out = {}
    for d in days:
        m = {}
        for k, v in by.items():
            i = bisect_right([x[0] for x in v], d)
            if i and (_d(d) - _d(v[i - 1][0])).days <= max_age_days:
                m[k] = v[i - 1][1]
        out[d] = m
    return out


_PIT_CACHE = {}


def _corporate_pit_series(path=None):
    """{field: {cik: [(available_date, value)]}} for buyback_to_assets and net_issuance_ln, point in time, WITHOUT the
    outcome-filing requirement of fundamental_forecast.rows_for.

    corporate_events_v1 inherits rows_for's condition that the NEXT 10-K exists (it was built for forecasting), which
    makes the signal conditional on survival to the next annual report -- a look-ahead selection bias for a returns test
    (found in the PX1 red team, 21 Oct 2026; plan amendment PX1-2026-10-21-A1). Here: every original 10-K (first
    NetIncomeLoss report 15-400 days after the fiscal year end); as known at that filing date F:
      buyback_to_assets = PaymentsForRepurchaseOfCommonStock / Assets, clipped to [0, 1] (missing repurchases = 0);
      net_issuance_ln   = ln(cover-page shares as of F / as of F - 365 days), clipped to [-1, 1];
    available the day after filing. Same definitions as rows_for otherwise (no revenue filter)."""
    from .fundamental_forecast import Firm
    from .sec_bulk import OUT as FACTS
    key = str(path or FACTS)
    if key in _PIT_CACHE:
        return _PIT_CACHE[key]
    out = {"buyback_to_assets": defaultdict(list), "net_issuance_ln": defaultdict(list)}
    with gzip.open(path or FACTS, "rt") as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("cik") is None:
                continue
            fm, cik = Firm(rec), str(int(rec["cik"]))
            for e in fm.ends("NetIncomeLoss"):
                fr = fm.first("NetIncomeLoss", e)
                if not fr:
                    continue
                F = fr[0]
                if not 15 <= (_d(F) - _d(e)).days <= 400:
                    continue
                avail = (_d(F) + timedelta(days=1)).isoformat()
                at = fm.asof("Assets", e, F)
                if at and at > 0:
                    rp = fm.asof("PaymentsForRepurchaseOfCommonStock", e, F)
                    out["buyback_to_assets"][cik].append((avail, max(0.0, min(1.0, (rp or 0) / at))))
                s0, s1 = fm.shares_asof(F), fm.shares_asof((_d(F) - timedelta(days=365)).isoformat())
                if s0 and s1 and s0 > 0 and s1 > 0:
                    out["net_issuance_ln"][cik].append((avail, max(-1.0, min(1.0, math.log(s0 / s1)))))
    for fld in out.values():
        for v in fld.values():
            v.sort()
    _PIT_CACHE[key] = out
    return out


def corporate_pit(days, field, max_age_days=460, path=None):
    by = _corporate_pit_series(path)[field]
    idx = {k: [x[0] for x in v] for k, v in by.items()}
    out = {}
    for d in days:
        m = {}
        for k, v in by.items():
            i = bisect_right(idx[k], d)
            if i and (_d(d) - _d(v[i - 1][0])).days <= max_age_days:
                m[k] = v[i - 1][1]
        out[d] = m
    return out

def sur_series():
    """-> {cik: [(available_date, sur)]}; as-first-reported quarterly revenue, seasonal differences, >= 4 prior diffs."""
    out = {}
    with gzip.open(DER / "quarterly_rev_v1.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            first = {}
            for tag in REV_TAGS:
                for s, e, v, filed, form in r["facts"].get(tag, {}).get("q", []):
                    if not (75 <= (_d(e) - _d(s)).days <= 105) or v is None:
                        continue
                    if e not in first or filed < first[e][1]:
                        if e in first and first[e][2] < REV_TAGS.index(tag) and filed >= first[e][1]:
                            continue
                        first[e] = (float(v), filed, REV_TAGS.index(tag))
                if len(first) >= 12:
                    break
            ends = sorted(first)
            if len(ends) < 9:
                continue
            diffs = []
            res = []
            for e in ends:
                prev = [p for p in ends if 350 <= (_d(e) - _d(p)).days <= 380]
                if not prev:
                    continue
                dq = first[e][0] - first[prev[0]][0]
                hist = [x for (ee, x) in diffs if ee < e][-8:]
                if len(hist) >= 4:
                    sd = pstdev(hist)
                    if sd > 0:
                        res.append(((_d(first[e][1]) + timedelta(1)).isoformat(), (dq - fmean(hist)) / sd))
                diffs.append((e, dq))
            if res and r.get("cik") is not None:
                out[str(int(r["cik"]))] = sorted(res)
    return out


def sur_latest(days, ser, window_days=92):
    out = {}
    for d in days:
        m = {}
        for k, v in ser.items():
            i = bisect_right([x[0] for x in v], d)
            if i and (_d(d) - _d(v[i - 1][0])).days <= window_days:
                m[k] = v[i - 1][1]
        out[d] = m
    return out


def momentum(P):
    out = {}
    for i, d in enumerate(P.days):
        if i < 12:
            continue
        m = {}
        for k in P.elig[d]:
            rs = [P.rets.get(k, {}).get(P.days[j]) for j in range(i - 11, i)]
            got = [x for x in rs if x is not None]
            if len(got) >= 10:
                m[k] = math.prod(1 + x for x in got) - 1
        out[d] = m
    return out


def reversal(P):
    return {d: {k: P.rets[k][d] for k in P.elig[d] if d in P.rets.get(k, {})} for d in P.days}


# ---------------- portfolios ----------------
def _turnover(w_prev, w):
    keys = set(w_prev) | set(w)
    return 0.5 * sum(abs(w.get(k, 0) - w_prev.get(k, 0)) for k in keys)


def event_portfolio(P, events, h, sign, delist=None, min_names=5):
    """Overlapping cohorts. -> list of dicts per holding month (formation index i)."""
    out, w_prev = [], {}
    for i, d in enumerate(P.days[:-1]):
        cohorts = []
        for j in range(max(0, i - h + 1), i + 1):
            dj = P.days[j]
            c = [k for k in events.get(dj, ()) if k in P.elig[dj]]
            if c:
                cohorts.append(c)
        univ = list(P.elig[d])
        ub = [P.next_ret(k, i, delist) for k in univ]
        ub = [x for x in ub if x is not None]
        if not ub:
            continue
        bench = fmean(ub)
        w, rs = {}, []
        for c in cohorts:
            rr = [(k, P.next_ret(k, i, delist)) for k in c]
            rr = [(k, x) for k, x in rr if x is not None]
            if rr:
                rs.append(fmean(x for _, x in rr))
                for k, _ in rr:
                    w[k] = w.get(k, 0) + 1 / (len(rr) * 1.0)
        n_names = len(w)
        if not rs or n_names < min_names:
            out.append({"form": d, "next": P.days[i + 1], "active": 0.0, "gross": 0.0, "turnover": 0.0, "names": n_names, "held": False})
            w_prev = {}
            continue
        tot = sum(w.values()); w = {k: v / tot for k, v in w.items()}
        port = fmean(rs)
        to = _turnover(w_prev, w); w_prev = w
        out.append({"form": d, "next": P.days[i + 1], "gross": sign * (port - bench), "turnover": to, "names": n_names, "held": True})
    return out


def spread_portfolio(P, signal, q, sign, delist=None, min_names=50):
    out, wl_prev, ws_prev = [], {}, {}
    for i, d in enumerate(P.days[:-1]):
        sig = {k: v for k, v in signal.get(d, {}).items() if k in P.elig[d] and v is not None and not math.isnan(v)}
        if len(sig) < min_names:
            continue
        ks = sorted(sig, key=lambda k: sig[k])
        n = max(1, len(ks) // q)
        bot, top = ks[:n], ks[-n:]
        rt = [P.next_ret(k, i, delist) for k in top]; rb = [P.next_ret(k, i, delist) for k in bot]
        rt = [x for x in rt if x is not None]; rb = [x for x in rb if x is not None]
        if not rt or not rb:
            continue
        wl = {k: 1 / len(top) for k in top}; ws = {k: 1 / len(bot) for k in bot}
        to = _turnover(wl_prev, wl) + _turnover(ws_prev, ws); wl_prev, ws_prev = wl, ws
        out.append({"form": d, "next": P.days[i + 1], "gross": sign * (fmean(rt) - fmean(rb)), "turnover": to, "names": len(sig), "held": True})
    return out


def net(series, bps):
    return [{**x, "active": x["gross"] - bps / 1e4 * x["turnover"] * (1 if x.get("held") else 0)} for x in series]


def stats(series, lag):
    a = [x["active"] for x in series]
    if len(a) < 12:
        return {"n": len(a)}
    h1 = [x["active"] for x in series if x["form"][:7] <= "2021-03"]
    h2 = [x["active"] for x in series if x["form"][:7] > "2021-03"]
    sd = pstdev(a)
    return {"n": len(a), "months_held": sum(1 for x in series if x.get("held")), "mean_m": fmean(a), "ann": 12 * fmean(a),
            "nw_t": nw_t(a, lags=lag), "sharpe_ann": (fmean(a) / sd * math.sqrt(12)) if sd else None,
            "half1_mean_m": fmean(h1) if h1 else None, "half2_mean_m": fmean(h2) if h2 else None,
            "avg_turnover": fmean(x["turnover"] for x in series), "avg_names": fmean(x["names"] for x in series)}
