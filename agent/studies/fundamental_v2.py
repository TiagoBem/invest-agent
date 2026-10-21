"""Study F1v2 (pre-registered 21 Oct 2026, ~02:00 Lisbon; new ids H-SF1V2-*). The F1 study, its model M3 and its
results are untouched; this is a NEW model version compared against them out of sample.

Point model V2 (revenue only): M3 features + NT flag (NT 10-K/10-Q filed in the 365 days before the origin, H-NT2).
Intervals (revenue and EPS): CONDITIONAL quantiles = 10%/90% quantiles of PAST OUT-OF-SAMPLE residuals of the same
model (outcome filed before Jan 1 of the test year) within cells size-tercile x flag (flag = prior 10-K/A OR NT in 365 d);
a cell with < 200 past residuals falls back to the pooled past-OOS quantiles. Baseline intervals = F1 as published
(in-sample training-residual quantiles of M3). Refit yearly on outcomes filed before Jan 1; test years 2013..2023
(2009..2012 forecasts only seed the past-OOS residual pool); origins >= 2024-01-01 = vault, never evaluated.
NT history starts 2009Q1, so the 365-day window is incomplete for 2009 origins (training only)."""
from collections import defaultdict
from statistics import fmean

from .fundamental_forecast import FEATS, VAULT_FROM, _q, _x, ols, t_cdf
from .interval_flag import iscore
from .nt_filings import nt_before

SEED_YEARS = [2009, 2010, 2011, 2012]
TEST_YEARS = list(range(2013, 2024))
MIN_CELL = 200


def forecasts(rows, target, nt, amend):
    """-> list of dicts per OOS forecast: year, cik, origin, outcome_filed, y, m3, v2, in-sample q (M3), flag, size."""
    yk = "y_rev" if target == "rev" else "y_eps"
    out = []
    for Y in SEED_YEARS + TEST_YEARS:
        cut = f"{Y}-01-01"
        tr = [r for r in rows if r["outcome_filed"] < cut and r.get(yk) is not None]
        te = [r for r in rows if r["origin"][:4] == str(Y) and r["origin"] < VAULT_FROM and r.get(yk) is not None]
        XY = [(_x(r, target, FEATS["M3"]), r) for r in tr]
        XY = [(x, r) for x, r in XY if x is not None]
        if len(XY) < 300:
            continue
        b3 = ols([x for x, _ in XY], [r[yk] for _, r in XY])
        res3 = [r[yk] - sum(a * c for a, c in zip(b3, x)) for x, r in XY]
        q3 = (_q(res3, .1), _q(res3, .9))
        b2 = ols([x + [1.0 if nt_before(nt, r["cik"], r["origin"]) else 0.0] for x, r in XY], [r[yk] for _, r in XY]) if target == "rev" else None
        for r in te:
            x = _x(r, target, FEATS["M3"])
            if x is None:
                continue
            ntf = nt_before(nt, r["cik"], r["origin"])
            m3 = sum(a * c for a, c in zip(b3, x))
            v2 = sum(a * c for a, c in zip(b2, x + [1.0 if ntf else 0.0])) if b2 else m3
            out.append({"Y": Y, "cik": r["cik"], "origin": r["origin"], "of": r["outcome_filed"], "y": r[yk], "m3": m3, "v2": v2, "q3": q3,
                        "flag": ntf or any(d < r["origin"] for d in amend.get(r["cik"], ())), "nt": ntf, "size": r.get("ln_size"),
                        "beta_nt": b2[-1] if b2 else None})
    return out


