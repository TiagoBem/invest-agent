#!/usr/bin/env python3
"""Run H-CAL1 and H-NT2 (plan CALNT-2026-10-21). --register-only | --run."""
import argparse, gzip, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_cal as C
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, fundamental_quarterly as FQ, interval_flag as IF, nt_filings as NT, restatements as RS, surprise as SU
from scripts.study_fundamental_f1 import holm

F1 = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--skip-nt", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        reg.register(C.CAL); reg.register(C.NT2)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN, "code_version": code})
        print(reg.counts()); return
    f1 = [json.loads(l) for l in gzip.open(F1, "rt")]
    am = RS.amendment_dates()
    m3 = {t: SU.oos_m3(f1, t) for t in ("rev", "eps")}
    cal = {"F1-rev": IF.score(IF.f1_cases(m3["rev"], am)), "F1-eps": IF.score(IF.f1_cases(m3["eps"], am)),
           "F2-rev": IF.score(IF.f2_cases(FQ.load_rows(), am))}
    adj = holm([cal[k]["p_one_sided"] for k in cal])
    for k, pa in zip(cal, adj):
        c = cal[k]; c["p_holm"] = pa
        c["passes"] = c["score_treat"] < c["score_base"] and pa < 0.05 and c["years_flag_cov_closer"] >= 2 * c["years"] / 3
        reg.record_trial("H-CAL1", {"target": k}, c, code)
    reg.record_verdict("H-CAL1", "supported_in_development" if any(c["passes"] for c in cal.values()) else "not_supported",
                       {k: c["passes"] for k, c in cal.items()})
    res = {"H-CAL1": cal, "code": code}
    if not x.skip_nt:
        nt = NT.load()
        ntr = {t: NT.test(m3[t], nt) for t in ("rev", "eps")}
        adj = holm([ntr[t]["p_one_sided"] for t in ntr])
        for t, pa in zip(ntr, adj):
            r = ntr[t]; r["p_holm"] = pa; r["passes"] = r["mean_diff"] is not None and r["mean_diff"] < 0 and pa < 0.05
            reg.record_trial("H-NT2", {"target": t}, r, code)
        reg.record_verdict("H-NT2", "supported_in_development" if any(r["passes"] for r in ntr.values()) else "not_supported",
                           {t: r["passes"] for t, r in ntr.items()})
        res["H-NT2"] = ntr
        res["nt_filings_total"] = sum(len(v) for v in nt.values())
    p = Path(x.out_dir) / "study_CAL_NT_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(res, indent=1))
    pct = lambda v: "n/a" if v is None else f"{100 * v:.1f}%"  # noqa: E731
    L = [f"# H-CAL1 (10-K/A flag for interval calibration) and H-NT2 (late-filing notices) — {now[:10]}", "",
         f"Generated {now} (Lisbon), code `{code}`, plan `{C.PLAN['plan_id']}` registered before the run (5 trials). Vault (origins ≥ 2024) untouched.", "",
         "## H-CAL1 — pooled vs flag-specific 80% intervals (interval score, lower = better)", "",
         "| target | n (flagged) | score pooled → flagged-specific | t (year) | p Holm | coverage all: pooled / specific | coverage flagged: pooled / specific | flagged cov closer to 80% (years) | passes |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k, c in cal.items():
        L.append(f"| {k} | {c['n']} ({c['n_flag']}) | {c['score_base']:.4f} → {c['score_treat']:.4f} | {c['t_year']:.2f} | {c['p_holm']:.4f} | "
                 f"{pct(c['cov_base'])} / {pct(c['cov_treat'])} | {pct(c['cov_flag_base'])} / {pct(c['cov_flag_treat'])} | {c['years_flag_cov_closer']}/{c['years']} | {c['passes']} |")
    if "H-NT2" in res:
        L += ["", "## H-NT2 — NT 10-K/10-Q in the prior 365 days → signed F1-M3 error", "",
              f"EDGAR full-index master.gz 2009Q1–2023Q4 ({res['nt_filings_total']} NT filings).", "",
              "| target | years | mean error NT − other | years negative | t | p Holm | n NT / other | passes |", "|---|---|---|---|---|---|---|---|"]
        for t, r in res["H-NT2"].items():
            L.append(f"| {t} | {r['years']} | {r['mean_diff']:+.4f} | {r.get('years_neg')}/{r['years']} | {r['t_year']:.2f} | {r['p_holm']:.4f} | {r.get('n_nt')} / {r.get('n_other')} | {r['passes']} |")
    else:
        L += ["", "## H-NT2 — not run in this pass (EDGAR index not complete)"]
    L += ["", "Caveats: accuracy statements only; flags are firm types (see the H-RST red team); F2 intervals use in-sample training residuals, F1 "
          "intervals use past out-of-sample residuals; firms that stop filing have no outcome (survivorship toward zero errors for NT firms)."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p.with_suffix(".md"), reg.counts())


if __name__ == "__main__":
    main()
