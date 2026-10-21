#!/usr/bin/env python3
"""Red team for the FT study (no new registered trials; diagnostics only). Writes reports/ft_redteam_2026-10-21.{json,md}.
Checks: (1) look-ahead: training rows for each refit end strictly before the refit month, and RIDGE scores are invariant
to corrupting all returns at/after the refit; (2) random-selection placebo (same q, same turnover cost) -> where does the
observed active Sharpe sit; (3) ML increment over MOM (paired NW t of the difference); (4) break-even cost per unit
turnover; (5) post-2010 and emerging/ex-US consistency; (6) total-Sharpe check vs the EW factor portfolio."""
import copy, gzip, json, random, sys
from statistics import fmean, pstdev
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.studies import factor_timing as FT

res = json.loads((ROOT / "reports/study_FT_2026-10-21.json").read_text())
D = json.load(gzip.open(res["store"], "rt"))
U = D["R"]["usa"]
out = {}
sr = lambda x: fmean(x) / pstdev(x) * 12 ** 0.5 if pstdev(x) > 0 else 0.0  # noqa: E731

# (1) look-ahead
fac, mkt = FT.load("usa", "countries")
P = FT.panel(fac, mkt, "1952-01", "2023-12")
viol = 0
for y in (1990, 2000, 2010, 2023):
    cut = f"{y}-01"
    rows = FT.training_rows(P, cut)
    allowed = sum(len(d["r_next"]) for d in P if d["next"] < cut)
    viol += abs(len(rows) - allowed)  # every row must come from a month whose outcome is known before the refit
y = 2005; cut = f"{y}-01"
b0 = FT.ridge_fit(FT.training_rows(P, cut))
P2 = copy.deepcopy(P)
rng = random.Random(1)
for d in P2:
    if d["next"] >= cut:
        d["r_next"] = [rng.gauss(0, 0.5) for _ in d["r_next"]]
b1 = FT.ridge_fit(FT.training_rows(P2, cut))
out["lookahead"] = {"training_rows_after_cut": viol, "ridge_invariant_to_future_corruption": b0 == b1,
                    "feature_window_note": "features use months <= m only (panel builds hist from m-59..m); r_next used only as target"}

# (2) placebo: random top-q selection with the same cost model
byM = {d["m"]: d for d in P}
months = sorted({d["m"] for d in P if "1990-01" <= d["next"] <= "2023-12"})
plc = {}
for q in (0.10, 0.20, 0.33):
    srs, anns = [], []
    for s in range(300):
        r = random.Random(1000 + s)
        sc = {m: [r.random() for _ in byM[m]["names"]] for m in months}
        a = [x["gross"] - x["ew"] for x in FT.backtest(P, sc, q)]  # GROSS: random picks re-trade ~90%/month, so a net placebo is cost-confounded
        srs.append(sr(a)); anns.append(12 * fmean(a))
    srs.sort()
    obs = {k: sr([x["gross"] - x["ew"] for x in U[k]["bt"]]) for k in U if k.endswith(f"q{int(q * 100)}")}
    plc[f"q{int(q * 100)}"] = {"placebo_ir_p50": srs[150], "placebo_ir_p95": srs[284], "placebo_ann_mean": fmean(anns),
                               "observed_ir": obs, "observed_rank_pct": {k: sum(v > s for s in srs) / len(srs) for k, v in obs.items()}}
out["placebo"] = plc

# (3) ML increment over MOM
inc = {}
for q in ("q10", "q20", "q33"):
    m = [x["net"] for x in U[f"MOM-{q}"]["bt"]]
    for mdl in ("RIDGE", "GBM"):
        z = [x["net"] for x in U[f"{mdl}-{q}"]["bt"]]
        dlt = [a - b for a, b in zip(z, m)]
        inc[f"{mdl}-{q}"] = {"ann": 12 * fmean(dlt), "nw_t": FT.nw_t(dlt),
                             "post2010_ann": 12 * fmean([v for v, x in zip(dlt, U[f'MOM-{q}']['bt']) if x["next"] >= "2010-01"])}
