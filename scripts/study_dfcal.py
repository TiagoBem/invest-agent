#!/usr/bin/env python3
"""Plan DFCAL-2026-10-21: --register-only | --run. Writes reports/study_DFCAL_2026-10-21.{json,md} and a case store outside the repo."""
import argparse, gzip, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.adapters import ecb_fx, treasury as T
from agent.hypotheses import catalogue_dfcal as C
from agent.hypotheses.registry import HypothesisRegistry
from agent.snapshots import SnapshotStore
from agent.studies import STUDIES_BASE, daily_rules_backtest as B

STORE = Path("/workspace/data-cache/derived/dfcal_cases_2026-10-21.json.gz")


def load():
    st = SnapshotStore(STUDIES_BASE)
    e = st.latest_ok("ecb_eurofxref:hist")
    fx = ecb_fx.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"])
    rt, snaps = [], [e["snapshot_id"]]
    for y in range(1990, 2025):
        e = st.latest_ok(f"us_treasury_par_yield:{y}")
        if e:
            snaps.append(e["snapshot_id"])
            rt += [o for o in T.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]) if o.series_id == "UST:PAR:10Yr"]
    return fx, rt, snaps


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
    fx, rt, snaps = load()
    FXC, RC = B.fx_cases(fx, "1999-04-01", "2024-09-30"), B.rates_cases(rt, "1990-01-01", "2024-09-30")
    STORE.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(STORE, "wt") as f:
        json.dump({"fx": FXC, "rates": RC}, f)
    sf, sr = B.summarise_fx(FXC), B.summarise_rates(RC)
    sf["passes"], sr["passes"] = B.pass_fx(sf), B.pass_rates(sr)
    for hid, s in (("H-DFX1-CAL", sf), ("H-DFR1-BRIER", sr)):
        reg.record_trial(hid, {"rule": hid}, {k: v for k, v in s.items() if not k.startswith("by_year")}, code)
        reg.record_verdict(hid, "supported_in_development" if s["passes"] else "not_supported", {"passes": s["passes"]})
    res = {"generated": now, "code": code, "snapshots": snaps, "fx": sf, "rates": sr, "store": str(STORE)}
    p = Path(x.out_dir) / "study_DFCAL_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(res, indent=1))
    pc = lambda v: f"{100 * v:.1f}%"  # noqa: E731
    L = [f"# Study DFCAL — retrospective calibration of the daily rules DF-FX/1 and DF-RATES/1 ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`, plan `{C.PLAN['plan_id']}` registered before the run (2 trials). Real rule functions from "
         "`agent/daily/forecasts.py` (unchanged), one forecast per weekday, routine's cutoff (08:30 Lisbon) and input windows. Evaluation dates ≤ 2024-09-30; "
         "later data untouched. Accuracy only.", "",
         "## DF-FX/1 — EUR/USD 80% interval (30 days)", "",
         f"- n {sf['n']} ({sf['range'][0]}..{sf['range'][1]}); coverage **{pc(sf['coverage_model'])}** (95% CI {pc(sf['coverage_model_ci95'][0])}–{pc(sf['coverage_model_ci95'][1])}); "
         f"range baseline coverage {pc(sf['coverage_baseline'])}",
         f"- relative interval score: model {sf['is_model']:.4f} vs range {sf['is_baseline']:.4f}; diff {sf['is_diff']:+.4f} (95% CI {sf['is_diff_ci95'][0]:+.4f} to {sf['is_diff_ci95'][1]:+.4f}); "
         f"better in {sf['years_better']}/{sf['years']} years; width {pc(sf['width_model'])} vs {pc(sf['width_baseline'])} of spot",
         f"- **passes: {sf['passes']}**", "",
         "## DF-RATES/1 — P(UST 10Y above latest in 30 days)", "",
         f"- n {sr['n']} ({sr['range'][0]}..{sr['range'][1]}); Brier model {sr['brier_model']:.4f} vs coin 0.2500; diff {sr['diff']:+.4f} "
         f"(95% CI {sr['diff_ci95'][0]:+.4f} to {sr['diff_ci95'][1]:+.4f}); better in {sr['years_better']}/{sr['years']} years; mean p {sr['mean_p']:.3f}, hit rate {sr['hit_rate']:.3f}",
         "- reliability: " + "; ".join(f"p {k}: n {v['n']}, mean p {v['mean_p']:.2f}, hit {v['hit']:.2f}" for k, v in sr["reliability"].items() if v["n"]),
         f"- **passes: {sr['passes']}**", "",
         "By-year values are in the JSON. Red team: `reports/dfcal_redteam_2026-10-21.md`."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(json.dumps({"fx_pass": sf["passes"], "rates_pass": sr["passes"]}))


if __name__ == "__main__":
    main()
