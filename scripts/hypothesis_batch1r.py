#!/usr/bin/env python3
"""Batch 1-R: --register-only (specs + plan, before results) | --run."""
import argparse, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_1r as C, data as D1, data_v2 as V, engine_v2 as E2  # noqa
from agent.hypotheses.engine import View
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.runner_v2 import Family, run_family, decide
from agent.studies import STUDIES_BASE

REG = STUDIES_BASE / "hypotheses/registry.jsonl"
DEV_END = "2024-10"            # first holdout month; panels sealed before it


def families():
    b = V.bond_panel(V.load_treasury_all()); b = V.seal(b, b["months"].index(DEV_END))
    fx, pol = D1.load_fx(), D1.load_policy()
    f = {L: V.fx_panel(fx, pol, rate_lag=L) for L in (0, 1, 2)}
    f = {L: V.seal(p, p["months"].index(DEV_END)) for L, p in f.items()}
    rc, fc = C.BATCH1R[0].est_costs, C.F_COST
    mk = lambda p, view=E2.AuditedView: Family("fx", p, list(D1.FX_CCY), lambda a, i: p["rx"][a][i], lambda i: p["eur_cash"][i], False, 62,
                                               "fx_none", fc["bps_per_unit_turnover"], fc["stress_bps"], fc["hold_bps_month"], fc["stress_hold_bps_month"], view)
    rates = Family("rates_duration", b, ["2Yr", "10Yr"], lambda a, i: b["ret"][a][i], lambda i: b["cash"][i], True, 40, "bh_10y",
                   rc["bps_per_unit_turnover"], rc["stress_bps"])
    return rates, mk(f[1]), mk(f[0], View), mk(f[2])


def pct(x): return "n/a" if x is None else f"{100*x:+.2f}%"
def f3(x): return "n/a" if x is None else f"{x:.3f}"


def render(res, now, code):
    L = [f"# Batch 1-R — corrected re-run of batch 1 ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`. References batch 1 (records untouched). Audit: `reports/batch1_audit_2026-10-20.md`.",
         "**Rates results are a rate-movement study on synthetic constant-maturity bonds, not investable returns.** Holdout vault NOT touched.",
         f"PIT assertions: {res['pit']['checks']} checks, {res['pit']['violations']} violations in audited runs.", ""]
    for name, fr in res["families"].items():
        L += [f"## {name}: {fr['n_trials']} counted trials (dev {fr['window'][0]}..{fr['window'][1]}, sealed at {fr['sealed_at']})",
              f"Benchmark ann {pct(fr['bench_dev']['ann_return'])}; White RC p={f3(fr['white_rc']['p_value'])}; SPA p_c={f3(fr['hansen_spa']['p_c'])}", "",
              "| trial | params | ann net | active ann | stress active | RW p |", "|---|---|---|---|---|---|"]
        for t in fr["trials"]:
            m = t["metrics"]
            L.append(f"| {t['hid']} | {json.dumps(t['params'])} | {pct(m['ann_return'])} | {pct(m['active_ann'])} | {pct(m['stress_active_ann'])} | {f3(t['rw']['p_adj'])} |")
        L += ["", "| hypothesis | WF active (CI90) | stress | DSR | RW p | eligible |", "|---|---|---|---|---|---|"]
        for h, r in fr["hypotheses"].items():
            ci = r["wf_active_ann_ci90"]
            L.append(f"| {h} | {pct(r['wf']['active_ann'])} ({pct(ci[0])}, {pct(ci[1])}) | {pct(r['wf_stress_active_ann'])} | {f3(r['dsr'].get('dsr'))} | {f3(r['rw_p_adj_best'])} | {'yes' if r['eligible'] else 'no'} |")
        L.append("")
    L += [f"## Decision: **{res['decision']['overall']}**", ""]
    for e in res["decision"]["ranked"][:5]:
        L.append(f"- {e['id']}: {e['decision']}; active CI90 {pct(e['expected_active_ann_ci90'][0])}…{pct(e['expected_active_ann_ci90'][1])}; failed {', '.join(e['failed_gates'])}")
    return "\n".join(L) + "\n"


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true"); a.add_argument("--registry", default=str(REG)); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in C.BATCH1R + C.SENS:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN_1R["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN_1R, "code_version": code})
        print(reg.counts()); return
    rates, fx, fx0, fx2 = families()
    E2.STATS.update(checks=0, violations=0)
    fr = run_family(reg, rates, [s for s in C.BATCH1R if s.family == "rates_duration"], code)
    sens = {"lag0": run_family(reg, fx0, [C.SENS[0]], code, n_boot=500), "lag2": run_family(reg, fx2, [C.SENS[1]], code, n_boot=500)}
    ff = run_family(reg, fx, [s for s in C.BATCH1R if s.family == "fx"], code, extra_trials=4)
    res = {"families": {"rates_duration": fr, "fx": ff}, "sensitivity_carry_rate_lag": sens,
           "pit": dict(E2.STATS), "decision": decide([fr, ff])}
    for s in sens.values():
        for h in s["hypotheses"].values():
            h.pop("_c", None)
    out = Path(x.out_dir) / f"hypothesis_batch1R_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    md = render(res, now, code)
    md += "\n## Carry sensitivity to the policy-rate lag (H-F2R, n=2/3)\n\n| lag | trial | active ann | WF active | DSR |\n|---|---|---|---|---|\n"
    for lag, s in [("0 (look-ahead-prone)", sens["lag0"]), ("1 (pre-registered)", {"trials": [t for t in ff["trials"] if t["hid"] == "H-F2R"], "hypotheses": {"H-F2R": ff["hypotheses"]["H-F2R"]}}), ("2", sens["lag2"])]:
        h = list(s["hypotheses"].values())[0]
        for t in s["trials"]:
            md += f"| {lag} | {json.dumps(t['params'])} | {pct(t['metrics']['active_ann'])} | {pct(h['wf']['active_ann'])} | {f3(h['dsr'].get('dsr'))} |\n"
    out.with_suffix(".md").write_text(md)
    print(out.with_suffix(".md"), reg.counts(), res["pit"])


if __name__ == "__main__":
    main()
