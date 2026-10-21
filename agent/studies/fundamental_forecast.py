"""Pre-registered fundamental forecasting study on SEC XBRL (batch F1, 20 Oct 2026). Predictors AND outcomes are SEC
as-filed facts, so the test is fully point-in-time without prices.

Forecast origin = filing date F_t of the 10-K that first reports fiscal year t (period end E_t). Everything used at the
origin is 'as known at F_t' (latest filing with filed <= F_t). Outcome = fiscal year t+1 as first reported (F_{t+1}),
compared with year t as restated in that same filing (consistent basis, split-consistent for EPS).

Targets
  rev: y = ln(Rev_{t+1} / Rev_t'), clipped to [-1, 1]
  eps: s = (EPS_{t+1} - EPS_t') / max(|EPS_t'|, 0.10), clipped to [-2, 2]  (diluted EPS)
Models (counted trials) vs the random walk RW (forecast 0 = no change):
  B1 drift: last observed change; B2 cross-sectional median of training targets;
  M1 OLS on last change; M2 M1 + ln size + ROA + accruals ((NI-CFO)/Assets) + loss dummy;
  M3 M2 + net share issuance (ln shares ratio, cover page) + buyback intensity (repurchases/Assets).
Evaluation: origins 2012..2023 by calendar year Y; models fit on pairs whose OUTCOME was filed before Y-01-01
(expanding). Vault: origins >= 2024-01-01 — never evaluated in this batch."""
import gzip
import json
import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean, median

from .sec_bulk import OUT as FACTS, REVENUE

MIN_REV = 10e6
TEST_YEARS = list(range(2012, 2024))
VAULT_FROM = "2024-01-01"


def _d(s):
    return date.fromisoformat(s)


class Firm:
    def __init__(self, rec):
        self.cik, self.name, self.f = rec["cik"], rec["name"], rec["facts"]

    def asof(self, c, end, D, start_gap=None):
        best = None
        for st, e, v, filed, form, accn in self.f.get(c, ()):
            if e == end and filed <= D and (best is None or filed >= best[0]):
                best = (filed, v)
        return None if best is None else best[1]

    def first(self, c, end):
        best = None
        for st, e, v, filed, form, accn in self.f.get(c, ()):
            if e == end and (best is None or filed < best[0]):
                best = (filed, v)
        return best

    def ends(self, c):
        return sorted({e for _, e, *_ in self.f.get(c, ())})

    def shares_asof(self, D):
        best = None
        for _, e, v, filed, *_ in self.f.get("dei:SharesOutstanding", ()):
            if filed <= D and (best is None or filed > best[0]):
                best = (filed, v)
        return None if best is None else best[1]


def _prev_end(ends, e):
    de = _d(e)
    c = [x for x in ends if 350 <= (de - _d(x)).days <= 380]
    return c[-1] if c else None


def _next_end(ends, e):
    de = _d(e)
    c = [x for x in ends if 350 <= (_d(x) - de).days <= 380]
    return c[0] if c else None


