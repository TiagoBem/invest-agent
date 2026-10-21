"""Batch runner: pre-register -> development trials (all counted) -> walk-forward OOS -> multiple testing -> gates ->
locked holdout ONLY for survivors (one touch each) -> decision engine. Writes everything to the registry."""
from statistics import fmean, pstdev

from . import data as D, decision as DE, metrics as MX, multiple_testing as MT
from .engine import backtest, walk_forward
from .strategies import SIGNALS
from ..backtest.stats import deflated_sharpe

HOLDOUT_MONTHS = 24
PLAN = {
    "plan_id": "BATCH1-2026-10-20",
    "development_window": "rates: 1993-05..2024-09; fx: 2004-03..2024-09 (common start after the longest lookback)",
    "locked_holdout": "last 24 complete months: 2024-10..2026-09; touched ONLY for hypotheses passing every development gate",
    "walk_forward": "expanding train >= 120 months, test blocks 36 months, purge 1 + embargo 1 month; selection by training Sharpe of excess return",
    "gates": ["Romano-Wolf stepdown adjusted p < 0.10 (family = all trials of the asset class, vs benchmark)",
              "deflated Sharpe of walk-forward active returns >= 0.95 (n_trials = family trials)",
              "walk-forward active return CI90 lower bound > 0 after base costs",
              "walk-forward active return > 0 after stress costs"],
    "holdout_pass": "holdout active return > 0 after base costs AND holdout max drawdown not worse than 1.5x development",
    "benchmarks": {"rates_duration": "buy-and-hold 10Y (also reported: cash)", "fx": "EUR cash (zero excess); also equal-weight long basket"},
}


def current_complete(months, today_month):
    return max(i for i, m in enumerate(months) if m < today_month) + 1      # exclusive end


class Universe:
    def __init__(self, family, panel, assets, asset_ret, cash_ret, cash_weight, start, dev_end, end, bench_signal):
        self.family, self.p, self.assets = family, panel, assets
        self.asset_ret, self.cash_ret, self.cash_weight = asset_ret, cash_ret, cash_weight
        self.start, self.dev_end, self.end, self.bench_signal = start, dev_end, end, bench_signal

    def run(self, signal, params, i0, i1, bps):
        return backtest(self.p, self.assets, self.asset_ret, self.cash_ret, SIGNALS[signal], params, i0, i1, bps,
                        self.cash_weight)


def universes(today_month: str):
    tr = D.load_treasury()
    bp = D.bond_panel(tr)
    fxp = D.fx_panel(D.load_fx(), D.load_policy())
    be = current_complete(bp["months"], today_month)
    fe = current_complete(fxp["months"], today_month)
    rates = Universe("rates_duration", bp, ["2Yr", "10Yr"], lambda a, i: bp["ret"][a][i], lambda i: bp["cash"][i], True,
                     40, be - HOLDOUT_MONTHS, be, "bh_10y")
    fx = Universe("fx", fxp, list(D.FX_CCY), lambda a, i: fxp["rx"][a][i], lambda i: fxp["eur_cash"][i], False,
                  62, fe - HOLDOUT_MONTHS, fe, "fx_none")
    return {"rates_duration": rates, "fx": fx}, bp


def _active(r, b):
    bm = dict(zip(b["months"], b["net"]))
    return [x - bm[m] for x, m in zip(r["net"], r["months"]) if m in bm]


def _stress(r, bps):
    return [g - t * bps / 1e4 for g, t in zip(r["gross"], r["turnover"])]


def regime_split(months, active, bp):
    """Rate regime at decision time: 3M yield higher than 12 months earlier (sig obs) = 'rising'."""
    idx = {m: i for i, m in enumerate(bp["months"])}
    out = {"rising": [], "falling": [], "1990s": [], "2000s": [], "2010s": [], "2020s": []}
    for m, a in zip(months, active):
        i = idx.get(m)
        if i is not None and i > 13 and bp["y_sig"]["3Mo"][i - 1] is not None and bp["y_end"]["3Mo"][i - 13] is not None:
            out["rising" if bp["y_sig"]["3Mo"][i - 1] > bp["y_end"]["3Mo"][i - 13] else "falling"].append(a)
        out[f"{m[:3]}0s"].append(a)
    return {k: {"n": len(v), "active_ann": fmean(v) * 12 if v else None, "hit": MX.hit_rate(v)} for k, v in out.items()}


def block_hit(active, h):
    blocks = [active[i:i + h] for i in range(0, len(active) - h + 1, h)]
    vals = []
    for b in blocks:
        g = 1.0
        for x in b:
            g *= 1 + x
        vals.append(g - 1)
    return MX.hit_rate(vals)


