"""H-COTEQ (21 Oct 2026): COT positioning in equity-index futures vs JKP monthly market excess returns.

Markets (pre-specified): usa = S&P 500 big (138741) + 0.2 x E-mini (13874A) in big-contract equivalents (legacy + TFF);
jpn = Nikkei USD (240741, legacy only); emerging = MSCI EM (244042, ICE, legacy + TFF, from 2011-06).
Returns: JKP `<region>:mkt` monthly USD excess return (an index-futures-like excess return; CC BY-NC 4.0).
PIT: the signal for month m uses the latest COT report with availability (calendar.available_utc_report, incl. the TFF
first-publication rule) strictly before the LAST CALENDAR DAY of m at 00:00 UTC (so a Friday 15:30 ET release on the
last day is not used for that month-end); it earns month m+1's return. Rows before 2000-10 have no modelled release
calendar -> history only; research months start 2001-01. Dev months: returns <= 2023-12 (JKP 2024-01.. and the COT
holdout 2024-10..2026-09 are never built). Asserted in `Monthly.signal_row` (counts in STATS)."""
import calendar as _cal
from bisect import bisect_left
from collections import defaultdict

from . import indicators as IND, store
from .calendar import available_utc_report

DEV_FIRST, DEV_LAST = "2001-01", "2023-12"
MARKETS = {"usa": {"legacy": [("138741", 1.0), ("13874A", 0.2)], "tff": [("138741", 1.0), ("13874A", 0.2)], "jkp": "usa:mkt"},
           "jpn": {"legacy": [("240741", 1.0)], "tff": [], "jkp": "jpn:mkt"},
           "emerging": {"legacy": [("244042", 1.0)], "tff": [("244042", 1.0)], "jkp": "emerging:mkt"}}
CATS = {"legacy": ("noncomm",), "tff": ("lev_money", "asset_mgr")}
STATS = {"checks": 0, "violations": 0}


class LookAhead(AssertionError):
    pass


def combine(rows, parts, report):
    """Sum positions/OI of several contracts per as_of with multipliers (big-contract equivalents)."""
    mult = dict(parts)
    by = defaultdict(list)
    for r in rows:
        if r["code"] in mult:
            by[r["as_of"]].append(r)
    out = []
    for a, rs in sorted(by.items()):
        cat = {}
        for r in rs:
            m = mult[r["code"]]
            for c, v in r["cat"].items():
                if v is None:
                    continue
                acc = cat.setdefault(c, [0.0, 0.0, 0.0])
                for i in range(3):
                    acc[i] += m * (v[i] or 0.0) if i < len(v) else 0.0
        oi = sum(mult[r["code"]] * float(r["oi"] or 0) for r in rs)
        avail = available_utc_report(report, a) if a >= "2000-10-01" else None
        out.append({"as_of": a, "oi": oi, "cat": cat, "avail": avail})
    return out


def month_cut(m):
    y, mo = int(m[:4]), int(m[5:])
    return f"{m}-{_cal.monthrange(y, mo)[1]:02d}T00:00:00Z"


class Monthly:
    """Monthly sampled indicators for one market/report family."""

    def __init__(self, rows, cats):
        self.rows = rows
        self.ind = IND.all_indicators(rows, cats)
        for c in cats:
            x = self.ind[c]["net_oi"]
            self.ind[c]["d13"] = IND.change(x, 13)
        self.av = [r["avail"] or "9999" for r in rows]

    def signal_row(self, m):
        cut = month_cut(m)
        idx = [i for i, a in enumerate(self.av) if a < cut]
        if not idx:
            return None
        i = max(idx, key=lambda k: self.rows[k]["as_of"])
        STATS["checks"] += 1
        if not self.av[i] < cut:
            STATS["violations"] += 1
            raise LookAhead(f"{self.rows[i]['as_of']} avail {self.av[i]} >= {cut}")
        return i

    def get(self, cat, name, i):
        return None if i is None else self.ind[cat][name][i]


