#!/usr/bin/env python3
"""Adversarial review of the S2 H-J8 spanning passes (world_ex_us/emerging x value/low_risk). --register-only | --run.

Counted trials (H-J8R, registered before running): the 4 passing cells re-estimated in the INDEPENDENT pre-2005 period
(first JKP month .. 2004-12) with cost-consistent regressors; gate: alpha > 0, Holm(4) two-sided p < 0.05.
Uncounted diagnostics (all on 2005-01..2023-12, holdout months >= 2024-01 dropped):
 D0 cost consistency: S2 used regressors NET of running costs, so a short quality hedge (beta < 0) *earns* its cost
    back inside alpha. Corrected: gross regressors and |beta| x cost subtracted (the hedge must be paid for).
 D1 benchmark choice: alpha vs market + ALL 12 other JKP themes.  D2 subperiods.  D3 stress costs (2x).
 D4 per-country independent cross-section (developed ex-US countries individually).  D5 trial-count haircut over all
    registered JKP trials (Bonferroni).  Look-ahead: JKP returns are realised returns of portfolios formed on lagged data;
    regression is contemporaneous attribution, not a forecast — no timing look-ahead, but factor DEFINITIONS are ex post."""
import argparse, json, math, subprocess, sys
from datetime import datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.cot.research import nw_t
from agent.hypotheses import jkp
from agent.hypotheses.catalogue_s2 import DEV_EX_US
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.spec import HypothesisSpec as H
from agent.studies import STUDIES_BASE
from agent.studies.fundamental_forecast import ols

CELLS = [("world_ex_us", "value"), ("world_ex_us", "low_risk"), ("emerging", "value"), ("emerging", "low_risk")]
SPEC = H("H-J8R", 1, "equity", "S2 J8 spanning passes replicate in the independent pre-2005 period with cost-consistent regressors",
         "monthly", ("JKP regions world_ex_us, emerging",), "month-end", "next month", ("factor definitions chosen ex post",),
         {"note": "paper long-short"}, ("alpha <= 0 or Holm(4) p >= 0.05",), ("JKP 2026-10-20 CC BY-NC 4.0",), "quality+mkt",
         {"cell": [f"{r}:{t}" for r, t in CELLS]}, "jkp_span_r", "strict", notes="window first..2004-12; red team of S2")
PLAN = {"plan_id": "RT-S2-2026-10-21", "doc": __doc__.strip(), "trials": 4}


def span(P, y, X, lo, hi, costs=None):
    ms = P["months"]
    idx = [i for i in range(len(ms)) if lo <= ms[i] <= hi and y[i] is not None and all(x[i] is not None for x in X)]
    b = ols([[1.0] + [x[i] for x in X] for i in idx], [y[i] for i in idx])
    resid = [y[i] - sum(bb * x[i] for bb, x in zip(b[1:], X)) for i in idx]
    hedge = sum(abs(bb) * c for bb, c in zip(b[1:], costs)) if costs else 0.0
    r = [z - hedge for z in resid]
    t = nw_t(r, 6)
    return {"alpha_ann": fmean(r) * 12, "nw_t": t, "p": math.erfc(abs(t) / math.sqrt(2)), "months": len(idx), "betas": b[1:], "hedge_cost_ann": hedge * 12}


