#!/usr/bin/env python3
"""Batch COTEQ (H-COTEQ1..6) — --register-only | --run. Plan: agent/hypotheses/catalogue_coteq.py PLAN."""
import argparse, itertools, json, math, subprocess, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.backtest.stats import deflated_sharpe
from agent.cot import equity as E
from agent.cot.research import alpha_t, nw_t, spearman
from agent.hypotheses import catalogue_coteq as C, jkp, metrics as MX, multiple_testing_v2 as MT
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE
from agent.studies.fundamental_forecast import ols, t_cdf

TRAIN, BLOCK, EMB = 60, 12, 1


def grid(h):
    ks = list(h.param_grid)
    return [dict(zip(ks, v)) for v in itertools.product(*[h.param_grid[k] for k in ks])]


def sharpe(x):
    s = pstdev(x) if len(x) > 1 else 0
    return fmean(x) / s if s else float("-inf")


def wf(series: dict):
    n = len(next(iter(series.values())))
    oos, idx, choice = [], [], []
    for t0 in range(TRAIN, n, BLOCK):
        tr = range(0, t0 - EMB)
        best = max(series, key=lambda k: sharpe([series[k][i] for i in tr]))
        if sharpe([series[best][i] for i in tr]) == float("-inf"):
            best = None
        for i in range(t0, min(n, t0 + BLOCK)):
            oos.append(series[best][i] if best else 0.0); idx.append(i)
        choice.append(best)
    return oos, idx, choice


def yearly_ic(P, s):
    by = defaultdict(lambda: ([], []))
    for m, x, r in zip(P["months"], s, P["ret"]):
        if x != 0:
            by[m[:4]][0].append(x); by[m[:4]][1].append(r)
    ics = [spearman(a, b) for a, b in by.values() if len(a) >= 6 and len(set(a)) > 1]
    ics = [v for v in ics if v is not None]
    return {"mean": fmean(ics) if ics else None, "years": len(ics), "pos_share": fmean([v > 0 for v in ics]) if ics else None}


