#!/usr/bin/env python3
"""Batch 2: FX carry with BLS regime filters. --register-only | --run."""
import argparse, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_b2 as C, data as D1, data_v2 as V, engine_v2 as E2, macro_bls as M
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.runner_v3 import Fam, run_family
from agent.studies import STUDIES_BASE

DEV_END = "2024-10"


def pct(x): return "n/a" if x is None else f"{100*x:+.2f}%"
def f3(x): return "n/a" if x is None else f"{x:.3f}"


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in C.B2:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN_B2["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN_B2, "code_version": code})
        print(reg.counts()); return
    p = V.fx_panel(D1.load_fx(), D1.load_policy(), rate_lag=1)
    p = M.attach(p, M.load())
    p["ret"] = p["rx"]
    p = V.seal(p, p["months"].index(DEV_END))
    fc = C.F_COST
    E2.STATS.update(checks=0, violations=0)
    fam = Fam("fx_b2", p, p, list(D1.FX_CCY), 62, fc["bps_per_unit_turnover"], fc["stress_bps"], fc["hold_bps_month"], fc["stress_hold_bps_month"])
    fr = run_family(reg, fam, C.B2, code)
    res = {"plan": C.PLAN_B2, "family": fr, "pit": dict(E2.STATS)}
    for u in fr["units"]:
        u.pop("_net")
    out = Path(x.out_dir) / f"hypothesis_batch_B2_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Batch 2 — FX carry with BLS macro regime filters ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`. References batch 1-R H-F2R (n=2, rate_lag=1, not re-tuned). Benchmark = unfiltered carry, same costs "
         "(3 bp/turnover + 0.5 bp/month hold; stress 15 + 2). BLS month k usable from the 1st of k+2. Unemployment = latest vintage (revision bias). "
         "Panel sealed at 2024-09; holdout untouched.", f"PIT assertions: {res['pit']['checks']} checks, {res['pit']['violations']} violations.",
         f"White RC p={f3(fr['white_rc']['p_value'])}, SPA p_c={f3(fr['hansen_spa']['p_c'])}, {fr['n_trials']} trials.", "",
         "| hypothesis | full-dev active ann | WF active vs carry (CI90) | stress | IR | DSR | RW p | eligible |", "|---|---|---|---|---|---|---|---|"]
    for u, t in zip(fr["units"], fr["trials"]):
        ci = u["wf_active_ci90"]
        L.append(f"| {u['hid']} | {pct(t['metrics']['active_ann'])} | {pct(u['wf_active_ann'])} ({pct(ci[0])}, {pct(ci[1])}) | {pct(u['wf_stress_active_ann'])} | "
                 f"{f3(u['wf_ir'])} | {f3(u['dsr'])} | {f3(u['rw_p'])} | {'**yes**' if u['eligible'] else 'no'} |")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"), reg.counts(), res["pit"])


if __name__ == "__main__":
    main()
