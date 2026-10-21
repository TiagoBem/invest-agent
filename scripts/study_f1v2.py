#!/usr/bin/env python3
"""Study F1v2 (plan F1V2-2026-10-21). --register-only | --run."""
import argparse, gzip, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_f1v2 as C
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, fundamental_v2 as V, nt_filings as NT, restatements as RS
from scripts.study_fundamental_f1 import holm

F1 = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")


def run_all():
    rows = [json.loads(l) for l in gzip.open(F1, "rt")]
    nt, am = NT.load(), RS.amendment_dates()
    Fr, Fe = V.forecasts(rows, "rev", nt, am), V.forecasts(rows, "eps", nt, am)
    return Fr, Fe, V.intervals(Fr, "v2"), V.intervals(Fe, "v2")


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in C.SPECS:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN, "code_version": code})
        print(reg.counts()); return
    Fr, Fe, Ir, Ie = run_all()
    res = {"H-SF1V2-rev-point": V.point(Fr), "H-SF1V2-rev-int": V.calib(Ir), "H-SF1V2-eps-int": V.calib(Ie)}
    adj = holm([res[k]["p_one_sided"] for k in res])
    for (k, r), pa in zip(res.items(), adj):
        r["p_holm"] = pa
        if k.endswith("point"):
            r["passes"] = r["rel_mae_v2_vs_m3"] < 1 and pa < 0.05 and r["years_better"] >= 8
        else:
            r["passes"] = r["score_cond"] < r["score_base"] and pa < 0.05 and r["years_cov_closer"] >= 8
        reg.record_trial(k, C.SPECS[[s.hypothesis_id for s in C.SPECS].index(k)].param_grid, r, code)
        reg.record_verdict(k, "supported_in_development" if r["passes"] else "not_supported", {"p_holm": pa})
    betas = sorted({(f["Y"], round(f["beta_nt"], 5)) for f in Fr if f["beta_nt"] is not None})
    res["beta_nt_by_year"] = dict(betas)
    p = Path(x.out_dir) / "study_F1v2_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(res, indent=1))
    pc = lambda v: f"{100 * v:.1f}%"  # noqa: E731
    pt, ri, ei = res["H-SF1V2-rev-point"], res["H-SF1V2-rev-int"], res["H-SF1V2-eps-int"]
    L = [f"# Study F1v2 — NT feature + conditional intervals vs untouched F1-M3 ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`, plan `{C.PLAN['plan_id']}` registered before the run (3 trials). Test years 2013–2023 by origin; "
         "vault (origins ≥ 2024) untouched. F1 (H-SF1-*) not modified.", "",
         "## Point forecast (revenue growth)", "",
         f"- M3 vs random walk (same test set): relative MAE {pt['rel_mae_m3_vs_rw']:.3f}",
         f"- **V2 (M3 + NT flag) vs M3: relative MAE {pt['rel_mae_v2_vs_m3']:.4f}**, better in {pt['years_better']}/{pt['years']} years, "
         f"t {pt['t_year']:.2f}, Holm p {pt['p_holm']:.4f} → passes: {pt['passes']} (n {pt['n']})",
         "- β(NT) per refit: " + ", ".join(f"{y}: {b:+.3f}" for y, b in res["beta_nt_by_year"].items()), "",
         "## 80% intervals (interval score α = 0.2, lower is better)", "",
         "| target | F1 in-sample quantiles: score / cov / width | pooled past-OOS (diagnostic): score / cov | conditional (V2): score / cov / width | flagged cov: base → cond | years cov closer | t | Holm p | passes |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k, r in (("revenue", ri), ("EPS", ei)):
        L.append(f"| {k} | {r['score_base']:.4f} / {pc(r['cov_base'])} / {r['width_base']:.3f} | {r['score_pooled_oos']:.4f} / {pc(r['cov_pooled_oos'])} | "
                 f"{r['score_cond']:.4f} / {pc(r['cov_cond'])} / {r['width_cond']:.3f} | {pc(r['cov_flag_base'])} → {pc(r['cov_flag_cond'])} | "
                 f"{r['years_cov_closer']}/{r['years']} | {r['t_year']:.2f} | {r['p_holm']:.4f} | {r['passes']} |")
    L += ["", "Caveats: accuracy only (no prices, no trading); flags are partly firm types (H-RST/H-NT2 red teams); revenue intervals of V2 are centred on V2, "
          "baseline intervals on M3, so the revenue interval comparison mixes the point and the interval change."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p.with_suffix(".md"), reg.counts())


if __name__ == "__main__":
    main()
