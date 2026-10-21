#!/usr/bin/env python3
"""Batch J1 (JKP factor research): --register-only | --run [--registry --out-dir]."""
import argparse, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_jkp as C, jkp, data_v2 as V, engine_v2 as E2
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.runner_v3 import Fam, run_family
from agent.hypotheses import decision as DE
from agent.studies import STUDIES_BASE

SEAL = "2024-01"


def pct(x): return "n/a" if x is None else f"{100*x:+.2f}%"
def f3(x): return "n/a" if x is None else f"{x:.3f}"


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    specs = C.STATIC + C.TIMING + C.COUNTRY
    if x.register_only:
        for s in specs:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN_J1["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN_J1, "code_version": code})
        print(reg.counts()); return
    S = jkp.load()
    keys = sorted({k for s in specs for g in s.grid() for v in g.values() for k in (v if isinstance(v, list) else [v]) if isinstance(k, str) and ":" in k}
                  | {f"{r}:{t}" for r in C.REGIONS for t in jkp.THEMES})
    pb, ps = jkp.panel(S, keys), jkp.panel(S, keys, stress=True)
    end = pb["months"].index(SEAL)
    pb, ps = V.seal(pb, end), V.seal(ps, end)
    start = pb["months"].index("1989-01")
    E2.STATS.update(checks=0, violations=0)
    fams = {"static": (Fam("static", pb, ps, keys, start, 20, 40), C.STATIC),
            "timing": (Fam("timing", pb, ps, keys, start, 20, 40), C.TIMING),
            "country": (Fam("country", pb, ps, keys, start, 10, 20, 4, 8), C.COUNTRY)}
    res = {"plan": C.PLAN_J1, "families": {}, "pit": None}
    for n, (f, sp) in fams.items():
        res["families"][n] = run_family(reg, f, sp, code)
    res["pit"] = dict(E2.STATS)
    cands = [{"id": f"{u['hid']} {json.dumps(u['params'])}", "family": n, "net": u["_net"], "bench": [0.0] * len(u["_net"]),
              "mt_pass": list(u["gates"].values())[0], "dsr": u["dsr"], "stress_active_ann": u["wf_stress_active_ann"],
              "holdout_passed": None, "data_quality": 0.8, "cost_bps": 0, "horizon": "monthly", "liquidity": "paper portfolio"}
             for n, fr in res["families"].items() for u in fr["units"]]
    ranked = DE.rank(cands)
    res["decision"] = {"overall": DE.overall(ranked), "top": [{k: e[k] for k in ("id", "decision", "expected_active_ann_ci90", "scenario_12m_active", "failed_gates")} for e in ranked[:8]]}
    for fr in res["families"].values():
        for u in fr["units"]:
            u.pop("_net")
    out = Path(x.out_dir) / f"hypothesis_batch_J1_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Batch J1 — factor research on JKP Global Factor Data ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`. Data: Jensen, Kelly & Pedersen (2023), jkpfactors.com, CC BY-NC 4.0, vintage 2026-10-20 "
         "(`reports/data_vintages/jkp_2026-10-20.json`). Paper long-short portfolios, USD excess returns; theme running costs subtracted "
         "(10/35/50/100 bp/month, stress 2x) + 20 bp per unit of weight change. Panels sealed at 2023-12; holdout 2024-01..2025-12 NOT touched.",
         f"PIT assertions: {res['pit']['checks']} checks, {res['pit']['violations']} violations.", ""]
    for n, fr in res["families"].items():
        L += [f"## {n}: {fr['n_trials']} trials, dev {fr['window'][0]}..{fr['window'][1]}; White RC p={f3(fr['white_rc']['p_value'])}, SPA p_c={f3(fr['hansen_spa']['p_c'])}", "",
              "| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |", "|---|---|---|---|---|---|---|---|---|"]
        for u in sorted(fr["units"], key=lambda u: -u["wf_active_ann"]):
            ci = u["wf_active_ci90"]
            L.append(f"| {u['hid']} | {json.dumps(u['params'])} | {pct(u['wf_active_ann'])} ({pct(ci[0])}, {pct(ci[1])}) | {pct(u['wf_stress_active_ann'])} | "
                     f"{f3(u['wf_ir'])} | {f3(u['dsr'])} | {f3(u['rw_p'])} | {pct(u['pre2005_ann'])} / {pct(u['post2005_ann'])} | {'**yes**' if u['eligible'] else 'no'} |")
        L.append("")
    L += [f"## Decision: **{res['decision']['overall']}**", "", "Holdout never touched, so nothing can become a candidate here; eligible = passed every development gate.", ""]
    for e in res["decision"]["top"]:
        s = e["scenario_12m_active"]
        L.append(f"- {e['id']}: {e['decision']}; 12m scenario p5/p50/p95 {pct(s['p05'])}/{pct(s['p50'])}/{pct(s['p95'])}; failed: {', '.join(e['failed_gates'])}")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"), reg.counts(), res["pit"])


if __name__ == "__main__":
    main()