def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i]); adj = [None] * len(ps); prev = 0
    for r, i in enumerate(o):
        prev = max(prev, min(1, (len(ps) - r) * ps[i])); adj[i] = prev
    return adj


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        reg.register(SPEC)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **PLAN, "code_version": code})
        print(reg.counts()); return
    S = jkp.load()
    keys = [k for k in S if k.split(":")[0] in ("world_ex_us", "emerging", *DEV_EX_US)]
    out = {}
    for stress in (False, True):
        P = jkp.panel(S, keys, first="1986-01", stress=stress)
        n = P["months"].index("2024-01")
        P = {"months": P["months"][:n], "ret": {k: v[:n] for k, v in P["ret"].items()}, "gross": {k: v[:n] for k, v in P["gross"].items()}}
        c = lambda t: jkp.THEME_COST_BP.get(t, 0.0) * (2 if stress else 1) / 1e4  # noqa: E731
        tag = "stress" if stress else "base"
        for r, t in CELLS:
            y = P["ret"][f"{r}:{t}"]
            G = lambda th: P["gross"][f"{r}:{th}"]  # noqa: E731
            d = out.setdefault(f"{r}:{t}", {})
            if not stress:
                d["S2_as_run_net_regressors"] = span(P, y, [P["ret"][f"{r}:quality"], P["ret"][f"{r}:mkt"]], "2005-01", "2023-12")
                d["D0_cost_consistent"] = span(P, y, [G("quality"), G("mkt")], "2005-01", "2023-12", [c("quality"), 0.0])
                d["J8R_pre2005"] = span(P, y, [G("quality"), G("mkt")], "1900-01", "2004-12", [c("quality"), 0.0])
                oth = [th for th in jkp.THEMES if th != t]
                d["D1_all_themes"] = span(P, y, [G(th) for th in oth] + [G("mkt")], "2005-01", "2023-12", [c(th) for th in oth] + [0.0])
                d["D2_2005_2014H1"] = span(P, y, [G("quality"), G("mkt")], "2005-01", "2014-06", [c("quality"), 0.0])
                d["D2_2014H2_2023"] = span(P, y, [G("quality"), G("mkt")], "2014-07", "2023-12", [c("quality"), 0.0])
                cs = []
                for cc in DEV_EX_US:
                    if f"{cc}:{t}" in P["ret"] and f"{cc}:quality" in P["gross"] and f"{cc}:mkt" in P["gross"]:
                        try:
                            cs.append((cc, span(P, P["ret"][f"{cc}:{t}"], [P["gross"][f"{cc}:quality"], P["gross"][f"{cc}:mkt"]], "2005-01", "2023-12", [c("quality"), 0.0])))
                        except Exception:
                            pass
                d["D4_countries"] = {"n": len(cs), "alpha_pos": sum(z["alpha_ann"] > 0 for _, z in cs), "t_gt_2": sum(z["nw_t"] > 2 for _, z in cs),
                                     "median_alpha_ann": sorted(z["alpha_ann"] for _, z in cs)[len(cs) // 2] if cs else None}
            else:
                d["D3_stress_2x"] = span(P, y, [G("quality"), G("mkt")], "2005-01", "2023-12", [c("quality"), 0.0])
    ntr = sum(1 for e in reg.entries() if e["record_type"] == "trial" and str(e.get("hypothesis_id", "")).startswith("H-J"))
    adj = holm([out[f"{r}:{t}"]["J8R_pre2005"]["p"] for r, t in CELLS])
    for (r, t), pa in zip(CELLS, adj):
        d = out[f"{r}:{t}"]; j = d["J8R_pre2005"]; j["p_holm"] = pa; j["passes"] = j["alpha_ann"] > 0 and pa < 0.05
        d["D5_bonferroni_all_jkp_trials"] = {"n_trials": ntr, "p_bonf": min(1, d["D0_cost_consistent"]["p"] * max(ntr, 1))}
        reg.record_trial("H-J8R", {"cell": f"{r}:{t}"}, j, code)
    reg.record_verdict("H-J8R", "supported_in_development" if all(out[f"{r}:{t}"]["J8R_pre2005"]["passes"] for r, t in CELLS) else "not_supported",
                       {"replicated": [k for k in out if out[k]["J8R_pre2005"]["passes"]]})
    p = Path(x.out_dir) / "jkp_redteam_S2_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(out, indent=1))
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    L = [f"# Red team — S2 H-J8 spanning passes ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`, plan `{PLAN['plan_id']}` "
         "(H-J8R, 4 trials) registered before the run. Holdout months ≥ 2024-01 dropped.", "", "```", __doc__.strip(), "```", "",
         "| cell | S2 as run (net regressors) | D0 cost-consistent | H-J8R pre-2005 (Holm p) | D1 vs all themes | D2 05-14H1 / 14H2-23 | D3 stress 2x | D4 countries α>0 / t>2 | D5 Bonferroni p |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k, d in out.items():
        f = lambda z: f"{pc(z['alpha_ann'])} (t {z['nw_t']:.2f})"  # noqa: E731
        j = d["J8R_pre2005"]
        L.append(f"| {k} | {f(d['S2_as_run_net_regressors'])} | {f(d['D0_cost_consistent'])} | {f(j)}, {j['months']}m, p {j['p_holm']:.3f} {'✅' if j['passes'] else '❌'} | "
                 f"{f(d['D1_all_themes'])} | {f(d['D2_2005_2014H1'])} / {f(d['D2_2014H2_2023'])} | {f(d['D3_stress_2x'])} | "
                 f"{d['D4_countries']['alpha_pos']}/{d['D4_countries']['n']} · {d['D4_countries']['t_gt_2']} | {d['D5_bonferroni_all_jkp_trials']['p_bonf']:.3f} |")
    L += ["", f"D5 counts {ntr} registered JKP trials (H-J*). Paper long-short returns; implementable returns are lower (short-side borrow in EM especially)."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p, reg.counts())


if __name__ == "__main__":
    main()
