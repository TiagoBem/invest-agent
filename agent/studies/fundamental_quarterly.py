"""Study F2 (21 Oct 2026): next-quarter revenue (YoY log growth) forecasts vs the SEASONAL random walk, SEC XBRL as filed.

Origin = first filing date F_q reporting quarter q's 3-month revenue (derived fiscal Q4s are stamped with the 10-K date).
Target y = ln(R_{q+1} / R_{q-3}) on the F_{q+1} basis, clipped to [-1, 1]. Baseline SRW: R_{q+1} = R_{q-3} (y_hat = 0).
Models (counted trials): RW (level: R_{q+1} = R_q -> y_hat = ln(R_q/R_{q-3})), SRWD (seasonal RW with drift: last YoY
growth g_q), OLS on [g_q, g_{q-1}, ln(R_q/R_{q-3})] fit on pairs whose outcome was filed before Jan 1 of the test year.
Test origins 2012..2023 by calendar year; origins >= 2024-01-01 are the vault (not evaluated). MASE = MAE / MAE(SRW)."""
import gzip, json, math
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean, median

from .fundamental_forecast import ols, t_cdf, _q
from .sec_bulk import REVENUE
from .sec_quarterly import OUT as FACTS

MIN_Q_REV = 2.5e6
TEST_YEARS = list(range(2012, 2024))
VAULT_FROM = "2024-01-01"


def _d(s):
    return date.fromisoformat(s)


class QFirm:
    def __init__(self, rec):
        self.cik = rec["cik"]
        self.v = {}                                   # tag -> end -> sorted [(filed, val)]
        for tag, fx in rec["facts"].items():
            m = defaultdict(list)
            for st, e, val, filed, form in fx["q"]:
                m[e].append((filed, val))
            firstq = {e: min(v)[0] for e, v in m.items()}
            for st, e, val, filed, form in fx["a"]:   # derive Q4 if missing
                if e in m:
                    continue
                ds, de = _d(st), _d(e)
                qs = [(qe, min(v)) for qe, v in m.items() if ds - timedelta(5) <= _d(qe) - timedelta(91) and _d(qe) < de - timedelta(45)]
                qs = [z for z in qs if z[1][0] <= filed]
                if len(qs) == 3 and val is not None:
                    q4 = val - sum(z[1][1] for z in qs)
                    if q4 > 0:
                        m[e].append((filed, q4))
            self.v[tag] = {e: sorted(v) for e, v in m.items()}

    def asof(self, tag, e, D):
        v = self.v.get(tag, {}).get(e)
        if not v:
            return None
        i = bisect_right([f for f, _ in v], D)
        return v[i - 1][1] if i else None

    def first(self, tag, e):
        v = self.v.get(tag, {}).get(e)
        return v[0] if v else None


def _near(ends, e, days, tol=16):
    t = _d(e) - timedelta(days)
    c = [x for x in ends if abs((_d(x) - t).days) <= tol]
    return c[0] if c else None


