#!/usr/bin/env python3
"""Batch COT1: --register-only (specs + plan, before any signal/result) | --run [--registry --out-dir]."""
import argparse, json, math, subprocess, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.cot import prices as PR, research as R, store
from agent.hypotheses import catalogue_cot as C, metrics as MX, multiple_testing_v2 as MT, data as D1
from agent.hypotheses.registry import HypothesisRegistry
from agent.backtest.stats import deflated_sharpe
from agent.studies import STUDIES_BASE

START = "2001-01-01"
EXTRA = {"fx": "tff_fut", "rates": "tff_fut", "commodity": "disagg_fut"}


def panels():
    ix, prov = PR.all_indices()
    pol = D1.load_policy()["monthly"]
    out = {}
    for fam in ("fx", "rates", "commodity"):
        codes = [c for c, k in PR.CLASS.items() if k == fam]
        leg = store.load("legacy_fut", codes=set(codes))
        ex = store.load(EXTRA[fam], codes=set(codes))
        out[fam] = {c: R.Panel(c, fam, [r for r in leg if r["code"] == c], [r for r in ex if r["code"] == c], ix[c]["index"], pol) for c in codes}
    return out, prov


def cut(r):
    i = next(k for k, d in enumerate(r["dates"]) if d >= START)
    return {k: v[i:] for k, v in r.items()}


def wf(series_by_g, dates, min_train=260, block=104, gap=12):
    """series_by_g: {gkey: active list}. Returns OOS active list, dates, chosen keys."""
    out, od, chosen = [], [], []
    t0 = min_train
    while t0 < len(dates):
        tr_end = t0 - gap
        best = max(series_by_g, key=lambda k: fmean(series_by_g[k][:tr_end]))
        seg = slice(t0, min(len(dates), t0 + block))
        out += series_by_g[best][seg]; od += dates[seg]; chosen.append(best)
        t0 += block
    return out, od, chosen


def sub(x, d):
    per = {"2001-08": ("2001", "2009"), "2009-16": ("2009", "2017"), "2017-24": ("2017", "2025")}
    return {k: (fmean([a for a, t in zip(x, d) if a0 <= t < a1]) * 52 if any(a0 <= t < a1 for t in d) else None) for k, (a0, a1) in per.items()}


def rolling_ic(P_by, sig, g):
    pairs = []
    for c, P in P_by.items():
        for j in range(len(P.E) - 1):
            if P.E[j] < START:
                continue
            s = R.SIGNALS[sig](P, j, g)
            if s is not None and s != 0:
                pairs.append((P.E[j], s, P.ret[j]))
    pairs.sort()
    yrs = sorted({d[:4] for d, *_ in pairs})
    ics = []
    for y in yrs:
        w = [(s, r) for d, s, r in pairs if d[:4] == y]
        ic = R.spearman([a for a, _ in w], [b for _, b in w])
        if ic is not None:
            ics.append((y, ic))
    return {"by_year": dict(ics), "mean": fmean([v for _, v in ics]) if ics else None, "share_pos": fmean([v > 0 for _, v in ics]) if ics else None}