def rows_for(firm: Firm):
    """One row per (firm, fiscal year t) with features as of F_t and outcomes as of F_{t+1}."""
    out = []
    tags = [c for c in REVENUE if c in firm.f]
    # features: highest-priority revenue tag reported for t-1 and t (as of F_t); outcome: highest-priority tag reported
    # for t and t+1 in the t+1 filing (tags may differ, e.g. the ASC 606 switch; growth is measured on the F_{t+1} basis)
    ends_all = sorted({e for c in tags for e in firm.ends(c)})
    for e in ends_all:
        tag = next((c for c in tags if e in firm.ends(c) and _prev_end(firm.ends(c), e)), None)
        if not tag:
            continue
        ep = _prev_end(firm.ends(tag), e)
        fr = firm.first(tag, e)
        if not fr:
            continue
        F = fr[0]
        if (_d(F) - _d(e)).days < 15 or (_d(F) - _d(e)).days > 400:
            continue                                                   # not the original annual report
        tag_n, en, nx = None, None, None
        for c in tags:
            en = _next_end(firm.ends(c), e)
            nx = firm.first(c, en) if en else None
            if nx and nx[0] > F and firm.asof(c, e, nx[0]) is not None:
                tag_n = c
                break
        if not tag_n:
            continue
        F1 = nx[0]
        rev_t, rev_p = firm.asof(tag, e, F), firm.asof(tag, ep, F)
        rev_n, rev_t2 = nx[1], firm.asof(tag_n, e, F1)
        if not all(x is not None and x > 0 for x in (rev_t, rev_p, rev_n, rev_t2)) or rev_t < MIN_REV:
            continue
        row = {"cik": firm.cik, "end": e, "origin": F, "outcome_filed": F1, "tag": tag, "tag_next": tag_n,
               "g_t": max(-1, min(1, math.log(rev_t / rev_p))), "ln_size": math.log(rev_t),
               "y_rev": max(-1, min(1, math.log(rev_n / rev_t2)))}
        ni, cfo, at = (firm.asof(c, e, F) for c in ("NetIncomeLoss", "NetCashProvidedByUsedInOperatingActivities", "Assets"))
        if at and at > 0 and ni is not None:
            row["roa"] = max(-1, min(1, ni / at))
            row["loss"] = 1.0 if ni < 0 else 0.0
            row["accruals"] = max(-1, min(1, (ni - cfo) / at)) if cfo is not None else None
            rp = firm.asof("PaymentsForRepurchaseOfCommonStock", e, F)
            row["buyback"] = max(0, min(1, (rp or 0) / at))
        s0, s1 = firm.shares_asof(F), firm.shares_asof((_d(F) - timedelta(days=365)).isoformat())
        row["issuance"] = max(-1, min(1, math.log(s0 / s1))) if s0 and s1 and s0 > 0 and s1 > 0 else None
        eps = "EarningsPerShareDiluted"
        e_t, e_p = firm.asof(eps, e, F), firm.asof(eps, ep, F) if ep else None
        e_n, e_t2 = (firm.first(eps, en) or (None, None))[1], firm.asof(eps, e, F1)
        if None not in (e_t, e_p, e_n, e_t2):
            row["s_t"] = max(-2, min(2, (e_t - e_p) / max(abs(e_p), 0.10)))
            row["y_eps"] = max(-2, min(2, (e_n - e_t2) / max(abs(e_t2), 0.10)))
            row["eps_up"] = 1 if e_n > e_t2 else 0
        out.append(row)
    return out


def load_rows(path=FACTS):
    rows = []
    with gzip.open(path, "rt") as f:
        for line in f:
            rows.extend(rows_for(Firm(json.loads(line))))
    return rows


# ------------------------------------------------------------------ models
FEATS = {"M1": ["last"], "M2": ["last", "ln_size", "roa", "accruals", "loss"],
         "M3": ["last", "ln_size", "roa", "accruals", "loss", "issuance", "buyback"]}


def _x(r, target, feats):
    last = r["g_t"] if target == "rev" else r.get("s_t")
    v = {"last": last, **{k: r.get(k) for k in feats if k != "last"}}
    xs = [v[k] for k in feats]
    return None if any(x is None for x in xs) else [1.0] + xs


def ols(X, y, ridge=1e-6):
    k = len(X[0])
    A = [[sum(x[i] * x[j] for x in X) + (ridge if i == j and i else 0) for j in range(k)] for i in range(k)]
    b = [sum(x[i] * t for x, t in zip(X, y)) for i in range(k)]
    for i in range(k):                                   # Gauss-Jordan
        p = max(range(i, k), key=lambda r: abs(A[r][i]))
        A[i], A[p], b[i], b[p] = A[p], A[i], b[p], b[i]
        piv = A[i][i] or 1e-12
        for j in range(i, k):
            A[i][j] /= piv
        b[i] /= piv
        for r in range(k):
            if r != i and A[r][i]:
                fct = A[r][i]
                for j in range(i, k):
                    A[r][j] -= fct * A[i][j]
                b[r] -= fct * b[i]
    return b


def _q(xs, q):
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(q * (len(s) - 1))))]