def rows_for(f: QFirm, keep_unresolved=False):
    out = []
    tags = [t for t in REVENUE if t in f.v]
    ends = sorted({e for t in tags for e in f.v[t]})
    for e in ends:
        row = None
        for t in tags:
            E = sorted(f.v[t])
            fr = f.first(t, e)
            if not fr:
                continue
            F = fr[0]
            if not 15 <= (_d(F) - _d(e)).days <= 200:
                continue
            e1, e3, e4, e5 = (_near(E, e, k) for k in (91, 273, 365, 456))
            if not (e3 and e4):
                continue
            R = {k: f.asof(t, x, F) if x else None for k, x in (("q", e), ("q1", e1), ("q3", e3), ("q4", e4), ("q5", e5))}
            if R["q"] is None or R["q3"] is None or R["q4"] is None or min(R["q"], R["q3"], R["q4"]) <= 0 or R["q"] < MIN_Q_REV:
                continue
            row = {"cik": f.cik, "end": e, "origin": F, "tag": t, "g": max(-1, min(1, math.log(R["q"] / R["q4"]))),
                   "lvl": max(-1, min(1, math.log(R["q"] / R["q3"])))}
            row["g1"] = max(-1, min(1, math.log(R["q1"] / R["q5"]))) if R["q1"] and R["q5"] and R["q1"] > 0 and R["q5"] > 0 else None
            break
        if not row:
            continue
        for t in tags:                                # outcome: next quarter on its own filing's basis
            E = sorted(f.v[t])
            en = _near(E, e, -91)
            if not en:
                continue
            nx = f.first(t, en)
            if not nx or nx[0] <= row["origin"]:
                continue
            base = f.asof(t, _near(E, e, 273) or "", nx[0]) if _near(E, e, 273) else None
            if base and base > 0 and nx[1] and nx[1] > 0:
                row.update(outcome_filed=nx[0], y=max(-1, min(1, math.log(nx[1] / base))))
                break
        if "y" in row or keep_unresolved:
            out.append(row)
    return out


def load_rows(path=FACTS):
    rows = []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            rows.extend(rows_for(QFirm(json.loads(line))))
    return rows


def evaluate(rows):
    res = defaultdict(list)
    for Y in TEST_YEARS:
        cut = f"{Y}-01-01"
        train = [r for r in rows if r["outcome_filed"] < cut and r["g1"] is not None]
        test = [r for r in rows if r["origin"][:4] == str(Y) and r["origin"] < VAULT_FROM and r["g1"] is not None]
        if len(train) < 2000 or not test:
            continue
        X = [[1.0, r["g"], r["g1"], r["lvl"]] for r in train]
        b = ols(X, [r["y"] for r in train])
        rs = {"SRW": [r["y"] for r in train], "RW": [r["y"] - r["lvl"] for r in train], "SRWD": [r["y"] - r["g"] for r in train],
              "OLS": [r["y"] - sum(c * v for c, v in zip(b, x)) for r, x in zip(train, X)]}
        q = {k: (_q(v, .1), _q(v, .9)) for k, v in rs.items()}
        for r in test:
            fc = {"SRW": 0.0, "RW": r["lvl"], "SRWD": r["g"], "OLS": b[0] + b[1] * r["g"] + b[2] * r["g1"] + b[3] * r["lvl"]}
            for m, yh in fc.items():
                res[m].append((Y, r["y"], yh, yh + q[m][0], yh + q[m][1], None))
    return res


def summarise(res, base="SRW"):
    out = {}
    rb = res[base]
    for m, xs in res.items():
        by = defaultdict(lambda: [0.0, 0.0, 0])
        for (Y, y, yh, *_), (_, _, bh, *_) in zip(xs, rb):
            by[Y][0] += abs(y - yh); by[Y][1] += abs(y - bh); by[Y][2] += 1
        yd = [(a - b) / n for _, (a, b, n) in sorted(by.items())]
        n = len(yd)
        mu = fmean(yd)
        sd = (sum((d - mu) ** 2 for d in yd) / (n - 1)) ** 0.5 if n > 1 else 0
        t = mu / (sd / n ** 0.5) if sd else None
        mae, maeb = fmean(abs(y - yh) for _, y, yh, *_ in xs), fmean(abs(y - yh) for _, y, yh, *_ in rb)
        out[m] = {"n": len(xs), "mae": mae, "mase_vs_srw": mae / maeb, "years": n,
                  "years_better": sum(1 for a, b, _ in by.values() if a < b), "t_year": t, "p_one_sided": t_cdf(t, n - 1) if t is not None else None,
                  "coverage80": fmean([1.0 if lo <= y <= hi else 0.0 for _, y, _, lo, hi, _ in xs]),
                  "direction_acc": fmean([(y > 0) == (yh > 0) for _, y, yh, *_ in xs if y != 0 and yh != 0]) if m != "SRW" else None}
    return out
