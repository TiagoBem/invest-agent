#!/usr/bin/env python3
"""Red-team addendum (written AFTER reading the S2 red-team and F2 results; uncounted diagnostics, disclosed as post hoc).
 A1 J8 D1 without hedge costs (gross attribution) — D1 as run subtracted |beta| x cost for 13 hedges incl. reversal
    (100 bp/month), which mechanically drives alpha to large negative values; this shows the attribution alone.
 A2 D0 sign correction: net regressors subtract the hedge cost for NEGATIVE betas (correct) and credit it for positive betas.
 A3 F2: OLS vs the stronger baseline SRWD (seasonal RW with drift), per year; and excluding 2020-2021 origins (COVID).
 A4 F2: excluding fiscal-Q4 origins whose value was derived from FY - 9M."""
import json, subprocess, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import jkp
from agent.studies import fundamental_quarterly as FQ
from agent.studies.fundamental_forecast import t_cdf
from scripts.jkp_redteam_s2 import CELLS, span


def yearly(res, a, b, keep=lambda Y: True):
    by = defaultdict(lambda: [0.0, 0.0, 0])
    for (Y, y, ya, *_), (_, _, yb, *_) in zip(res[a], res[b]):
        if keep(Y):
            by[Y][0] += abs(y - ya); by[Y][1] += abs(y - yb); by[Y][2] += 1
    d = [(x - z) / n for x, z, n in by.values()]
    n = len(d); mu = fmean(d); sd = (sum((v - mu) ** 2 for v in d) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5)
    return {"rel_mae": sum(x for x, _, _ in by.values()) / sum(z for _, z, _ in by.values()), "years_better": sum(x < z for x, z, _ in by.values()),
            "years": n, "t": t, "p_one_sided": t_cdf(t, n - 1)}


def main():
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    S = jkp.load()
    P = jkp.panel(S, [k for k in S if k.split(":")[0] in ("world_ex_us", "emerging")], first="1986-01")
    n = P["months"].index("2024-01")
    P = {"months": P["months"][:n], "ret": {k: v[:n] for k, v in P["ret"].items()}, "gross": {k: v[:n] for k, v in P["gross"].items()}}
    a1 = {}
    for r, t in CELLS:
        oth = [th for th in jkp.THEMES if th != t]
        a1[f"{r}:{t}"] = span(P, P["ret"][f"{r}:{t}"], [P["gross"][f"{r}:{th}"] for th in oth] + [P["gross"][f"{r}:mkt"]], "2005-01", "2023-12")
    rows = FQ.load_rows()
    derived = set()
    import gzip
    with gzip.open(FQ.FACTS, "rt") as fh:
        for line in fh:
            rec = json.loads(line)
            for tag, fx in rec["facts"].items():
                qe = {e for _, e, *_ in fx["q"]}
                derived |= {(rec["cik"], tag, e) for _, e, *_ in fx["a"] if e not in qe}
    res = FQ.evaluate(rows)
    rows_nd = [r for r in rows if (r["cik"], r["tag"], r["end"]) not in derived]
    res_nd = FQ.evaluate(rows_nd)
    a3 = {"OLS_vs_SRWD": yearly(res, "OLS", "SRWD"), "OLS_vs_SRWD_ex2020_21": yearly(res, "OLS", "SRWD", lambda Y: Y not in (2020, 2021)),
          "RW_vs_SRW_ex2020_21": yearly(res, "RW", "SRW", lambda Y: Y not in (2020, 2021))}
    a4 = {"rows_excluded": len(rows) - len(rows_nd), **{m: yearly(res_nd, m, "SRW") for m in ("RW", "SRWD", "OLS")}, "OLS_vs_SRWD": yearly(res_nd, "OLS", "SRWD")}
    out = {"A1": a1, "A3": a3, "A4": a4}
    p = ROOT / "reports/redteam_addendum_S2_F2_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(out, indent=1))
    L = [f"# Red-team addendum — S2 J8 and F2 ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. **Post hoc, uncounted diagnostics**, written after "
         "reading the S2 red-team and F2 results; they can only weaken, not promote, a result.", "", "```", __doc__.strip(), "```", "",
         "## A1 — J8 alpha vs market + all 12 other themes, no hedge costs (gross attribution)", "", "| cell | alpha/yr | NW t | months |", "|---|---|---|---|"]
    for k, z in a1.items():
        L.append(f"| {k} | {100 * z['alpha_ann']:+.2f}% | {z['nw_t']:.2f} | {z['months']} |")
    L += ["", "## A2 — correction to the red-team docstring (D0)", "", "The D0 note said net regressors let a short quality hedge 'earn its cost back'. That sign is wrong: with "
          "beta < 0 the as-run regression already charged the hedge cost (hence identical value rows); the bias runs the other way for positive betas "
          "(low_risk, beta ≈ +0.1), where D0 lowers alpha by ≈ 0.2–0.3 %/yr. Numbers in the red-team table are correct; only the wording was wrong.", "",
          "## A3/A4 — F2 robustness", "", "| comparison | rel MAE | years better | t | p one-sided |", "|---|---|---|---|---|"]
    for k, z in list(a3.items()) + [(f"ex-derived-Q4 {m} vs SRW" if m != "OLS_vs_SRWD" else "ex-derived-Q4 OLS vs SRWD", z) for m, z in a4.items() if m != "rows_excluded"]:
        L.append(f"| {k} | {z['rel_mae']:.3f} | {z['years_better']}/{z['years']} | {z['t']:.2f} | {z['p_one_sided']:.4f} |")
    L += ["", f"A4 excluded {a4['rows_excluded']} firm-quarters whose quarter end exists only as a derived Q4."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p)


if __name__ == "__main__":
    main()
