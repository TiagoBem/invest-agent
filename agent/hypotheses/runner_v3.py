"""Runner v3: per-spec benchmarks and separate base/stress panels (theme-specific running costs). Builds on v2:
sealed panels, AuditedView, MT v2, no holdout access."""
from statistics import fmean, pstdev

from . import metrics as MX, multiple_testing_v2 as MT, engine_v2 as E2
from .engine import walk_forward
from .runner import block_hit
from .strategies import SIGNALS
from ..backtest.stats import deflated_sharpe


def bench_of(key):
    if key == "cash":
        return "fx_none", {}
    kind, rest = key.split(":", 1)
    if kind == "ew_themes":
        from .jkp import THEMES
        return "jkp_static", {"assets": [f"{rest}:{t}" for t in THEMES]}
    if kind == "ew_lowcost":                   # themes excluding the high-cost ones (STR, seasonality) — batch J2b
        from .jkp import THEMES
        return "jkp_static", {"assets": [f"{rest}:{t}" for t in THEMES if t not in ("short_term_reversal", "seasonality")]}
    if kind == "signal":                       # e.g. "signal:fx_carry_n2" (batch 2)
        return rest, {}
    if kind == "static":
        return "jkp_static", {"assets": [rest]}
    raise KeyError(key)


class Fam:
    def __init__(self, name, p_base, p_stress, assets, start, bps, sbps, hold=0.0, shold=0.0, rw_alpha=0.05):
        self.name, self.pb, self.ps, self.assets, self.start = name, p_base, p_stress, assets, start
        self.end = len(p_base["months"])
        self.bps, self.sbps, self.hold, self.shold, self.rw_alpha = bps, sbps, hold, shold, rw_alpha

    def run(self, sig, params, i0, i1, stress=False):
        p = self.ps if stress else self.pb
        return E2.backtest(p, self.assets, lambda a, i: p["ret"][a][i], lambda i: 0.0, SIGNALS[sig], params, i0, i1,
                           self.sbps if stress else self.bps, False, self.shold if stress else self.hold)


def _act(r, b):
    bm = dict(zip(b["months"], b["net"]))
    return [x - bm[m] for x, m in zip(r["net"], r["months"]) if m in bm], [m for m in r["months"] if m in bm]


def run_family(reg, fam: Fam, specs, code, n_boot=2000):
    trials = []
    for s in specs:
        bsig, bp = bench_of(s.benchmark)
        b, bs = fam.run(bsig, bp, fam.start, fam.end), fam.run(bsig, bp, fam.start, fam.end, True)
        for g in s.grid():
            r, rs = fam.run(s.signal, g, fam.start, fam.end), fam.run(s.signal, g, fam.start, fam.end, True)
            act, _ = _act(r, b)
            m = MX.summary(r["net"], r["rf"], b["net"], r["turnover"])
            m["stress_active_ann"] = fmean(_act(rs, bs)[0]) * 12
            reg.record_trial(s.hypothesis_id, g, m, code)
            trials.append({"hid": s.hypothesis_id, "params": g, "active": act, "metrics": m})
    T = min(len(t["active"]) for t in trials)
    d = [t["active"][-T:] for t in trials]
    rc, spa, rw = MT.white_reality_check(d, n_boot=n_boot), MT.hansen_spa(d, n_boot=n_boot), MT.romano_wolf(d, n_boot=n_boot)
    for t, w in zip(trials, rw):
        t["rw"] = w
    srs = [fmean(x) / pstdev(x) for x in d if pstdev(x)]
    var_sr = pstdev(srs) ** 2 if len(srs) > 1 else 0.0
    out = {"n_trials": len(trials), "white_rc": rc, "hansen_spa": spa, "T_common": T,
           "window": [fam.pb["months"][fam.start], fam.pb["months"][-1]], "sealed_at": fam.pb.get("sealed_at"),
           "trials": [{"hid": t["hid"], "params": {k: (v if not isinstance(v, list) or len(v) <= 4 else f"{len(v)} assets") for k, v in t["params"].items()},
                       "metrics": t["metrics"], "rw": t["rw"]} for t in trials], "units": []}
    # walk-forward per trial (single-point grids per unit so each trial is its own OOS series)
    for t in trials:
        s = next(x for x in specs if x.hypothesis_id == t["hid"])
        bsig, bp = bench_of(s.benchmark)
        g = t["params"]
        wf = walk_forward(lambda gg, i0, i1: fam.run(s.signal, gg, i0, i1), [g], fam.start, fam.end)
        wfs = walk_forward(lambda gg, i0, i1: fam.run(s.signal, gg, i0, i1, True), [g], fam.start, fam.end)
        bw, bws = fam.run(bsig, bp, fam.start + 120, fam.end), fam.run(bsig, bp, fam.start + 120, fam.end, True)
        act, months = _act(wf, bw)
        sact = _act(wfs, bws)[0]
        dsr = deflated_sharpe(act, len(trials), var_sr)
        lo, hi = MX.block_bootstrap_ci(act)
        pre = [a for a, m in zip(act, months) if m < "2005-01"]
        post = [a for a, m in zip(act, months) if m >= "2005-01"]
        gates = {"rw_p_lt_%.2f" % fam.rw_alpha: t["rw"]["p_adj"] < fam.rw_alpha, "dsr_ge_0.95": (dsr.get("dsr") or 0) >= 0.95,
                 "wf_ci90_lower_gt_0": lo > 0, "wf_stress_gt_0": fmean(sact) > 0}
        ok = all(gates.values())
        out["units"].append({"hid": t["hid"], "params": t_params(t), "wf_window": [months[0], months[-1]],
                             "wf_active_ann": fmean(act) * 12, "wf_active_ci90": [lo * 12, hi * 12],
                             "wf_stress_active_ann": fmean(sact) * 12, "wf_ir": (fmean(act) / pstdev(act) * 12 ** 0.5) if pstdev(act) else None,
                             "wf_mdd": MX.max_drawdown(act), "dsr": dsr.get("dsr"), "rw_p": t["rw"]["p_adj"],
                             "pre2005_ann": fmean(pre) * 12 if pre else None, "post2005_ann": fmean(post) * 12 if post else None,
                             "hit_1m_3m_12m": [MX.hit_rate(act), block_hit(act, 3), block_hit(act, 12)],
                             "gates": gates, "eligible": ok, "_net": act})
    for s in specs:
        us = [u for u in out["units"] if u["hid"] == s.hypothesis_id]
        reg.record_verdict(s.hypothesis_id, "eligible_for_holdout_NOT_touched" if any(u["eligible"] for u in us) else "rejected_in_development",
                           {"eligible_configs": [u["params"] for u in us if u["eligible"]],
                            "failed_gates_best": [k for k, v in max(us, key=lambda u: u["wf_active_ann"])["gates"].items() if not v]})
    return out


def t_params(t):
    return {k: (v if not isinstance(v, list) or len(v) <= 4 else f"{len(v)} assets") for k, v in t["params"].items()}
