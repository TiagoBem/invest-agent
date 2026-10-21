#!/usr/bin/env python3
"""Batch J2b + J6: --register-only | --run."""
import argparse, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_j2b as C, catalogue_jkp as CJ, jkp, data_v2 as V, engine_v2 as E2
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.runner_v3 import Fam, run_family
from agent.studies import STUDIES_BASE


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
        for s in C.J2B + C.J6:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN_J2B["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN_J2B, "code_version": code})
        print(reg.counts()); return
    S = jkp.load()
    keys = sorted({f"{r}:{t}" for r in CJ.REGIONS for t in jkp.THEMES})
    pb, ps = jkp.panel(S, keys), jkp.panel(S, keys, stress=True)
    end = pb["months"].index("2024-01")
    pb, ps = V.seal(pb, end), V.seal(ps, end)
    start = pb["months"].index("1989-01")
    E2.STATS.update(checks=0, violations=0)
    res = {"plan": C.PLAN_J2B, "families": {}}
    for n, sp in (("J2b", C.J2B), ("J6", C.J6)):
        res["families"][n] = run_family(reg, Fam(n, pb, ps, keys, start, 20, 40), sp, code)
    res["pit"] = dict(E2.STATS)
    for fr in res["families"].values():
        for u in fr["units"]:
            u.pop("_net")
    out = Path(x.out_dir) / f"hypothesis_batch_J2b_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Batch J2b + J6 — JKP follow-ups ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. **J2b is post-hoc-motivated by the J1 caveat** "
         "(benchmark now = EW of the 11 low-cost themes). J6 = volatility-managed momentum vs static momentum. Same data, costs and seal as J1; holdout untouched.",
         f"PIT assertions: {res['pit']['checks']} checks, {res['pit']['violations']} violations.", ""]
    for n, fr in res["families"].items():
        L += [f"## {n}: {fr['n_trials']} trials; White RC p={f3(fr['white_rc']['p_value'])}, SPA p_c={f3(fr['hansen_spa']['p_c'])}", "",
              "| hypothesis | params | WF active ann (CI90) | stress | IR | DSR | RW p | pre/post-2005 | eligible |", "|---|---|---|---|---|---|---|---|---|"]
        for u in fr["units"]:
            ci = u["wf_active_ci90"]
            L.append(f"| {u['hid']} | {json.dumps({k: v for k, v in u['params'].items() if k != 'assets'})} | {pct(u['wf_active_ann'])} ({pct(ci[0])}, {pct(ci[1])}) | "
                     f"{pct(u['wf_stress_active_ann'])} | {f3(u['wf_ir'])} | {f3(u['dsr'])} | {f3(u['rw_p'])} | {pct(u['pre2005_ann'])} / {pct(u['post2005_ann'])} | {'**yes**' if u['eligible'] else 'no'} |")
        L.append("")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"), reg.counts(), res["pit"])


if __name__ == "__main__":
    main()
