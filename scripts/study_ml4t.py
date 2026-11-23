#!/usr/bin/env python3
"""Run plan ML4T-2026-11-22 (D-173) on the development window only. Pre-registration: commit 01927ff (registry
records 654-666) before any result. Results -> reports/study_ML4T_2026-11-22.{json,md}; every trial -> registry;
verdicts recorded (negative ones included); survivors (if any) -> studies/factor_channels/ml4t_2026-11-22.json as
SHADOW candidates only. The locked holdout (2024-10..2026-09) is never loaded."""
import json, subprocess, sys
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.backtest.stats import deflated_sharpe
from agent.hypotheses import catalogue_ml4t as C, pbo
from agent.hypotheses.multiple_testing_v2 import romano_wolf
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, px_monthly as M, ml4t_factors as F

SIG = {"H-ML4T-VOL": "vol", "H-ML4T-AMIHUD": "amihud", "H-ML4T-VSHOCK": "vshock", "H-ML4T-52WH": "52wh", "H-ML4T-ACCR": "accruals",
       "H-ML4T-EY": "ey", "H-ML4T-AG": "asset_growth", "H-ML4T-GP": "gross_prof", "H-ML4T-A101": "a101", "H-ML4T-A33": "a33",
       "H-ML4T-A12": "a12", "H-ML4T-A41": "a41"}
OUT_JSON = ROOT / "reports/study_ML4T_2026-11-22.json"
OUT_MD = ROOT / "reports/study_ML4T_2026-11-22.md"
CAND = STUDIES_BASE / "factor_channels/ml4t_2026-11-22.json"


def signals(P):
    s = {"vol": F.vol12(P), "amihud": F.amihud3(P), "vshock": F.vshock6(P), "52wh": F.high52(P), "a101": F.alpha101(P),
         "a33": F.alpha33(P), "a12": F.alpha12(P), "a41": F.alpha41(P)}
    s.update(F.fundamental_signals(P, F.fundamental_rows()))
    return s


def gate(r, rw_p, dsr, pl, wf, br):
    b, c50, dl, lg = r["base"], r["stress_cost_50bps"], r["stress_delist_m30"], r["legs"]["active_vs_ew"]
    g = {"G1_net_t": b.get("mean_m", 0) > 0 and (b.get("nw_t") or 0) > 2, "G2_romano_wolf": rw_p < 0.05,
         "G3_dsr": (dsr.get("dsr") or 0) >= 0.95, "G4_halves": (b.get("half1_mean_m") or 0) > 0 and (b.get("half2_mean_m") or 0) > 0,
         "G5_stress": (c50.get("nw_t") or 0) > 2 and (dl.get("nw_t") or 0) > 2, "G6_long_vs_ew": (lg.get("ann_mean") or 0) > 0,
         "G7_placebo": pl.get("p") is not None and pl["p"] < 0.05, "G8_walk_forward": (wf.get("nw_t") or 0) > 1.645,
         "G9_oos_bss": (br.get("bss_vs_clim") or 0) > 0 and (br.get("boot_p_one_sided") or 1) < 0.05}
    return g


