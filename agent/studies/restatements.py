"""H-RST (pre-registered 21 Oct 2026): firms with a prior 10-K/A carrying annual revenue/EPS facts (restatement proxy)
have larger F1-M3 absolute forecast errors. Amended = at least one 10-K/A accession filed strictly before the origin
(any time since the XBRL era). Errors: OOS F1-M3 (agent/studies/surprise.oos_m3). Test years 2012-2023; per year
mean|e| (amended) - mean|e| (not amended); year-clustered one-sided t (> 0); Holm over rev, eps."""
import gzip, json
from collections import defaultdict
from statistics import fmean

from .fundamental_forecast import t_cdf
from .sec_bulk import OUT as ANNUAL


def amendment_dates():
    out = defaultdict(set)
    with gzip.open(ANNUAL, "rt") as fh:
        for line in fh:
            r = json.loads(line)
            for facts in r["facts"].values():
                for f in facts:
                    if len(f) > 4 and f[4] == "10-K/A":
                        out[r["cik"]].add(f[3])
    return {k: sorted(v) for k, v in out.items()}


def test(m3, amend, years=range(2012, 2024)):
    by = defaultdict(lambda: ([], []))
    for (cik, origin), (Y, y, yh, *_r) in m3.items():
        if Y not in years:
            continue
        a = any(d < origin for d in amend.get(cik, ()))
        by[Y][0 if a else 1].append(abs(y - yh))
    d = [fmean(a) - fmean(b) for Y, (a, b) in sorted(by.items()) if len(a) >= 20 and len(b) >= 20]
    n = len(d); mu = fmean(d); sd = (sum((v - mu) ** 2 for v in d) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5) if sd else (99.0 if mu > 0 else 0.0)
    return {"years": n, "mean_diff": mu, "t_year": t, "p_one_sided": (1 - t_cdf(t, n - 1)) if sd else (0.0 if mu > 0 else 1.0),
            "n_amended": sum(len(a) for a, _ in by.values()), "n_not": sum(len(b) for _, b in by.values()),
            "years_pos": sum(v > 0 for v in d)}