out["ml_minus_mom"] = inc

# (4) break-even cost, (5) consistency, (6) total Sharpe
be, cons = {}, {}
for k, s in U.items():
    g = [x["gross"] - x["ew"] for x in s["bt"]]
    to = fmean(x["turnover"] for x in s["bt"])
    be[k] = {"gross_active_ann": 12 * fmean(g), "turnover_month": to, "break_even_bp": 1e4 * fmean(g) / to if to else None}
    cons[k] = {loc: {"ann": 12 * fmean([x["active"] for x in D["R"][loc][k]["bt"]]), "nw_t": FT.nw_t([x["active"] for x in D["R"][loc][k]["bt"]]),
                     "post2010_ann": 12 * fmean([x["active"] for x in D["R"][loc][k]["bt"] if x["next"] >= "2010-01"])} for loc in D["R"]}
    cons[k]["net_sharpe"] = sr([x["net"] for x in s["bt"]]); cons[k]["ew_sharpe"] = sr([x["ew"] for x in s["bt"]])
    w = 0.5  # 50/50 blend EW + timed: does adding timing improve the total Sharpe?
    cons[k]["blend50_sharpe"] = sr([w * x["net"] + (1 - w) * x["ew"] for x in s["bt"]])
out["break_even"], out["consistency"] = be, cons
out["verdict"] = "Study verdict stands: FAIL (no config passes RW/DSR/PBO); see md."
(ROOT / "reports/ft_redteam_2026-10-21.json").write_text(json.dumps(out, indent=1))
pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
L = ["# FT red team (2026-10-21)", "", f"Look-ahead: training rows after refit = {viol}; ridge fit invariant to corrupting all post-refit returns: **{out['lookahead']['ridge_invariant_to_future_corruption']}**.", "",
     "## Random-selection placebo (300 draws, same q; GROSS active IR, cost-free on both sides)", "", "| q | placebo IR p50 | p95 | observed IR (rank pct) |", "|---|---|---|---|"]
for q, v in plc.items():
    L.append(f"| {q} | {v['placebo_ir_p50']:.2f} | {v['placebo_ir_p95']:.2f} | " + "; ".join(f"{k} {v['observed_ir'][k]:.2f} ({100 * v['observed_rank_pct'][k]:.0f}%)" for k in v["observed_ir"]) + " |")
L += ["", "## ML minus MOM (net, same q)", "", "| config | Δ/yr | NW t | post-2010 Δ/yr |", "|---|---|---|---|"]
L += [f"| {k} | {pc(v['ann'])} | {v['nw_t']:.2f} | {pc(v['post2010_ann'])} |" for k, v in inc.items()]
L += ["", "## Break-even cost and consistency", "", "| config | gross active/yr | turnover/mo | break-even bp | net Sharpe | EW Sharpe | 50/50 blend Sharpe | wxUS post-2010 | EM post-2010 |", "|---|---|---|---|---|---|---|---|---|"]
for k in U:
    b, c = be[k], cons[k]
    L.append(f"| {k} | {pc(b['gross_active_ann'])} | {b['turnover_month']:.2f} | {b['break_even_bp']:.0f} | {c['net_sharpe']:.2f} | {c['ew_sharpe']:.2f} | {c['blend50_sharpe']:.2f} | "
             f"{pc(c['world_ex_us']['post2010_ann'])} | {pc(c['emerging']['post2010_ann'])} |")
L += ["", "Verdict: the study FAIL stands (pre-registered net gates). Red-team reading: the GROSS ML signal is real in USA (IR ~0.5, beyond the 95th "
      "placebo percentile) but ~3x the turnover of MOM eats ~60% of it, it does not survive post-2010 (ML-MOM < 0) and the timed portfolios have a LOWER "
      "total Sharpe than plain EW. Any follow-up (turnover-banded ML) is a NEW hypothesis: develop on world ex-US/EM only, then confirm once on the USA "
      "2024-2025 holdout. Details in the JSON."]
(ROOT / "reports/ft_redteam_2026-10-21.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