def vol_forecast(P_by):
    """COT8: per-week pooled. y = mean |r| next 4 weeks; A: [1, vol]; B: [1, vol, |z3y|]. Yearly expanding refit with purge."""
    rows = []
    for c, P in P_by.items():
        for j in range(len(P.E) - 5):
            if P.E[j] < START:
                continue
            v, z = P.vol(j), P.x(R.SPEC, "z3y", j)
            if v is None or z is None:
                continue
            rows.append((P.E[j], P.E[j + 4], fmean(abs(x) for x in P.ret[j:j + 4]), v, abs(z)))
    rows.sort()
    from agent.studies.fundamental_forecast import ols
    errs = {}
    for y in range(2006, 2025):
        cutd = f"{y}-01-01"
        tr = [r for r in rows if r[1] < cutd]
        te = [r for r in rows if r[0][:4] == str(y)]
        if len(tr) < 300 or not te:
            continue
        bA = ols([[1.0, r[3]] for r in tr], [r[2] for r in tr])
        bB = ols([[1.0, r[3], r[4]] for r in tr], [r[2] for r in tr])
        for r in te:
            fa, fb = bA[0] + bA[1] * r[3], bB[0] + bB[1] * r[3] + bB[2] * r[4]
            errs.setdefault(r[0], []).append((abs(r[2] - fa), abs(r[2] - fb)))
    wk = sorted(errs)
    d = [fmean(b - a for a, b in errs[w]) for w in wk]
    ea, eb = fmean(a for w in wk for a, _ in errs[w]), fmean(b for w in wk for _, b in errs[w])
    t = R.nw_t(d, 4)
    p = 0.5 * math.erfc(-t / math.sqrt(2))
    return {"weeks": len(wk), "mae_vol_only": ea, "mae_vol_plus_crowding": eb, "rel_mae": eb / ea, "dm_t": t, "p_one_sided": p,
            "oos_window": [wk[0], wk[-1]] if wk else None}


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    S = C.specs()
    if x.register_only:
        for s in S:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN, "code_version": code})
        print(reg.counts()); return
    R.STATS.update(checks=0, violations=0)
    PAN, prov = panels()
    res = {"plan": C.PLAN, "provenance": prov, "families": {}}
    for fam, P_by in PAN.items():
        cost = C.COST[fam]
        fs = [s for s in S if s.hypothesis_id.endswith("-" + fam)]
        base = lambda sig, g, h, stress=False, carry=None: cut(R.run(P_by, sig, g, h, cost["stress_bps" if stress else "bps_per_unit_turnover"],  # noqa: E731
                                                                   cost["stress_hold_bps_week" if stress else "hold_bps_week"], carry=carry))
        bh, pm4 = base("s_long", {}, 1), base("s_pmom", {}, 4)
        dates = bh["dates"]
        fr = {"markets": [PR.NAMES[c] for c in P_by], "window": [dates[0], dates[-1]], "weeks": len(dates),
              "buy_hold": {"ann": fmean(bh["net"]) * 52, "sharpe": fmean(bh["net"]) / pstdev(bh["net"]) * 52 ** 0.5},
              "price_mom_h4": {"ann": fmean(pm4["net"]) * 52, "sharpe": fmean(pm4["net"]) / pstdev(pm4["net"]) * 52 ** 0.5},
              "trials": [], "hypotheses": {}}
        trials = []
        for s in fs:
            if s.signal == "vol_forecast":
                continue
            for g in s.grid():
                h = g["h"]
                if s.signal == "carry_filter":
                    r, rs = base(None, g, h, carry=True), base(None, g, h, True, carry=True)
                    b, bs = base(None, g, h, carry=False), base(None, g, h, True, carry=False)
                else:
                    r, rs = base(s.signal, g, h), base(s.signal, g, h, True)
                    if s.benchmark == "pmom":
                        b, bs = base("s_pmom", {}, h), base("s_pmom", {}, h, True)
                    else:
                        b = bs = {"net": [0.0] * len(r["net"])}
                act = [p - q for p, q in zip(r["net"], b["net"])]
                sact = [p - q for p, q in zip(rs["net"], bs["net"])]
                m = {"ann_net": fmean(r["net"]) * 52, "active_ann": fmean(act) * 52, "stress_active_ann": fmean(sact) * 52,
                     "sharpe_active": (fmean(act) / pstdev(act) * 52 ** 0.5) if pstdev(act) else None,
                     "turnover_ann": sum(r["turnover"]) / len(r["turnover"]) * 52, "nonzero_share": fmean([v != 0 for v in r["net"]])}
                reg.record_trial(s.hypothesis_id, g, m, code)
                trials.append({"hid": s.hypothesis_id, "g": g, "act": act, "sact": sact, "net": r["net"], "m": m})
        d = [t["act"] for t in trials]
        rw = MT.romano_wolf(d, n_boot=2000, mean_block=12)
        fr["white_rc"], fr["hansen_spa"] = MT.white_reality_check(d, n_boot=2000, mean_block=12), MT.hansen_spa(d, n_boot=2000, mean_block=12)
        srs = [fmean(v) / pstdev(v) for v in d if pstdev(v)]
        var_sr = pstdev(srs) ** 2 if len(srs) > 1 else 0.0
        n_fam = len(trials) + 1                              # + the COT8 forecast trial
        for t, w in zip(trials, rw):
            t["rw"] = w["p_adj"]
            fr["trials"].append({"hid": t["hid"], "params": t["g"], **t["m"], "rw_p": w["p_adj"]})
        for s in fs:
            if s.signal == "vol_forecast":
                vf = vol_forecast(P_by)
                reg.record_trial(s.hypothesis_id, {"h": 4}, vf, code)
                fr["hypotheses"][s.hypothesis_id] = {"vol_forecast": vf}
                continue
            ts = [t for t in trials if t["hid"] == s.hypothesis_id]
            key = lambda t: json.dumps(t["g"], sort_keys=True)  # noqa: E731
            oos, od, ch = wf({key(t): t["act"] for t in ts}, dates)
            soos, _, _ = wf({key(t): t["sact"] for t in ts}, dates)
            noos, _, _ = wf({key(t): t["net"] for t in ts}, dates)
            lo, hi = MX.block_bootstrap_ci(oos, block=12)
            dsr = deflated_sharpe(oos, n_fam, var_sr)
            pm_oos = pm4["net"][len(dates) - len(oos):]
            at, alpha, beta = R.alpha_t(noos, pm_oos)
            best = min(ts, key=lambda t: t["rw"])
            g0 = {k: v[0] for k, v in s.param_grid.items() if k != "h"}
            ic = rolling_ic(P_by, s.signal, g0) if s.signal != "carry_filter" else None
            gates = {"rw_p_lt_0.05": best["rw"] < 0.05, "dsr_ge_0.95": (dsr.get("dsr") or 0) >= 0.95, "wf_ci90_lower_gt_0": lo > 0,
                     "wf_stress_gt_0": fmean(soos) > 0, "alpha_vs_pmom_t_gt_1.65": at > 1.65}
            hyp = {"wf_window": [od[0], od[-1]], "wf_active_ann": fmean(oos) * 52, "wf_ci90": [lo * 52, hi * 52], "wf_stress_ann": fmean(soos) * 52,
                   "wf_sharpe": fmean(oos) / pstdev(oos) * 52 ** 0.5 if pstdev(oos) else None, "dsr": dsr.get("dsr"),
                   "rw_p_best": best["rw"], "best_params": best["g"], "wf_choices": dict(Counter(ch)),
                   "alpha_vs_pmom": {"t": at, "alpha_ann": alpha * 52, "beta": beta}, "subperiods_wf": sub(oos, od),
                   "subperiods_full_best": sub(best["act"], dates), "ic": ic, "gates": gates, "eligible": all(gates.values())}
            fr["hypotheses"][s.hypothesis_id] = hyp
            reg.record_verdict(s.hypothesis_id, "eligible_for_holdout_NOT_touched" if hyp["eligible"] else "rejected_in_development",
                               {"failed": [k for k, v in gates.items() if not v]})
        res["families"][fam] = fr
    # COT8 Holm across families
    v8 = [(f, fr["hypotheses"][f"H-COT8-{f}"]["vol_forecast"]) for f, fr in res["families"].items()]
    order = sorted(range(len(v8)), key=lambda i: v8[i][1]["p_one_sided"]); prev = 0
    for r_, i in enumerate(order):
        prev = max(prev, min(1, (len(v8) - r_) * v8[i][1]["p_one_sided"])); v8[i][1]["p_holm"] = prev
        v8[i][1]["passes"] = v8[i][1]["rel_mae"] < 1 and prev < 0.05
        reg.record_verdict(f"H-COT8-{v8[i][0]}", "supported_in_development" if v8[i][1]["passes"] else "not_supported", {"rel_mae": v8[i][1]["rel_mae"], "p_holm": prev})
    res["pit"] = dict(R.STATS)
    out = Path(x.out_dir) / "cot_batch_2026-10-21"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    print(out, reg.counts(), res["pit"])


if __name__ == "__main__":
    main()