def build(months, jkp_series):
    """-> {market: {"ret": [r_{m+1} aligned to decision month m], "mom12": [...], "legacy": Monthly, "tff": Monthly|None,
    "idx": {"legacy": [...], "tff": [...]}}} for decision months m in DEV_FIRST..(DEV_LAST - 1 month)."""
    leg_all = store.load("legacy_fut", codes={c for v in MARKETS.values() for c, _ in v["legacy"]})
    tff_all = store.load("tff_fut", codes={c for v in MARKETS.values() for c, _ in v["tff"]})
    out = {}
    for mk, spec in MARKETS.items():
        s = jkp_series[spec["jkp"]]
        ms = sorted(m for m in s if m <= DEV_LAST)
        L = Monthly(combine(leg_all, spec["legacy"], "legacy_fut"), CATS["legacy"])
        T = Monthly(combine(tff_all, spec["tff"], "tff_fut"), CATS["tff"]) if spec["tff"] else None
        dec = [m for m in months if DEV_FIRST <= m <= DEV_LAST and m in s]
        dec = [m for m in dec if ms.index(m) + 1 < len(ms)]
        ret, mom, il, it, vol = [], [], [], [], []
        for m in dec:
            k = ms.index(m)
            ret.append(s[ms[k + 1]])
            past = [s[x] for x in ms[max(0, k - 11):k + 1]]
            mom.append(sum(past) if len(past) == 12 else None)
            pv = [abs(s[x]) for x in ms[max(0, k - 11):k + 1]]
            vol.append(sum(pv) / len(pv))
            il.append(L.signal_row(m))
            it.append(T.signal_row(m) if T else None)
        out[mk] = {"months": dec, "ret": ret, "mom12": mom, "absvol12": vol, "legacy": L, "tff": T, "idx": {"legacy": il, "tff": it}}
    return out


def _clip(x):
    return max(-1.0, min(1.0, x))


def signal(P, sig, g):
    """-> list of s in [-1, 1] per decision month (0 when data missing). Weight on the market = 1 + s; active = s * r."""
    fam = "legacy" if g["cat"] == "noncomm" else "tff"
    M = P[fam]
    if M is None:
        return [0.0] * len(P["months"])
    out = []
    for j, i in enumerate(P["idx"][fam]):
        c = g["cat"]
        if sig == "contra":
            p = M.get(c, "pct3y", i)
            out.append(0.0 if p is None else (-1.0 if p >= g["hi"] else 1.0 if p <= 1 - g["hi"] else 0.0))
        elif sig == "trend":
            d = M.get(c, "d4" if g["n"] == 4 else "d13", i)
            out.append(0.0 if d is None else (1.0 if d > 0 else -1.0 if d < 0 else 0.0))
        elif sig == "zcontra":
            z = M.get(c, "z3y" if g["w"] == 3 else "z5y", i)
            out.append(0.0 if z is None else -_clip(z / 2))
        elif sig == "spread":
            za, zl = M.get("asset_mgr", f"z{g['w']}y", i), M.get("lev_money", f"z{g['w']}y", i)
            out.append(0.0 if za is None or zl is None else _clip((za - zl) / 2))
        elif sig == "momfilter":
            mo = P["mom12"][j]
            if mo is None:
                out.append(0.0); continue
            s = 1.0 if mo > 0 else -1.0
            p = M.get(c, "pct3y", i)
            crowded = p is not None and ((s > 0 and p >= g["hi"]) or (s < 0 and p <= 1 - g["hi"]))
            out.append(0.0 if crowded else s)
        else:
            raise KeyError(sig)
    return out


def pmom(P):
    return [0.0 if m is None else (1.0 if m > 0 else -1.0) for m in P["mom12"]]


def active(P, s, cost_bp):
    """Net active return vs buy-and-hold: s_m * r_{m+1} - cost * |s_m - s_{m-1}|."""
    out, prev = [], 0.0
    for x, r in zip(s, P["ret"]):
        out.append(x * r - cost_bp / 1e4 * abs(x - prev)); prev = x
    return out
