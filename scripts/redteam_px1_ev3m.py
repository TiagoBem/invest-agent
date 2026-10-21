#!/usr/bin/env python3
"""Red team of H-EV3M (PX1, SUPPORTED-in-dev on 21 Oct 2026). Diagnostics only, development window only (<= 2024-09);
no new registry trials. Pass rule fixed BEFORE running (this file is committed first):
  the result SURVIVES only if, for both q=5 and q=10, net of 25 bps:
   (a) size-adjusted active (benchmark = EW of the same monthly market-cap quintile) has NW t > 2;
   (b) populated-universe active (benchmark = EW of names WITH a buyback field, zeros included) has NW t > 2;
   (c) the permutation placebo (500 random same-size portfolios from the populated universe) gives p < 0.05;
   (d) the CAPM-style alpha vs the EW universe (raw returns) has NW t > 2.
Reported but not gating: per-year means, ex-2020 mean, beta. Prices are price-only (no dividends): buyback firms also
tend to pay dividends, so the omission biases against the hypothesis.
--pit (amendment A1): use agent.studies.px_monthly.corporate_pit (no survival-to-next-10-K condition); same pass rule."""
import json, random, sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.studies import px_monthly as M
from agent.studies.factor_timing import nw_t

BPS = 25


def ols(y, x):
    mx, my = fmean(x), fmean(y)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    a = my - b * mx
    return a, b, [yy - a - b * xx for xx, yy in zip(x, y)]


def main():
    P = M.Panel(last_month="2024-09")
    pit = "--pit" in sys.argv   # amendment A1: survival-free point-in-time signal
    bb = (M.corporate_pit if pit else M.corporate_latest)(P.days, "buyback_to_assets")
    out = {}
    rng = random.Random(20261021)
    for q in (5, 10):
        rows, w_prev, perm_means = [], {}, []
        perm_series = [[] for _ in range(500)]
        for i, d in enumerate(P.days[:-1]):
            pop = {k: v for k, v in bb[d].items() if k in P.elig[d]}
            if len(pop) < 50:
                continue
            n = max(1, len(pop) // q)
            top = sorted(pop, key=lambda k: -pop[k])[:n]
            r = {k: P.next_ret(k, i) for k in P.elig[d]}
            r = {k: x for k, x in r.items() if x is not None}
            mc = {}
            for k in r:
                sh = P.shares.asof(k, d)
                if sh:
                    mc[k] = sh * P.prices[d][P.elig[d][k]]["close"]
            ks = sorted(mc, key=mc.get); bucket = {k: min(4, j * 5 // len(ks)) for j, k in enumerate(ks)}
            bret = defaultdict(list)
            for k in ks:
                bret[bucket[k]].append(r[k])
            tops = [k for k in top if k in r]
            if len(tops) < 5:
                continue
            port = fmean(r[k] for k in tops)
            size_adj = [r[k] - fmean(bret[bucket[k]]) for k in tops if k in bucket]
            popr = [r[k] for k in pop if k in r]
            w = {k: 1 / len(tops) for k in tops}
            to = 0.5 * sum(abs(w.get(k, 0) - w_prev.get(k, 0)) for k in set(w) | set(w_prev)); w_prev = w
            c = BPS / 1e4 * to
            rows.append({"form": d, "port": port - c, "ew": fmean(r.values()), "size_adj": fmean(size_adj) - c if size_adj else None,
                         "pop_adj": port - fmean(popr) - c})
            pk = list(k for k in pop if k in r)
            for s in range(500):
                smp = rng.sample(pk, len(tops))
                perm_series[s].append(fmean(r[k] for k in smp) - fmean(popr))
        act_pop = [x["pop_adj"] for x in rows]
        perm_means = [fmean(s) - BPS / 1e4 * fmean([0.5] * len(s)) * 0 for s in perm_series]  # placebo gross, compared to gross below
        gross_pop = fmean(x["pop_adj"] for x in rows)  # net; conservative vs gross placebo
        p_perm = (1 + sum(1 for m in perm_means if m >= gross_pop)) / (1 + len(perm_means))
        sa = [x["size_adj"] for x in rows if x["size_adj"] is not None]
        a, b, res = ols([x["port"] for x in rows], [x["ew"] for x in rows])
        alpha_t = nw_t([a + e for e in res], 1)
        years = defaultdict(list)
        for x in rows:
            years[x["form"][:4]].append(x["pop_adj"])
        ex2020 = [x["pop_adj"] for x in rows if not x["form"].startswith("2020")]
        chk = {"size_adj_t": nw_t(sa, 1), "pop_adj_t": nw_t(act_pop, 1), "perm_p": p_perm, "alpha_t": alpha_t}
        out[f"q{q}"] = {"months": len(rows), "size_adj_ann": 12 * fmean(sa), **chk, "pop_adj_ann": 12 * gross_pop,
                        "alpha_ann": 12 * a, "beta_vs_ew": b, "perm_mean_ann": 12 * fmean(perm_means),
                        "per_year_pop_adj_ann": {y: 12 * fmean(v) for y, v in sorted(years.items())}, "ex2020_pop_adj_ann": 12 * fmean(ex2020),
                        "survives": chk["size_adj_t"] > 2 and chk["pop_adj_t"] > 2 and chk["perm_p"] < 0.05 and chk["alpha_t"] > 2}
    out["signal"] = "corporate_pit (A1)" if pit else "corporate_events_v1 (survival-conditioned, superseded)"
    (ROOT / ("reports/redteam_PX1A1_EV3M_2026-10-21.json" if pit else "reports/redteam_PX1_EV3M_2026-10-21.json")).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