def evaluate(rows, target):
    """-> per model: list of (year, y, yhat, lo, hi) on the common test set where every model has a forecast."""
    yk = "y_rev" if target == "rev" else "y_eps"
    lastk = "g_t" if target == "rev" else "s_t"
    res = defaultdict(list)
    for Y in TEST_YEARS:
        cut = f"{Y}-01-01"
        train = [r for r in rows if r["outcome_filed"] < cut and r.get(yk) is not None]
        test = [r for r in rows if r["origin"][:4] == str(Y) and r["origin"] < VAULT_FROM and r.get(yk) is not None]
        if len(train) < 500 or not test:
            continue
        fits = {}
        for m, feats in FEATS.items():
            XY = [(_x(r, target, feats), r[yk]) for r in train]
            XY = [(x, y) for x, y in XY if x is not None]
            beta = ols([x for x, _ in XY], [y for _, y in XY])
            resid = [y - sum(a * b for a, b in zip(beta, x)) for x, y in XY]
            fits[m] = (beta, _q(resid, 0.1), _q(resid, 0.9))
        med = median(r[yk] for r in train)
        rw_res = [r[yk] for r in train]
        dr_res = [r[yk] - r[lastk] for r in train if r.get(lastk) is not None]
        md_res = [r[yk] - med for r in train]
        q = {k: (_q(v, .1), _q(v, .9)) for k, v in (("RW", rw_res), ("B1", dr_res), ("B2", md_res))}
        for r in test:
            xs = {m: _x(r, target, f) for m, f in FEATS.items()}
            if any(v is None for v in xs.values()) or r.get(lastk) is None:
                continue
            y = r[yk]
            fc = {"RW": (0.0, *q["RW"]), "B1": (r[lastk], *q["B1"]), "B2": (med, *q["B2"])}
            for m, (beta, lo, hi) in fits.items():
                fc[m] = (sum(a * b for a, b in zip(beta, xs[m])), lo, hi)
            for m, (yh, lo, hi) in fc.items():
                res[m].append((Y, y, yh, yh + lo, yh + hi, r.get("eps_up")))
    return res


def summarise(res):
    out = {}
    rw = res["RW"]
    for m, xs in res.items():
        ae = [abs(y - yh) for _, y, yh, *_ in xs]
        by = defaultdict(list)
        for (Y, y, yh, *_), (_, _, rwh, *_) in zip(xs, rw):
            by[Y].append(abs(y - yh) - abs(y - rwh))
        yd = [fmean(v) for _, v in sorted(by.items())]
        n = len(yd)
        sd = (sum((d - fmean(yd)) ** 2 for d in yd) / (n - 1)) ** 0.5 if n > 1 else None
        t = fmean(yd) / (sd / n ** 0.5) if sd else None
        p = t_cdf(t, n - 1) if t is not None else None                # one-sided: model better than RW
        cov = fmean([1.0 if lo <= y <= hi else 0.0 for _, y, _, lo, hi, _ in xs])
        sign = [(y > 0) == (yh > 0) for _, y, yh, *_ in xs if y != 0 and yh != 0]
        up = fmean([1.0 if y > 0 else 0.0 for _, y, *_ in xs if y != 0])
        rel_by_year = {}
        for Y in sorted(by):
            idx = [i for i, x in enumerate(xs) if x[0] == Y]
            a = fmean([abs(xs[i][1] - xs[i][2]) for i in idx])
            b = fmean([abs(rw[i][1] - rw[i][2]) for i in idx])
            rel_by_year[Y] = a / b if b else None
        out[m] = {"n": len(xs), "mae": fmean(ae), "rel_mae_vs_rw": fmean(ae) / fmean([abs(y - yh) for _, y, yh, *_ in rw]),
                  "years": n, "years_better_than_rw": sum(1 for v in rel_by_year.values() if v is not None and v < 1),
                  "t_year_clustered": t, "p_one_sided_better": p, "coverage80": cov,
                  "directional_acc": fmean(sign) if sign else None, "always_up_acc": max(up, 1 - up), "rel_mae_by_year": rel_by_year}
    return out


def t_cdf(t, df, n=4000):
    """Student-t CDF by Simpson integration of the density from 0 to |t| (stdlib only)."""
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    f = lambda x: c * (1 + x * x / df) ** (-(df + 1) / 2)
    a, h = abs(t), abs(t) / n
    area = (f(0) + f(a) + sum((4 if i % 2 else 2) * f(i * h) for i in range(1, n))) * h / 3
    return 0.5 + area if t > 0 else 0.5 - area
