"""H-NT2 (pre-registered 21 Oct 2026; supersedes blocked H-NT now that the EDGAR full-index is fetched): firms that
filed an NT 10-K / NT 10-Q in the 365 days before an F1 origin have more negative F1-M3 forecast errors (outcome below
forecast) than other firms. Per test year (2012..2023): mean signed error NT - non-NT; year-clustered one-sided t (< 0);
Holm over rev, eps. NT filings dated strictly before the origin only."""
import gzip, json
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean

from .edgar_index import OUT
from .fundamental_forecast import t_cdf


def load():
    out = defaultdict(list)
    with gzip.open(OUT, "rt") as fh:
        for l in fh:
            r = json.loads(l)
            out[r["cik"]].append(r["filed"])
    return {k: sorted(v) for k, v in out.items()}


def nt_before(nt, cik, origin, days=365):
    v = nt.get(cik)
    if not v:
        return False
    lo = (date.fromisoformat(origin) - timedelta(days)).isoformat()
    i = bisect_left(v, lo)
    return i < len(v) and v[i] < origin


def test(m3, nt, years=range(2012, 2024), flag=nt_before):
    by = defaultdict(lambda: ([], []))
    for (cik, o), (Y, y, yh, *_r) in m3.items():
        if Y in years:
            by[Y][0 if flag(nt, cik, o) else 1].append(y - yh)
    d = [fmean(a) - fmean(b) for Y, (a, b) in sorted(by.items()) if len(a) >= 10 and len(b) >= 10]
    n = len(d)
    if n < 3:
        return {"years": n, "mean_diff": None, "t_year": None, "p_one_sided": 1.0}
    mu = fmean(d); sd = (sum((v - mu) ** 2 for v in d) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5) if sd else 0.0
    return {"years": n, "mean_diff": mu, "t_year": t, "p_one_sided": t_cdf(t, n - 1), "years_neg": sum(v < 0 for v in d),
            "n_nt": sum(len(a) for a, _ in by.values()), "n_other": sum(len(b) for _, b in by.values())}