def run_batch(reg, specs, code, today_month, n_boot=2000):
    U, bp = universes(today_month)
    for s in specs:
        reg.register(s)
    out = {"plan": PLAN, "families": {}, "hypotheses": {}, "holdout_touches": []}
    for fam, u in U.items():
        fs = [s for s in specs if s.family == fam and s.status == "active"]
        bps = fs[0].est_costs["bps_per_unit_turnover"]
        sbps = fs[0].est_costs["stress_bps"]
        bench = u.run(u.bench_signal, {}, u.start, u.dev_end, bps)
        trials = []
        for s in fs:
            for g in s.grid():
                r = u.run(s.signal, g, u.start, u.dev_end, bps)
                act = _active(r, bench)
                m = MX.summary(r["net"], r["rf"], bench["net"], r["turnover"])
                m["stress_active_ann"] = fmean([a - b for a, b in zip(_stress(r, sbps), bench["net"])]) * 12
                reg.record_trial(s.hypothesis_id, g, m, code)
                trials.append({"hid": s.hypothesis_id, "params": g, "active": act, "metrics": m})
        d = [t["active"] for t in trials]
        rc = MT.white_reality_check(d, n_boot=n_boot)
        spa = MT.hansen_spa(d, n_boot=n_boot)
        rw = MT.romano_wolf(d, n_boot=n_boot)
        for t, w in zip(trials, rw):
            t["rw"] = w
        srs = [fmean(a) / pstdev(a) for a in d if pstdev(a)]
        var_sr = pstdev(srs) ** 2 if len(srs) > 1 else 0.0
        out["families"][fam] = {"n_trials": len(trials), "white_rc": rc, "hansen_spa": spa,
                                "window": [u.p["months"][u.start], u.p["months"][u.dev_end - 1]],
                                "benchmark": u.bench_signal, "bench_dev": MX.summary(bench["net"], bench["rf"]),
                                "trials": [{"hid": t["hid"], "params": t["params"], "metrics": t["metrics"], "rw": t["rw"]}
                                           for t in trials], "var_trial_sr_pp": var_sr}
        for s in fs:
            grid = s.grid()
            wf = walk_forward(lambda g, i0, i1: u.run(s.signal, g, i0, i1, bps), grid, u.start, u.dev_end)
            i_wf0 = u.start + 120
            bwf = u.run(u.bench_signal, {}, i_wf0, u.dev_end, bps)
            act = _active(wf, bwf)
            sact = [x - b for x, b in zip(_stress(wf, sbps), bwf["net"])]
            dsr = deflated_sharpe(act, len(trials), var_sr)
            lo, hi = MX.block_bootstrap_ci(act)
            rwp = min(t["rw"]["p_adj"] for t in trials if t["hid"] == s.hypothesis_id)
            gates = {"romano_wolf_p_lt_0.10": rwp < 0.10, "dsr_ge_0.95": (dsr.get("dsr") or 0) >= 0.95,
                     "wf_active_ci90_lower_gt_0": lo > 0, "wf_active_stress_gt_0": fmean(sact) > 0}
            survivor = all(gates.values())
            res = {"family": fam, "signal": s.signal, "grid": grid, "pit_basis": s.pit_basis,
                   "wf_window": [wf["months"][0], wf["months"][-1]], "wf_selections": [x["params"] for x in wf["selections"]],
                   "wf": MX.summary(wf["net"], wf["rf"], bwf["net"], wf["turnover"]),
                   "wf_active_ann_ci90": [lo * 12, hi * 12], "wf_stress_active_ann": fmean(sact) * 12,
                   "dsr": dsr, "rw_p_adj_best": rwp, "gates": gates, "survivor": survivor,
                   "regimes": regime_split(wf["months"], act, bp),
                   "hit_by_horizon": {"1m": MX.hit_rate(act), "3m": block_hit(act, 3), "12m": block_hit(act, 12)},
                   "calibration": "n/a (rules output positions, not probabilities)"}
            res["holdout"] = None
            if survivor:
                cfg = wf["selections"][-1]["params"]
                reg.touch_holdout(s.hypothesis_id, "passed all development gates", cfg,
                                  [u.p["months"][u.dev_end], u.p["months"][u.end - 1]])
                out["holdout_touches"].append(s.hypothesis_id)
                h = u.run(s.signal, cfg, u.dev_end, u.end, bps)
                hb = u.run(u.bench_signal, {}, u.dev_end, u.end, bps)
                hm = MX.summary(h["net"], h["rf"], hb["net"], h["turnover"])
                passed = hm["active_ann"] > 0 and hm["max_drawdown"] >= 1.5 * res["wf"]["max_drawdown"]
                reg.record_holdout_result(s.hypothesis_id, hm, passed, PLAN["holdout_pass"])
                res["holdout"] = {"metrics": hm, "passed": passed, "config": cfg}
            failed = [k for k, v in gates.items() if not v]
            reg.record_verdict(s.hypothesis_id, "survivor" if survivor else "rejected_in_development",
                               {"failed_gates": failed, "holdout": (res["holdout"] or {}).get("passed")})
            res["_series"] = {"net": wf["net"], "bench": bwf["net"], "months": wf["months"]}
            res["data_quality"] = 1.0 if s.pit_basis == "strict" else 0.7
            res["cost_bps"] = bps
            out["hypotheses"][s.hypothesis_id] = res
    cands = [{"id": h, "family": r["family"], "net": r["_series"]["net"], "bench": r["_series"]["bench"],
              "mt_pass": r["gates"]["romano_wolf_p_lt_0.10"], "dsr": r["dsr"].get("dsr"),
              "stress_active_ann": r["wf_stress_active_ann"], "holdout_passed": (r["holdout"] or {}).get("passed"),
              "data_quality": r["data_quality"], "liquidity": "high (UST / G10 FX)", "cost_bps": r["cost_bps"],
              "horizon": "monthly"} for h, r in out["hypotheses"].items()]
    ranked = DE.rank(cands)
    out["decision"] = {"ranked": ranked, "overall": DE.overall(ranked)}
    for r in out["hypotheses"].values():
        r.pop("_series")
    return out