def main(record=True):
    P = M.Panel(first="2016-12", last_month="2024-09")
    assert P.days[-1][:7] <= "2024-09"
    S = signals(P)
    res, base = [], []
    for spec in C.SPECS:
        hid, sign = spec.hypothesis_id, C.SIGN[spec.hypothesis_id]
        sig = S[SIG[hid]]
        for q in C.GRID["quantile"]:
            s0, sd = M.spread_portfolio(P, sig, q, sign), M.spread_portfolio(P, sig, q, sign, -0.30)
            b = M.net(s0, 25)
            res.append({"hypothesis_id": hid, "config": {"quantile": q}, "_series": b, "base": M.stats(b, 1),
                        "stress_cost_50bps": M.stats(M.net(s0, 50), 1), "stress_delist_m30": M.stats(M.net(sd, 25), 1),
                        "gross": M.stats([{**x, "active": x["gross"]} for x in s0], 1),
                        "legs": F.leg_summary(F.long_vs_ew(P, sig, q, sign)),
                        "placebo": F.placebo(P, sig, q, b)})
            base.append({x["next"]: x["active"] for x in b})
    assert len(res) == C.N_TRIALS
    months = sorted(set().union(*[set(s) for s in base]))
    mat = [[s.get(m, 0.0) for m in months] for s in base]
    rw = romano_wolf(mat, n_boot=2000, mean_block=6)
    pb = pbo.cscv([[mat[j][t] for j in range(len(mat))] for t in range(len(months))], S=8)
    srs = [fmean(r) / pstdev(r) if pstdev(r) > 0 else 0 for r in mat]
    var_sr = pstdev(srs) ** 2
    brier, wf = {}, {}
    for spec in C.SPECS:
        hid = spec.hypothesis_id
        brier[hid] = F.brier_oos(P, S[SIG[hid]], C.SIGN[hid])
        wf[hid] = F.walk_forward_select({r["config"]["quantile"]: r["_series"] for r in res if r["hypothesis_id"] == hid})
    for r, w, row in zip(res, rw, mat):
        hid = r["hypothesis_id"]
        own = [x["active"] for x in r["_series"]]
        r["romano_wolf"] = w
        r["dsr"] = deflated_sharpe(own, n_trials=C.PLAN["dsr_n_trials"], var_trial_sr_pp=var_sr)
        r["walk_forward"], r["brier_oos"] = wf[hid], brier[hid]
        r["gates"] = gate(r, w["p_adj"], r["dsr"], r["placebo"], wf[hid], brier[hid])
        r["verdict_dev"] = "SUPPORTED-in-dev" if all(r["gates"].values()) else "NOT SUPPORTED"
    series = {f'{r["hypothesis_id"]}|q{r["config"]["quantile"]}': [[x["next"], x["active"]] for x in r["_series"]] for r in res}
    for r in res:
        r.pop("_series")
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = {"generated": datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds"), "plan": C.PLAN["plan_id"], "code": code,
           "panel": {"month_ends": len(P.days), "first": P.days[0], "last": P.days[-1], **dict(P.stats)},
           "dsr_n_trials": C.PLAN["dsr_n_trials"], "var_trial_sr_pp": var_sr, "pbo": pb, "trials": res,
           "survivors": [f'{r["hypothesis_id"]} q{r["config"]["quantile"]}' for r in res if r["verdict_dev"] == "SUPPORTED-in-dev"]}
    OUT_JSON.write_text(json.dumps(out, indent=1, default=str))
    (ROOT / "reports/study_ML4T_2026-11-22_series.json").write_text(json.dumps(series))
    OUT_MD.write_text(markdown(out))
    write_candidates(out)
    if record:
        reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
        keep = ("base", "stress_cost_50bps", "stress_delist_m30", "legs", "placebo", "romano_wolf", "dsr", "walk_forward",
                "brier_oos", "gates", "verdict_dev")
        for r in res:
            # JSON round-trip first: the hash chain hashes the in-memory dict, so non-string keys would break it on reload
            reg.record_trial(r["hypothesis_id"], r["config"], json.loads(json.dumps({k: r[k] for k in keep})), code)
        for spec in C.SPECS:
            hid = spec.hypothesis_id
            vs = [r for r in res if r["hypothesis_id"] == hid]
            ok = any(r["verdict_dev"] == "SUPPORTED-in-dev" for r in vs)
            reg.record_verdict(hid, "SUPPORTED-in-dev" if ok else "NOT SUPPORTED",
                               {"plan": C.PLAN["plan_id"], "pbo": pb.get("pbo"), "configs": [r["config"] for r in vs],
                                "failed_gates": sorted({g for r in vs for g, v in r["gates"].items() if not v}),
                                "shadow_candidate": ok, "holdout": "not touched"})
    return out


