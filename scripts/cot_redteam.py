#!/usr/bin/env python3
"""Red team for batch COT1 (independent adversarial pass): --register-only (COT6R) | --run.
Tries to refute the most promising results: look-ahead (TFF backcast), extra reporting lag, cost multiples, long bias vs
buy-and-hold, leave-one-market-out, block-shuffle placebo, year-by-year stability; also recomputes ICs with tie-corrected
Spearman. Diagnostics are NOT selection steps and are not recorded as trials; COT6R grid points ARE recorded."""
import argparse, importlib.util, json, random, subprocess, sys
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

spec = importlib.util.spec_from_file_location("cb", ROOT / "scripts/cot_batch.py"); CB = importlib.util.module_from_spec(spec); spec.loader.exec_module(CB)


def panels_v2():
    ix, _ = PR.all_indices()
    pol = D1.load_policy()["monthly"]
    out = {}
    for fam in ("fx", "rates"):
        codes = [c for c, k in PR.CLASS.items() if k == fam]
        leg, ex = store.load("legacy_fut", codes=set(codes)), store.load("tff_fut", codes=set(codes))
        out[fam] = {c: R.Panel(c, fam, [r for r in leg if r["code"] == c], [r for r in ex if r["code"] == c], ix[c]["index"], pol,
                               extra_report="tff_fut") for c in codes}
    return out


def series(P_by, fam, sig, g, h, stress=False, carry=None, mult=1.0):
    c = C.COST[fam]
    return CB.cut(R.run(P_by, sig, g, h, c["stress_bps" if stress else "bps_per_unit_turnover"] * mult,
                        c["stress_hold_bps_week" if stress else "hold_bps_week"] * mult, carry=carry))


