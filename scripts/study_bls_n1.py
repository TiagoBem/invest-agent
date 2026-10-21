#!/usr/bin/env python3
"""Study N1 — BLS CPI / payroll one-step nowcasts vs random walk. --register-only | --run."""
import argparse, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.spec import HypothesisSpec as H
from agent.studies import STUDIES_BASE, bls_nowcast as N

TRIALS = [("cpi", "CUUR0000SA0", "logdiff", "SN"), ("cpi", "CUUR0000SA0", "logdiff", "MEAN12"), ("cpi", "CUUR0000SA0", "logdiff", "ARS"),
          ("nfp", "CES0000000001", "diff", "MEAN12"), ("nfp", "CES0000000001", "diff", "AR1")]
SPECS = [H(f"H-N1-{t}-{m}", 1, "macro_regime", f"One-step {t} ({s}) forecast by {m} beats the random walk",
           "monthly", (s,), "forecast month k+1 when month k is available", "n/a", ("payroll revisions (latest vintage)" if t == "nfp" else "none (NSA CPI unrevised)",),
           {"note": "no trading"}, ("rel MAE vs RW >= 1", "Holm(5) Diebold-Mariano one-sided p >= 0.05"), (f"bls {s}",), "RW",
           {"model": [m]}, f"n1_{m}", "strict" if t == "cpi" else "assumption", notes="targets 2000-01..2023-12; 2024+ vault")
         for t, s, k, m in TRIALS]
PLAN = {"plan_id": "N1-2026-10-20", "trials": len(TRIALS), "baseline": "random walk (last change)", "gates": "rel MAE<1 AND Holm DM p<0.05",
        "window": "targets 2000-01..2023-12", "vault": "2024+ not evaluated", "use": "descriptive; regime filters in B2 are fixed independently"}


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
        for s in SPECS:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **PLAN, "code_version": code})
        print(reg.counts()); return
    res = {}
    for t, s, k in sorted({(t, s, k) for t, s, k, _ in TRIALS}):
        res[t] = N.summarise(N.evaluate(s, k, [m for tt, _, _, m in TRIALS if tt == t]))
    keys = [(t, m) for t, _, _, m in TRIALS]
    adj = holm([res[t][m]["p_one_sided"] for t, m in keys])
    L = [f"# Study N1 — BLS one-step nowcasts vs random walk ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. CPI-U NSA m/m log change (%, unrevised); "
         "payroll m/m change (thousands, LATEST vintage: accuracy vs final values, not real-time). Targets 2000-01..2023-12.", "",
         "| series | model | n | MAE | rel MAE vs RW | DM t | Holm p | years better | passes |", "|---|---|---|---|---|---|---|---|---|"]
    for (t, m), pa in zip(keys, adj):
        r = res[t][m]; r["p_holm"] = pa; r["passes"] = r["rel_mae_vs_rw"] < 1 and pa < 0.05
        reg.record_trial(f"H-N1-{t}-{m}", {"model": m}, r, code)
        reg.record_verdict(f"H-N1-{t}-{m}", "supported_in_development" if r["passes"] else "not_supported", {"rel_mae": r["rel_mae_vs_rw"], "p_holm": pa})
        L.append(f"| {t} | {m} | {r['n']} | {r['mae']:.4f} | {r['rel_mae_vs_rw']:.3f} | {r['dm_t']:.2f} | {pa:.4f} | {r['years_better']}/{r['years']} | {'**yes**' if r['passes'] else 'no'} |")
    out = Path(x.out_dir) / f"study_N1_bls_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps({"plan": PLAN, "results": res}, indent=1))
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"))


if __name__ == "__main__":
    main()
