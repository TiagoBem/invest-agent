#!/usr/bin/env python3
"""Plan FT-2026-10-21: --register-only | --run. Results -> reports/study_FT_2026-10-21.{json,md}; series -> data-cache."""
import argparse, gzip, json, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.backtest.stats import deflated_sharpe
from agent.hypotheses import catalogue_ft as C, pbo
from agent.hypotheses.multiple_testing_v2 import romano_wolf
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, factor_timing as FT

STORE = Path("/workspace/data-cache/derived/ft_series_2026-10-21.json.gz")
LOCS = {"usa": ("countries", "1952-01", "1990-01"), "world_ex_us": ("regions", "1986-01", "2000-01"), "emerging": ("regions", "1986-01", "2000-01")}


def run_location(loc):
    kind, first, oos = LOCS[loc]
    fac, mkt = FT.load(loc, kind)
    P = FT.panel(fac, mkt, first, "2023-12")
    assert all(d["next"] <= "2023-12" for d in P)
    years = range(int(oos[:4]), 2024)
    with ProcessPoolExecutor(6) as ex:
        fits = dict(zip([(m, y) for m in ("RIDGE", "GBM") for y in years],
                        ex.map(FT.fit_year, [(P, y, m) for m in ("RIDGE", "GBM") for y in years])))
    sc = FT.scores(P, oos, "2023-12", fits)
    out = {}
    for m in C.MODELS:
        for q in C.QS:
            bt = FT.backtest(P, sc[m], q)
            st = FT.backtest(P, sc[m], q, switch_bp=2 * FT.SWITCH_BP)
            out[f"{m}-q{int(q * 100)}"] = {"bt": bt, "stress_active": [x["active"] for x in st]}
    mk = {d["next"]: mkt.get(d["next"]) for d in P}
    return out, mk