def lagged(sig, L):
    def f(P, j, g):
        return R.SIGNALS[sig](P, j - L, g) if j - L >= 0 else None
    return f


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in C.specs_6r():
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN_6R["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN_6R, "code_version": code})
        print(reg.counts()); return
    R.STATS.update(checks=0, violations=0)
    PAN = panels_v2()
    out = {"generated": now, "code": code, "cot6r": {}, "checks": {}, "ic_corrected": {}}
    S = C.specs() + C.specs_6r()
    for fam, P_by in PAN.items():
        # family trials with COT6R replacing COT6 (others identical to COT1; not re-recorded)
        fs = [s for s in S if s.hypothesis_id.endswith("-" + fam) and not s.hypothesis_id.startswith("H-COT6-") and s.signal != "vol_forecast"]
        trials = []
        for s in fs:
            for g in s.grid():
                h = g["h"]
                if s.signal == "carry_filter":
                    r, b = series(P_by, fam, None, g, h, carry=True), series(P_by, fam, None, g, h, carry=False)
                    rs, bs = series(P_by, fam, None, g, h, True, carry=True), series(P_by, fam, None, g, h, True, carry=False)
                else:
                    r, rs = series(P_by, fam, s.signal, g, h), series(P_by, fam, s.signal, g, h, True)
                    b = series(P_by, fam, "s_pmom", {}, h) if s.benchmark == "pmom" else {"net": [0.0] * len(r["net"])}
                    bs = series(P_by, fam, "s_pmom", {}, h, True) if s.benchmark == "pmom" else b
                act = [p - q for p, q in zip(r["net"], b["net"])]
                trials.append({"hid": s.hypothesis_id, "g": g, "act": act, "sact": [p - q for p, q in zip(rs["net"], bs["net"])],
                               "net": r["net"], "dates": r["dates"]})
        rw = MT.romano_wolf([t["act"] for t in trials], n_boot=2000, mean_block=12)
        srs = [fmean(t["act"]) / pstdev(t["act"]) for t in trials if pstdev(t["act"])]
        var_sr = pstdev(srs) ** 2
        dates = trials[0]["dates"]
        pm4 = series(P_by, fam, "s_pmom", {}, 4)["net"]
        bh = series(P_by, fam, "s_long", {}, 1)["net"]
        ts = [(t, w["p_adj"]) for t, w in zip(trials, rw) if t["hid"].startswith("H-COT6R")]
        for t, p in ts:
            m = {"active_ann": fmean(t["act"]) * 52, "stress_active_ann": fmean(t["sact"]) * 52, "rw_p": p}
            reg.record_trial(t["hid"], t["g"], m, code)
        key = lambda t: json.dumps(t["g"], sort_keys=True)  # noqa: E731
        T6 = [t for t, _ in ts]
        oos, od, ch = CB.wf({key(t): t["act"] for t in T6}, dates)
        soos, _, _ = CB.wf({key(t): t["sact"] for t in T6}, dates)
        noos, _, _ = CB.wf({key(t): t["net"] for t in T6}, dates)
        nz = [i for i, v in enumerate(noos) if v != 0]
        lo, hi = MX.block_bootstrap_ci(oos, block=12)
        dsr = deflated_sharpe(oos, len(trials) + 1, var_sr)
        at = R.alpha_t(noos, pm4[len(dates) - len(oos):])
        bt = R.alpha_t(noos, bh[len(dates) - len(oos):])
        best = min(ts, key=lambda z: z[1])
        gates = {"rw_p_lt_0.05": best[1] < 0.05, "dsr_ge_0.95": (dsr.get("dsr") or 0) >= 0.95, "wf_ci90_lower_gt_0": lo > 0,
                 "wf_stress_gt_0": fmean(soos) > 0, "alpha_vs_pmom_t_gt_1.65": at[0] > 1.65}
        hid = f"H-COT6R-{fam}"
        out["cot6r"][hid] = {"trials": [{"params": t["g"], "active_ann": fmean(t["act"]) * 52, "rw_p": p} for t, p in ts],
                             "first_active_week": dates[min(i for i, v in enumerate(T6[0]["net"]) if v != 0)] if any(T6[0]["net"]) else None,
                             "wf_active_ann": fmean(oos) * 52, "wf_ci90": [lo * 52, hi * 52], "wf_stress_ann": fmean(soos) * 52,
                             "wf_active_ann_when_invested": fmean([oos[i] for i in nz]) * 52 if nz else None,
                             "dsr": dsr.get("dsr"), "rw_p_best": best[1], "alpha_vs_pmom_t": at[0], "alpha_vs_buyhold": {"t": bt[0], "alpha_ann": bt[1] * 52, "beta": bt[2]},
                             "subperiods_wf": CB.sub(oos, od), "gates": gates, "eligible": all(gates.values())}
        reg.record_verdict(hid, "eligible_for_holdout_NOT_touched" if all(gates.values()) else "rejected_in_development",
                           {"failed": [k for k, v in gates.items() if not v]})
        # ---- adversarial checks on the best COT6R grid point and on COT7 (fx)
        targets = [("H-COT6R-" + fam, "s_am_lev", best[0]["g"])]
        if fam == "fx":
            targets.append(("H-COT7-fx", None, {"h": 1}))
        for hid2, sig, g in targets:
            h = g["h"]
            ck = {}
            carry = True if sig is None else None
            base = series(P_by, fam, sig, g, h, carry=carry)["net"]
            if sig is None:
                bench = series(P_by, fam, None, g, h, carry=False)["net"]
                base = [p - q for p, q in zip(base, bench)]
            ck["base_ann"] = fmean(base) * 52
            if sig:
                for L in (1, 2):
                    R.SIGNALS[f"_lag{L}"] = lagged(sig, L)
                    ck[f"extra_lag_{L}w_ann"] = fmean(series(P_by, fam, f"_lag{L}", g, h)["net"]) * 52
            for mlt in (3, 5):
                v = series(P_by, fam, sig, g, h, carry=carry, mult=mlt)["net"]
                if sig is None:
                    v = [p - q for p, q in zip(v, series(P_by, fam, None, g, h, carry=False, mult=mlt)["net"])]
                ck[f"cost_x{mlt}_ann"] = fmean(v) * 52
            if sig:
                ck["alpha_vs_buyhold"] = dict(zip(("t", "alpha_wk", "beta"), R.alpha_t(base, bh)))
                ck["leave_one_out_ann"] = {}
                for c in P_by:
                    sub_ = {k: v for k, v in P_by.items() if k != c}
                    ck["leave_one_out_ann"][PR.NAMES[c]] = fmean(series(sub_, fam, sig, g, h)["net"]) * 52
                ck["per_market_ann"] = {PR.NAMES[c]: fmean(series({c: P}, fam, sig, g, h)["net"]) * 52 for c, P in P_by.items()}
                # block-shuffle placebo: shuffle 52-week blocks of each market's raw signal in time
                raw = {c: [R.SIGNALS[sig](P, j, g) for j in range(len(P.E) - 1)] for c, P in P_by.items()}
                rng = random.Random(7)
                null = []
                for _ in range(100):
                    perm = {}
                    for c, v in raw.items():
                        blocks = [v[i:i + 52] for i in range(0, len(v), 52)]
                        rng.shuffle(blocks)
                        perm[c] = [z for b_ in blocks for z in b_]
                    R.SIGNALS["_perm"] = lambda P, j, g_, perm=perm: perm[P.code][j] if j < len(perm[P.code]) else None
                    null.append(fmean(series(P_by, fam, "_perm", g, h)["net"]) * 52)
                ck["placebo_block_shuffle"] = {"n": len(null), "p_ge_actual": (1 + sum(v >= ck["base_ann"] for v in null)) / (1 + len(null)),
                                               "null_mean": fmean(null), "null_p95": sorted(null)[94]}
            yrs = {}
            for v, d in zip(base, dates):
                yrs.setdefault(d[:4], []).append(v)
            ck["by_year_ann"] = {y: fmean(v) * 52 for y, v in sorted(yrs.items())}
            act_years = [v for y, v in ck["by_year_ann"].items() if any(z != 0 for z in yrs[y])]
            ck["share_positive_years"] = fmean([v > 0 for v in act_years]) if act_years else None
            out["checks"][hid2] = ck
    # corrected ICs (tie-aware Spearman) for every strategy hypothesis of COT1 (v1 panels for comparability)
    PAN1, _ = CB.panels()
    for fam, P_by in PAN1.items():
        for s in C.specs():
            if s.hypothesis_id.endswith("-" + fam) and s.signal not in ("vol_forecast", "carry_filter"):
                g0 = {k: v[0] for k, v in s.param_grid.items() if k != "h"}
                out["ic_corrected"][s.hypothesis_id] = CB.rolling_ic(P_by, s.signal, g0)
    out["pit"] = dict(R.STATS)
    p = Path(x.out_dir) / "cot_redteam_2026-10-21.json"
    p.write_text(json.dumps(out, indent=1, default=str))
    print(p, reg.counts(), out["pit"])


if __name__ == "__main__":
    main()