def write_candidates(out):
    CAND.parent.mkdir(parents=True, exist_ok=True)
    cands = [{"hypothesis_id": r["hypothesis_id"], "config": r["config"], "status": "shadow_candidate",
              "gates": r["gates"], "bss_vs_clim": r["brier_oos"].get("bss_vs_clim"), "net_spread_ann": r["base"].get("ann"),
              "note": "eligible as a flagged SHADOW channel only; never traded; owner decision required; holdout untouched"}
             for r in out["trials"] if r["verdict_dev"] == "SUPPORTED-in-dev"]
    CAND.write_text(json.dumps({"plan": out["plan"], "generated": out["generated"], "code": out["code"],
                                "rule": "D-173: a factor reaches a hist-sim/live packet only if every pre-registered gate "
                                        "passed, and then only as a labelled shadow channel",
                                "candidates": cands, "n_trials": len(out["trials"])}, indent=1))


def _f(x, fmt="{:+.2%}"):
    return "n/a" if x is None else fmt.format(x)


def markdown(o):
    L = [f"# Study ML4T-2026-11-22: 12 pre-registered factors on the free IEX/SEC panel (D-173)", "",
         f"Generated {o['generated']} (Lisbon), code `{o['code']}`. Development window only (formation "
         f"{o['panel']['first']} .. holding months <= {o['panel']['last']}); locked holdout 2024-10..2026-09 not touched.",
         f"Costs 25 bp per unit one-way turnover (stress 50 bp). Romano-Wolf across 24 trials; DSR n_trials = "
         f"{o['dsr_n_trials']}; batch PBO (CSCV S=8) = {_f(o['pbo'].get('pbo'), '{:.2f}')}.", "",
         "| Trial | Net spread /yr | NW t | RW p | DSR | Gross /yr | Long net − EW /yr | Long − SPY /yr | Placebo p | WF t | OOS BSS | Failed gates | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in o["trials"]:
        b, lg = r["base"], r["legs"]
        fails = ", ".join(k.split("_")[0] for k, v in r["gates"].items() if not v) or "—"
        L.append(f"| {r['hypothesis_id']} q{r['config']['quantile']} | {_f(b.get('ann'))} | {_f(b.get('nw_t'), '{:+.2f}')} | "
                 f"{_f(r['romano_wolf']['p_adj'], '{:.3f}')} | {_f(r['dsr'].get('dsr'), '{:.2f}')} | {_f(r['gross'].get('ann'))} | "
                 f"{_f(lg['active_vs_ew'].get('ann_mean'))} | {_f(lg.get('long_minus_spy_ann'))} | {_f(r['placebo'].get('p'), '{:.3f}')} | "
                 f"{_f(r['walk_forward'].get('nw_t'), '{:+.2f}')} | {_f(r['brier_oos'].get('bss_vs_clim'), '{:+.4f}')} | {fails} | {r['verdict_dev']} |")
    t0 = o["trials"][0]["legs"]
    L += ["", f"Benchmarks over the same months (first trial's window): EW universe {_f(t0['ew_universe'].get('ann_mean'))}/yr "
          f"(Sharpe {_f(t0['ew_universe'].get('sharpe_ann'), '{:.2f}')}), SPY buy-and-hold {_f(t0['spy_buy_hold'].get('ann_mean'))}/yr "
          f"(Sharpe {_f(t0['spy_buy_hold'].get('sharpe_ann'), '{:.2f}')}); random-walk benchmarks = permutation placebo (returns) and "
          "climatology / 0.5 coin (Brier).", "",
          f"Survivors (shadow candidates): {', '.join(o['survivors']) or 'none'}.", ""]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    o = main(record="--no-record" not in sys.argv)
    print(json.dumps(o["panel"]), "PBO", o["pbo"].get("pbo"), "survivors", o["survivors"])