def stats(series):
    a = [x["active"] for x in series["bt"]]
    n = [x["net"] for x in series["bt"]]
    ew = [x["ew"] for x in series["bt"]]
    months = [x["next"] for x in series["bt"]]
    h1 = [v for v, m in zip(a, months) if m <= "2006-12"]
    h2 = [v for v, m in zip(a, months) if m > "2006-12"]
    sr = lambda x: fmean(x) / pstdev(x) * 12 ** 0.5 if pstdev(x) > 0 else 0.0  # noqa: E731
    return {"n": len(a), "active_ann": 12 * fmean(a), "active_t_nw": FT.nw_t(a), "ir": sr(a), "net_ann": 12 * fmean(n), "net_sharpe": sr(n),
            "ew_ann": 12 * fmean(ew), "ew_sharpe": sr(ew), "turnover": fmean(x["turnover"] for x in series["bt"]),
            "stress_active_ann": 12 * fmean(series["stress_active"]), "half1_active_ann": 12 * fmean(h1) if h1 else None,
            "half2_active_ann": 12 * fmean(h2) if h2 else None, "post2010_active_ann": 12 * fmean([v for v, m in zip(a, months) if m >= "2010-01"])}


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
    R, MK = {}, {}
    for loc in LOCS:
        R[loc], MK[loc] = run_location(loc)
    keys = [f"{m}-q{int(q * 100)}" for m in C.MODELS for q in C.QS]
    us = {k: stats(R["usa"][k]) for k in keys}
    act = [[x["active"] for x in R["usa"][k]["bt"]] for k in keys]
    rw = romano_wolf(act, n_boot=2000, mean_block=6)
    srs = [fmean(s) / pstdev(s) for s in act]
    var_sr = pstdev(srs) ** 2
    T = len(act[0])
    pb = pbo.cscv([[act[j][t] for j in range(len(keys))] for t in range(T)], S=16)
    res = {"generated": now, "code": code, "plan": C.PLAN["plan_id"], "pbo": pb, "configs": {}}
    for j, k in enumerate(keys):
        s = us[k]
        s["rw_p"] = rw[j]["p_adj"]
        s["dsr9"] = deflated_sharpe(act[j], 9, var_sr)["dsr"]
        s["dsr87"] = deflated_sharpe(act[j], 87, var_sr)["dsr"]
        rep = {loc: stats(R[loc][k]) for loc in ("world_ex_us", "emerging")}
        g = {"active>0": s["active_ann"] > 0, "rw<0.05": s["rw_p"] < 0.05, "dsr>0.95": (s["dsr9"] or 0) > 0.95,
             "halves>0": (s["half1_active_ann"] or 0) > 0 and (s["half2_active_ann"] or 0) > 0, "stress>0": s["stress_active_ann"] > 0,
             "pbo<0.5": pb["pbo"] < 0.5, "wxus_rep": rep["world_ex_us"]["active_ann"] > 0 and rep["world_ex_us"]["active_t_nw"] > 1.65}
        res["configs"][k] = {"usa": s, "replication": rep, "gates": g, "passes": all(g.values())}
        hid = f"H-FT-{k}"
        reg.record_trial(hid, {"config": k}, {"usa": s, "replication": rep, "pbo": pb["pbo"]}, code)
        reg.record_verdict(hid, "supported_in_development" if all(g.values()) else "not_supported", {"gates": g})
    # market comparison (USA)
    mk = [MK["usa"][x["next"]] for x in R["usa"]["MOM-q20"]["bt"]]
    res["usa_market"] = {"ann": 12 * fmean(mk), "sharpe": fmean(mk) / pstdev(mk) * 12 ** 0.5}
    STORE.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(STORE, "wt") as f:
        json.dump({"R": R, "MK": MK}, f)
    res["store"] = str(STORE)
    p = Path(x.out_dir) / "study_FT_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(res, indent=1))
    pc = lambda v: "n/a" if v is None else f"{100 * v:+.2f}%"  # noqa: E731
    L = [f"# Study FT — JKP factor timing / selection ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`, plan `{C.PLAN['plan_id']}` "
         "registered before the run (9 trials). USA OOS 1990-01..2023-12; replication world ex-US and emerging 2000-01..2023-12; holdout 2024–2025 untouched. "
         "Returns are JKP long-short paper portfolios (CC BY-NC 4.0); costs 30 bp per unit turnover (stress 60).", "",
         f"PBO (CSCV, S=16, 9 configs, USA active returns): **{pb['pbo']:.3f}** (median logit {pb['logit_median']:+.2f}, OOS-loss prob {pb['prob_oos_loss']:.2f}).",
         f"USA market: {pc(res['usa_market']['ann'])}/yr, Sharpe {res['usa_market']['sharpe']:.2f}.", "",
         "| Config | Active vs EW /yr | NW t | IR | RW p | DSR(9) | DSR(87) | H1 | H2 | stress | post-2010 | net Sharpe (EW) | wxUS active (t) | EM active (t) | pass |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in keys:
        c = res["configs"][k]; s = c["usa"]; w = c["replication"]["world_ex_us"]; e = c["replication"]["emerging"]
        L.append(f"| {k} | {pc(s['active_ann'])} | {s['active_t_nw']:.2f} | {s['ir']:.2f} | {s['rw_p']:.3f} | {s['dsr9']:.2f} | {s['dsr87']:.2f} | "
                 f"{pc(s['half1_active_ann'])} | {pc(s['half2_active_ann'])} | {pc(s['stress_active_ann'])} | {pc(s['post2010_active_ann'])} | "
                 f"{s['net_sharpe']:.2f} ({s['ew_sharpe']:.2f}) | {pc(w['active_ann'])} ({w['active_t_nw']:.2f}) | {pc(e['active_ann'])} ({e['active_t_nw']:.2f}) | {c['passes']} |")
    L += ["", "Gates per config are in the JSON. Red team: `reports/ft_redteam_2026-10-21.md`."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(json.dumps({k: res["configs"][k]["passes"] for k in keys}), pb["pbo"])


if __name__ == "__main__":
    main()
