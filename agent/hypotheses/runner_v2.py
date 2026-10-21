"""Runner v2 (batch 1-R and later): sealed development panels, AuditedView PIT assertions, holding costs, NO holdout
access at all (owner rule t12u: the vault is never touched; survivors are only reported as 'eligible')."""
from statistics import fmean, pstdev

from . import decision as DE, metrics as MX, multiple_testing_v2 as MT
from . import engine_v2 as E2
from .engine import walk_forward
from .runner import block_hit
from .strategies import SIGNALS
from ..backtest.stats import deflated_sharpe


class Family:
    def __init__(self, name, panel, assets, asset_ret, cash_ret, cash_weight, start, bench_signal, bps, sbps,
                 hold=0.0, shold=0.0, view=E2.AuditedView):
        self.name, self.p, self.assets, self.asset_ret, self.cash_ret = name, panel, assets, asset_ret, cash_ret
        self.cash_weight, self.start, self.end = cash_weight, start, len(panel["months"])       # sealed panel
        self.bench_signal, self.bps, self.sbps, self.hold, self.shold, self.view = bench_signal, bps, sbps, hold, shold, view

    def run(self, sig, params, i0, i1, stress=False, view=None):
        return E2.backtest(self.p, self.assets, self.asset_ret, self.cash_ret, SIGNALS[sig], params, i0, i1,
                           self.sbps if stress else self.bps, self.cash_weight, self.shold if stress else self.hold,
                           view or self.view)


def _act(r, b):
    bm = dict(zip(b["months"], b["net"]))
    return [x - bm[m] for x, m in zip(r["net"], r["months"]) if m in bm]


def run_family(reg, fam: Family, specs, code, n_boot=2000, extra_trials=0):
    """All grid points of all specs are counted trials. Returns a JSON-able dict."""
    bench = fam.run(fam.bench_signal, {}, fam.start, fam.end)
    trials = []
    for s in specs:
        for g in s.grid():
            r = fam.run(s.signal, g, fam.start, fam.end)
            rs = fam.run(s.signal, g, fam.start, fam.end, stress=True)
            act = _act(r, bench)
            m = MX.summary(r["net"], r["rf"], bench["net"], r["turnover"])
            m["stress_active_ann"] = fmean(_act(rs, bench)) * 12
            reg.record_trial(s.hypothesis_id, g, m, code)
            trials.append({"hid": s.hypothesis_id, "params": g, "active": act, "metrics": m})
    d = [t["active"] for t in trials]
    T = min(len(x) for x in d)
    d = [x[-T:] for x in d]
    rc, spa, rw = MT.white_reality_check(d, n_boot=n_boot), MT.hansen_spa(d, n_boot=n_boot), MT.romano_wolf(d, n_boot=n_boot)
    for t, w in zip(trials, rw):
        t["rw"] = w
    srs = [fmean(a) / pstdev(a) for a in d if pstdev(a)]
    var_sr = pstdev(srs) ** 2 if len(srs) > 1 else 0.0
    n_trials = len(trials) + extra_trials
    out = {"n_trials": n_trials, "white_rc": rc, "hansen_spa": spa, "window": [fam.p["months"][fam.start], fam.p["months"][-1]],
           "sealed_at": fam.p.get("sealed_at"), "benchmark": fam.bench_signal,
           "bench_dev": MX.summary(bench["net"], bench["rf"]),
           "trials": [{k: t[k] for k in ("hid", "params", "metrics", "rw")} for t in trials], "hypotheses": {}}
    for s in specs:
        grid = s.grid()
        wf = walk_forward(lambda g, i0, i1: fam.run(s.signal, g, i0, i1), grid, fam.start, fam.end)
        wfs = walk_forward(lambda g, i0, i1: fam.run(s.signal, g, i0, i1, stress=True), grid, fam.start, fam.end)
        bwf = fam.run(fam.bench_signal, {}, fam.start + 120, fam.end)
        act, sact = _act(wf, bwf), _act(wfs, bwf)
        dsr = deflated_sharpe(act, n_trials, var_sr)
        lo, hi = MX.block_bootstrap_ci(act)
        rwp = min(t["rw"]["p_adj"] for t in trials if t["hid"] == s.hypothesis_id)
        gates = {"romano_wolf_p_lt_0.10": rwp < 0.10, "dsr_ge_0.95": (dsr.get("dsr") or 0) >= 0.95,
                 "wf_active_ci90_lower_gt_0": lo > 0, "wf_active_stress_gt_0": fmean(sact) > 0}
        ok = all(gates.values())
        reg.record_verdict(s.hypothesis_id, "eligible_for_holdout_NOT_touched" if ok else "rejected_in_development",
                           {"failed_gates": [k for k, v in gates.items() if not v]})
        out["hypotheses"][s.hypothesis_id] = {
            "signal": s.signal, "pit_basis": s.pit_basis, "wf_window": [wf["months"][0], wf["months"][-1]],
            "wf_selections": [x["params"] for x in wf["selections"]],
            "wf": MX.summary(wf["net"], wf["rf"], bwf["net"], wf["turnover"]),
            "wf_active_ann_ci90": [lo * 12, hi * 12], "wf_stress_active_ann": fmean(sact) * 12, "dsr": dsr,
            "rw_p_adj_best": rwp, "gates": gates, "eligible": ok,
            "hit_by_horizon": {"1m": MX.hit_rate(act), "3m": block_hit(act, 3), "12m": block_hit(act, 12)},
            "_c": {"id": s.hypothesis_id, "family": fam.name, "net": wf["net"], "bench": bwf["net"], "mt_pass": gates["romano_wolf_p_lt_0.10"],
                   "dsr": dsr.get("dsr"), "stress_active_ann": fmean(sact) * 12, "holdout_passed": None,
                   "data_quality": 1.0 if s.pit_basis == "strict" else 0.7, "cost_bps": fam.bps, "horizon": "monthly",
                   "liquidity": "high"}}
    return out


def decide(fams: list) -> dict:
    cands = [h.pop("_c") for f in fams for h in f["hypotheses"].values()]
    ranked = DE.rank(cands)
    return {"ranked": ranked, "overall": DE.overall(ranked)}
