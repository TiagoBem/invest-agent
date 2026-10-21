#!/usr/bin/env python3
"""Studies F2 (quarterly revenue vs seasonal random walk) and SUR (fundamental surprise persistence). --register-only | --run."""
import argparse, gzip, json, subprocess, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.spec import HypothesisSpec as H
from agent.studies import STUDIES_BASE, fundamental_quarterly as FQ, surprise as SU
from scripts.study_fundamental_f1 import holm, fx

F1_ROWS = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")
F2M = {"RW": "level random walk R_{q+1}=R_q", "SRWD": "seasonal RW with drift (last YoY growth)",
       "OLS": "OLS on last two YoY growths + last level change"}
SPECS = [H(f"H-SF2-{m}", 1, "equity", f"Next-quarter revenue (YoY log growth) is forecast better than the seasonal random walk by {d}",
           "quarterly, at each 10-Q/10-K filing", ("US SEC filers, quarterly revenue >= $2.5M",), "forecast at filing date",
           "outcome at next quarterly filing", ("XBRL-era survivorship", "derived Q4 = FY - 9M", "tag changes"), {"note": "accuracy only"},
           ("MASE vs SRW >= 1", "Holm(3) year-clustered one-sided p >= 0.05", "better than SRW in < 9 of 12 years"),
           ("sec_edgar companyfacts bulk 2026-10-20",), "SRW", {"model": [m]}, f"fq_{m}", "strict",
           notes="Origins 2012-2023; >= 2024-01-01 vault") for m, d in F2M.items()]
SUR = {"SUR1-rev": "F1-M3 revenue surprises persist year to year (within-firm rank IC > 0)",
       "SUR1-eps": "F1-M3 EPS surprises persist year to year (within-firm rank IC > 0)",
       "SUR2-rev": "adding last surprise to M3 lowers OOS revenue MAE", "SUR2-eps": "adding last surprise to M3 lowers OOS EPS MAE"}
SPECS += [H(f"H-{k}", 1, "equity", d, "annual, at each 10-K filing", ("US SEC 10-K filers, revenue >= $10M",), "at filing date",
            "next 10-K", ("survivorship", "M3 misspecification makes persistence mechanical"), {"note": "no prices; no trading"},
            ("Holm(4) one-sided p >= 0.05", "SUR1: mean yearly IC <= 0; SUR2: rel MAE >= 1"), ("F1 rows cache (2026-10-20 bulk)",),
            "M3", {"variant": [k]}, f"sur_{k}", "strict", notes="test years 2013-2023; vault origins >= 2024") for k, d in SUR.items()]
PLAN = {"plan_id": "F2SUR-2026-10-21", "F2": FQ.__doc__.strip(), "SUR": SU.__doc__.strip(), "trials": 7,
        "gates": "F2: MASE<1 AND Holm(3) p<0.05 AND >=9/12 years; SUR: Holm(4) p<0.05 and sign as stated"}


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in SPECS:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **PLAN, "code_version": code})
        print(reg.counts()); return
    res = {"plan": PLAN}
    rows = FQ.load_rows()
    res["F2_data"] = {"rows": len(rows), "firms": len({r["cik"] for r in rows}),
                      "by_origin_year": dict(sorted(Counter(r["origin"][:4] for r in rows).items())),
                      "pit_violations": sum(1 for r in rows if r["outcome_filed"] <= r["origin"])}
    sm = FQ.summarise(FQ.evaluate(rows))
    adj = holm([sm[m]["p_one_sided"] or 1.0 for m in F2M])
    for m, pa in zip(F2M, adj):
        s = sm[m]; s["p_holm"] = pa
        s["passes"] = s["mase_vs_srw"] < 1 and pa < 0.05 and s["years_better"] >= 9
        reg.record_trial(f"H-SF2-{m}", {"model": m}, s, code)
        reg.record_verdict(f"H-SF2-{m}", "supported_in_development" if s["passes"] else "not_supported", {"mase": s["mase_vs_srw"], "p_holm": pa})
    res["F2"] = sm
    f1 = [json.loads(l) for l in gzip.open(F1_ROWS, "rt")]
    su = {}
    for t in ("rev", "eps"):
        m3 = SU.oos_m3(f1, t)
        su[f"SUR1-{t}"] = SU.sur1(m3); su[f"SUR2-{t}"] = SU.sur2(f1, m3, t)
    adj = holm([su[k]["p_one_sided"] for k in SUR])
    for k, pa in zip(SUR, adj):
        s = su[k]; s["p_holm"] = pa
        s["passes"] = pa < 0.05 and (s["mean_ic"] > 0 if k.startswith("SUR1") else s["rel_mae_m4_vs_m3"] < 1)
        reg.record_trial(f"H-{k}", {"variant": k}, {kk: v for kk, v in s.items() if kk != "by_year"}, code)
        reg.record_verdict(f"H-{k}", "supported_in_development" if s["passes"] else "not_supported", {"p_holm": pa})
    res["SUR"] = su
    out = Path(x.out_dir) / f"study_F2_SUR_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    d = res["F2_data"]
    L = [f"# Studies F2 (quarterly revenue) and SUR (fundamental surprises) — {now[:10]}", "",
         f"Generated {now} (Lisbon), code `{code}`, plan `{PLAN['plan_id']}` registered before the run (7 trials). "
         f"Data: SEC companyfacts bulk 2026-10-20 (as filed). Origins ≥ 2024-01-01 = vault, not evaluated.", "",
         f"## F2 — next-quarter YoY revenue growth vs seasonal random walk (SRW)", "",
         f"{d['rows']} firm-quarters, {d['firms']} firms; PIT violations (outcome filed ≤ origin): {d['pit_violations']}.", "",
         "| model | n | MAE | MASE vs SRW | years better /12 | t (year-clustered) | p Holm | 80% cov | dir. acc | passes |", "|---|---|---|---|---|---|---|---|---|---|"]
    for m in ["SRW", *F2M]:
        s = sm[m]
        L.append(f"| {m} | {s['n']} | {fx(s['mae'])} | {fx(s['mase_vs_srw'], 3)} | {s['years_better']} | {fx(s['t_year'], 2)} | {fx(s.get('p_holm'))} | "
                 f"{fx(s['coverage80'], 3)} | {fx(s['direction_acc'], 3)} | {s.get('passes', '—')} |")
    L += ["", "## SUR — persistence of F1-M3 forecast errors (no prices)", "",
          "| trial | statistic | years | t | p Holm | passes |", "|---|---|---|---|---|---|"]
    for k in SUR:
        s = su[k]
        st = f"mean yearly rank IC {fx(s['mean_ic'], 3)}" if k.startswith("SUR1") else f"rel MAE M4/M3 {fx(s['rel_mae_m4_vs_m3'], 4)} (better {s['years_better']}/{s['years']} yrs, n={s['n']})"
        L.append(f"| {k} | {st} | {s['years']} | {fx(s['t_year'], 2)} | {fx(s['p_holm'])} | {s['passes']} |")
    L += ["", "Caveats: accuracy studies only, no trading and no prices; survivorship of XBRL filers; derived Q4s inherit restatement noise; "
          "a positive SUR1 can be mechanical (M3 omits persistent firm effects), so it is not evidence of a market anomaly without returns."]
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"))


if __name__ == "__main__":
    main()