def _tercile(fc_year, past):
    sz = sorted(p["size"] for p in past if p["size"] is not None)
    c1, c2 = sz[len(sz) // 3], sz[2 * len(sz) // 3]
    return lambda s: -1 if s is None else (0 if s < c1 else 1 if s < c2 else 2)


def intervals(F, key="v2"):
    """Adds lo_c/hi_c (conditional past-OOS quantiles of model `key`) and lo_b/hi_b (F1 in-sample M3 quantiles around M3)."""
    out = []
    for Y in TEST_YEARS:
        cut = f"{Y}-01-01"
        past = [f for f in F if f["of"] < cut]
        cur = [f for f in F if f["Y"] == Y]
        if len(past) < 1000 or not cur:
            continue
        ter = _tercile(Y, past)
        pool = [f["y"] - f[key] for f in past]
        qp = (_q(pool, .1), _q(pool, .9))
        cells = defaultdict(list)
        for f in past:
            cells[(ter(f["size"]), f["flag"])].append(f["y"] - f[key])
        qc = {k: ((_q(v, .1), _q(v, .9)) if len(v) >= MIN_CELL else qp) for k, v in cells.items()}
        for f in cur:
            q = qc.get((ter(f["size"]), f["flag"]), qp)
            out.append(dict(f, lo_c=f[key] + q[0], hi_c=f[key] + q[1], lo_b=f["m3"] + f["q3"][0], hi_b=f["m3"] + f["q3"][1],
                            lo_p=f[key] + qp[0], hi_p=f[key] + qp[1]))
    return out


def _t(d):
    n = len(d); mu = fmean(d); sd = (sum((v - mu) ** 2 for v in d) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5) if sd else 0.0
    return mu, t, t_cdf(t, n - 1) if sd else (0.0 if mu < 0 else 1.0), n


def point(F):
    by = defaultdict(lambda: [0.0, 0.0, 0])
    for f in F:
        if f["Y"] in TEST_YEARS:
            by[f["Y"]][0] += abs(f["y"] - f["v2"]); by[f["Y"]][1] += abs(f["y"] - f["m3"]); by[f["Y"]][2] += 1
    mu, t, p, n = _t([(a - b) / k for a, b, k in by.values()])
    return {"rel_mae_v2_vs_m3": sum(a for a, _, _ in by.values()) / sum(b for _, b, _ in by.values()), "t_year": t, "p_one_sided": p,
            "years": n, "years_better": sum(a < b for a, b, _ in by.values()), "n": sum(k for *_, k in by.values()),
            "rel_mae_m3_vs_rw": sum(b for _, b, _ in by.values()) / sum(abs(f["y"]) for f in F if f["Y"] in TEST_YEARS)}


def calib(I):
    by = defaultdict(list)
    for f in I:
        by[f["Y"]].append(f)
    sc, cov_closer = [], 0
    for Y, fs in sorted(by.items()):
        sc.append(fmean(iscore(f["y"], f["lo_c"], f["hi_c"]) for f in fs) - fmean(iscore(f["y"], f["lo_b"], f["hi_b"]) for f in fs))
        cc = fmean(f["lo_c"] <= f["y"] <= f["hi_c"] for f in fs); cb = fmean(f["lo_b"] <= f["y"] <= f["hi_b"] for f in fs)
        cov_closer += abs(cc - 0.8) < abs(cb - 0.8)
    mu, t, p, n = _t(sc)
    cov = lambda lo, hi, sel=lambda f: True: fmean(f[lo] <= f["y"] <= f[hi] for f in I if sel(f))  # noqa: E731
    return {"score_base": fmean(iscore(f["y"], f["lo_b"], f["hi_b"]) for f in I), "score_cond": fmean(iscore(f["y"], f["lo_c"], f["hi_c"]) for f in I),
            "score_pooled_oos": fmean(iscore(f["y"], f["lo_p"], f["hi_p"]) for f in I), "t_year": t, "p_one_sided": p, "years": n,
            "years_cov_closer": cov_closer, "cov_base": cov("lo_b", "hi_b"), "cov_cond": cov("lo_c", "hi_c"), "cov_pooled_oos": cov("lo_p", "hi_p"),
            "cov_flag_base": cov("lo_b", "hi_b", lambda f: f["flag"]), "cov_flag_cond": cov("lo_c", "hi_c", lambda f: f["flag"]),
            "width_base": fmean(f["hi_b"] - f["lo_b"] for f in I), "width_cond": fmean(f["hi_c"] - f["lo_c"] for f in I), "n": len(I)}