def vol_test(P):
    rows = []
    for j, m in enumerate(P["months"]):
        zs = []
        for fam, cats in (("legacy", ["noncomm"]), ("tff", ["lev_money", "asset_mgr"])):
            M, i = P[fam], P["idx"][fam][j]
            if M is None or i is None:
                continue
            zs += [abs(z) for c in cats if (z := M.get(c, "z3y", i)) is not None]
        if zs:
            rows.append((m[:4], P["absvol12"][j], max(zs), abs(P["ret"][j])))
    by = defaultdict(lambda: [0.0, 0.0, 0])
    for Y in sorted({r[0] for r in rows}):
        tr = [r for r in rows if r[0] < Y]
        te = [r for r in rows if r[0] == Y]
        if len(tr) < 60:
            continue
        b0 = ols([[1.0, r[1]] for r in tr], [r[3] for r in tr])
        b1 = ols([[1.0, r[1], r[2]] for r in tr], [r[3] for r in tr])
        for r in te:
            by[Y][0] += abs(r[3] - (b1[0] + b1[1] * r[1] + b1[2] * r[2])); by[Y][1] += abs(r[3] - (b0[0] + b0[1] * r[1])); by[Y][2] += 1
    d = [(a - b) / n for a, b, n in by.values()]
    if len(d) < 3:
        return {"years": len(d), "rel_mae": None, "t_year": None, "p_one_sided": 1.0, "years_better": 0}
    mu = fmean(d); sd = (sum((v - mu) ** 2 for v in d) / (len(d) - 1)) ** 0.5
    t = mu / (sd / len(d) ** 0.5) if sd else 0.0
    return {"years": len(d), "rel_mae": sum(a for a, _, _ in by.values()) / sum(b for _, b, _ in by.values()), "t_year": t,
            "p_one_sided": t_cdf(t, len(d) - 1), "years_better": sum(a < b for a, b, _ in by.values()), "first_year": min(by)}


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    S = C.specs()
    if x.register_only:
        for s in S + C.PENDING:
            reg.register(s)
        for p in (C.PLAN, C.PLAN_PENDING):
            if not any(e["record_type"] == "plan" and e.get("plan_id") == p["plan_id"] for e in reg.entries()):
                reg._append({"record_type": "plan", **p, "code_version": code})
        print(reg.counts()); return
    J = jkp.load()
    months = sorted({m for k in ("usa:mkt", "jpn:mkt", "emerging:mkt") for m in J[k]})
    P = E.build(months, J)
    trials, vol = [], {}
    for h in S:
        mk = h.hypothesis_id.split("-")[-1]
        sig = h.signal.split("_", 1)[1]
        if sig == "vol":
            vol[h.hypothesis_id] = vol_test(P[mk]); continue
        for g in grid(h):
            s = E.signal(P[mk], sig, g)
            trials.append({"hid": h.hypothesis_id, "mk": mk, "g": g, "s": s, "net": E.active(P[mk], s, 2), "stress": E.active(P[mk], s, 6)})
    n_trials = len(trials) + len(vol)
    rw = MT.romano_wolf([t["net"] for t in trials], n_boot=2000, mean_block=12)
    for t, w in zip(trials, rw):
        t["rw"] = w["p_adj"]; t["sr_pp"] = sharpe(t["net"]) if sharpe(t["net"]) != float("-inf") else 0.0
    var_sr = pstdev([t["sr_pp"] for t in trials]) ** 2
    base = {}
    for mk, Pm in P.items():
        pm = E.pmom(Pm)
        base[mk] = {"bh_ann": fmean(Pm["ret"]) * 12, "bh_sharpe": fmean(Pm["ret"]) / pstdev(Pm["ret"]) * 12 ** 0.5,
                    "pmom_active_ann": fmean(E.active(Pm, pm, 2)) * 12, "pmom_net": E.active(Pm, pm, 2), "zero_active_ann": -fmean(Pm["ret"]) * 12,
                    "months": [Pm["months"][0], Pm["months"][-1]]}
    res = {"plan": C.PLAN, "pit": dict(E.STATS), "n_trials": n_trials, "baselines": {k: {kk: v for kk, v in b.items() if kk != "pmom_net"} for k, b in base.items()},
           "hypotheses": {}}
    for h in S:
        hid = h.hypothesis_id
        mk = hid.split("-")[-1]
        if hid in vol:
            continue
        ts = [t for t in trials if t["hid"] == hid]
        key = lambda t: json.dumps(t["g"], sort_keys=True)  # noqa: E731
        oos, idx, ch = wf({key(t): t["net"] for t in ts})
        soos, _, _ = wf({key(t): t["stress"] for t in ts})
        lo, hi = MX.block_bootstrap_ci(oos, block=12)
        dsr = deflated_sharpe(oos, n_trials, var_sr)
        pm_oos = [base[mk]["pmom_net"][i] for i in idx]
        at, alpha, beta = alpha_t(oos, pm_oos)
        half = len(oos) // 2
        best = min(ts, key=lambda t: t["rw"])
        ic = yearly_ic(P[mk], ts[0]["s"])
        full = {key(t): {"ann": fmean(t["net"]) * 12, "rw": t["rw"], "pre2012": fmean([v for m, v in zip(P[mk]["months"], t["net"]) if m < "2012"]) * 12,
                         "post2012": fmean([v for m, v in zip(P[mk]["months"], t["net"]) if m >= "2012"]) * 12,
                         "active_months": sum(1 for v in t["s"] if v != 0)} for t in ts}
        r = {"wf_ann": fmean(oos) * 12, "wf_ci90": [lo * 12, hi * 12], "wf_nw_t": nw_t(oos, 12), "wf_stress_ann": fmean(soos) * 12,
             "wf_months": len(oos), "oos_first": P[mk]["months"][idx[0]], "dsr": dsr.get("dsr"), "alpha_vs_pmom_t": at,
             "alpha_vs_pmom_ann": alpha * 12, "half1_ann": fmean(oos[:half]) * 12, "half2_ann": fmean(oos[half:]) * 12,
             "min_rw": best["rw"], "choices": ch, "rank_ic_yearly": ic, "trials": full}
        r["gates"] = {"wf_ci90_lower_gt_0": lo > 0, "rw_lt_0.05": best["rw"] < 0.05, "dsr_ge_0.95": (r["dsr"] or 0) >= 0.95,
                      "alpha_pmom_t_gt_1.65": at > 1.65, "both_halves_pos": r["half1_ann"] > 0 and r["half2_ann"] > 0, "stress_pos": r["wf_stress_ann"] > 0}
        r["eligible"] = all(r["gates"].values())
        for t in ts:
            reg.record_trial(hid, t["g"], {"ann": fmean(t["net"]) * 12, "rw_p": t["rw"], "sr_pp": t["sr_pp"]}, code)
        reg.record_verdict(hid, "supported_in_development" if r["eligible"] else "not_supported",
                           {"wf_ann": r["wf_ann"], "min_rw": best["rw"], "dsr": r["dsr"]})
        res["hypotheses"][hid] = r
    vh = list(vol)
    ps = [vol[h]["p_one_sided"] if vol[h]["p_one_sided"] is not None else 1.0 for h in vh]
    o = sorted(range(len(ps)), key=lambda i: ps[i]); prev = 0; adj = [None] * len(ps)
    for rr, i in enumerate(o):
        prev = max(prev, min(1, (len(ps) - rr) * ps[i])); adj[i] = prev
    for h, pa in zip(vh, adj):
        v = vol[h]; v["p_holm"] = pa
        v["eligible"] = v["rel_mae"] is not None and v["rel_mae"] < 1 and pa < 0.05 and v["years_better"] >= 2 * v["years"] / 3
        reg.record_trial(h, {"model": "ols_absvol_plus_absz"}, v, code)
        reg.record_verdict(h, "supported_in_development" if v["eligible"] else "not_supported", {"rel_mae": v["rel_mae"], "p_holm": pa})
        res["hypotheses"][h] = v
    out = Path(x.out_dir) / "cot_eq_batch_2026-10-21"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    pc = lambda v: "n/a" if v is None else f"{100 * v:+.2f}%"  # noqa: E731
    L = [f"# Batch COTEQ — COT positioning in equity-index futures vs JKP market returns ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`, plan `{C.PLAN['plan_id']}` registered before the run ({n_trials} counted trials). "
         f"PIT checks {res['pit']['checks']}, violations {res['pit']['violations']}. Dev returns 2001-02..2023-12; JKP ≥ 2024-01 and the COT holdout never built.", "",
         "Active return = s·r(m+1) − 2 bp·|Δs| versus buy-and-hold (weight 1+s). Source: CFTC Commitments of Traders (public domain); JKP (CC BY-NC 4.0).", "",
         "## Baselines (full dev sample)", "", "| market | months | buy-and-hold ann (Sharpe) | zero vs B&H | 12m price-momentum timing active ann |", "|---|---|---|---|---|"]
    for mk, b in res["baselines"].items():
        L.append(f"| {mk} | {b['months'][0]}..{b['months'][1]} | {pc(b['bh_ann'])} ({b['bh_sharpe']:.2f}) | {pc(b['zero_active_ann'])} | {pc(b['pmom_active_ann'])} |")
    L += ["", "## Timing hypotheses (walk-forward OOS, net of 2 bp)", "",
          "| hypothesis | OOS from | WF ann (CI90) | NW t | stress 6bp | DSR | min RW p | α vs pmom t | halves | yearly IC (pos share) | eligible |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for hid, r in res["hypotheses"].items():
        if "wf_ann" not in r:
            continue
        ic = r["rank_ic_yearly"]
        L.append(f"| {hid} | {r['oos_first']} | {pc(r['wf_ann'])} ({pc(r['wf_ci90'][0])}, {pc(r['wf_ci90'][1])}) | {r['wf_nw_t']:.2f} | {pc(r['wf_stress_ann'])} | "
                 f"{'n/a' if r['dsr'] is None else f'{r['dsr']:.2f}'} | {r['min_rw']:.3f} | {r['alpha_vs_pmom_t']:.2f} | {pc(r['half1_ann'])} / {pc(r['half2_ann'])} | "
                 f"{'n/a' if ic['mean'] is None else f'{ic['mean']:+.3f} ({ic['pos_share']:.0%})'} | {'**yes**' if r['eligible'] else 'no'} |")
    L += ["", "## COTEQ6 — crowding as volatility predictor (yearly expanding refit)", "", "| hypothesis | first test year | rel MAE vs trailing |r| | years better | t | Holm p | eligible |", "|---|---|---|---|---|---|---|"]
    for h in vh:
        v = vol[h]
        L.append(f"| {h} | {v.get('first_year', 'n/a')} | {'n/a' if v['rel_mae'] is None else f'{v['rel_mae']:.4f}'} | {v['years_better']}/{v['years']} | "
                 f"{'n/a' if v['t_year'] is None else f'{v['t_year']:.2f}'} | {v['p_holm']:.3f} | {v['eligible']} |")
    L += ["", "Caveats: JKP market returns are cash-index excess returns (futures basis/roll ignored); S&P positioning combines big and E-mini "
          "contracts in big-contract equivalents; TFF signals exist only from 2010-12 and MSCI EM from 2011-06 (zero active before), so EM tests have "
          "low power; Nikkei positioning (USD contract) is mapped to JKP Japan (TOPIX-like universe)."]
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"), reg.counts())


if __name__ == "__main__":
    main()
