#!/usr/bin/env python3
"""Run plan PX1-2026-10-21 on the development window only (registration was done before any return was computed:
commit 1033079). Results -> reports/study_PX1_2026-10-21.{json,md}; trials -> registry (development window)."""
import json, math, subprocess, sys
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.backtest.stats import deflated_sharpe
from agent.hypotheses import catalogue_px1 as C, pbo
from agent.hypotheses.multiple_testing_v2 import romano_wolf
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, px_monthly as M

AMENDED = ("H-EV3M", "H-EV4M")


def main(record=True, amend=False):
    """amend=True runs plan amendment PX1-2026-10-21-A1: H-EV3M/H-EV4M signals rebuilt point-in-time without the
    survival-to-next-10-K condition (M.corporate_pit); the other 12 trials are recomputed identically for the joint
    Romano-Wolf/PBO but only the 4 amended trials are recorded (as new trials, config signal='corporate_pit')."""
    P = M.Panel(last_month="2024-09")
    days = P.days
    corp = M.corporate_pit if amend else M.corporate_latest
    sig = {"ins": M.insider_clusters(days), "nt": M.nt_events(days), "bb": corp(days, "buyback_to_assets"),
           "iss": corp(days, "net_issuance_ln"), "sur": M.sur_latest(days, M.sur_series()),
           "mom": M.momentum(P), "rev": M.reversal(P)}
    trials = []
    for h in (1, 3, 6):
        trials.append(("H-EV1M", {"horizon_m": h}, lambda dl, h=h: M.event_portfolio(P, sig["ins"], h, +1, dl), h))
    for h in (1, 3, 6):
        trials.append(("H-NTM", {"horizon_m": h}, lambda dl, h=h: M.event_portfolio(P, sig["nt"], h, -1, dl), h))
    for q in (5, 10):
        trials.append(("H-EV3M", {"quantile": q}, lambda dl, q=q: M.event_portfolio(P, {d: set(sorted((k for k in v if k in P.elig[d]), key=lambda k: -v[k])[:max(1, len([k for k in v if k in P.elig[d]]) // q)]) for d, v in sig["bb"].items()}, 1, +1, dl), 1))
    for q in (5, 10):
        trials.append(("H-EV4M", {"quantile": q}, lambda dl, q=q: M.spread_portfolio(P, sig["iss"], q, -1, dl), 1))
    for q in (5, 10):
        trials.append(("H-SURM", {"quantile": q}, lambda dl, q=q: M.spread_portfolio(P, sig["sur"], q, +1, dl), 1))
    for q in (5, 10):
        trials.append(("H-MOMM", {"quantile": q}, lambda dl, q=q: M.spread_portfolio(P, sig["mom"], q, +1, dl), 1))
    for q in (5, 10):
        trials.append(("H-REVM", {"quantile": q}, lambda dl, q=q: M.spread_portfolio(P, sig["rev"], q, -1, dl), 1))
    assert len(trials) == C.PLAN["trials"]
    if amend:
        trials = [(h, {**c, "signal": "corporate_pit"} if h in AMENDED else c, f, l) for h, c, f, l in trials]
    res, base_series = [], []
    for hid, cfg, fn, lag in trials:
        s0 = fn(None); sd = fn(-0.30)
        b = M.net(s0, 25); st = M.net(s0, 50); dl = M.net(sd, 25)
        res.append({"hypothesis_id": hid, "config": cfg, "base": M.stats(b, lag), "stress_cost_50bps": M.stats(st, lag),
                    "stress_delist_m30": M.stats(dl, lag), "gross": M.stats([{**x, "active": x["gross"]} for x in s0], lag)})
        base_series.append({x["next"]: x["active"] for x in b})
    months = sorted(set().union(*[set(s) for s in base_series]))
    mat = [[s.get(m, 0.0) for m in months] for s in base_series]
    rw = romano_wolf(mat, n_boot=2000, mean_block=6)
    pb = pbo.cscv([[mat[j][t] for j in range(len(mat))] for t in range(len(months))], S=8)
    srs = [fmean(r) / pstdev(r) if pstdev(r) > 0 else 0 for r in mat]
    var_sr = pstdev(srs) ** 2
    for r, w, row in zip(res, rw, mat):
        r["romano_wolf"] = w
        r["dsr"] = deflated_sharpe(row, n_trials=len(mat), var_trial_sr_pp=var_sr)
        b, s1, s2 = r["base"], r["stress_cost_50bps"], r["stress_delist_m30"]
        ok = (b.get("mean_m", 0) > 0 and b.get("nw_t", 0) > 2 and w["p_adj"] < 0.05 and (b.get("half1_mean_m") or 0) > 0
              and (b.get("half2_mean_m") or 0) > 0 and s1.get("mean_m", 0) > 0 and s1.get("nw_t", 0) > 2
              and s2.get("mean_m", 0) > 0 and s2.get("nw_t", 0) > 2)
        r["verdict_dev"] = "SUPPORTED-in-dev" if ok else "NOT SUPPORTED"
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = {"generated": datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds"), "plan": C.PLAN["plan_id"], "code": code,
           "panel": {"month_ends": len(days), "first": days[0], "last": days[-1], **dict(P.stats)}, "pbo": pb, "trials": res}
    if amend:
        out["plan"] = C.PLAN["plan_id"] + "-A1"
    (ROOT / ("reports/study_PX1A1_2026-10-21.json" if amend else "reports/study_PX1_2026-10-21.json")).write_text(json.dumps(out, indent=1, default=str))
    if record:
        if amend:
            res = [r for r in res if r["hypothesis_id"] in AMENDED]
        reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
        for r in res:
            reg.record_trial(r["hypothesis_id"], r["config"], {k: r[k] for k in ("base", "stress_cost_50bps", "stress_delist_m30", "romano_wolf", "verdict_dev")}, code)
        for hid in sorted({r["hypothesis_id"] for r in res}):
            vs = [r["verdict_dev"] for r in res if r["hypothesis_id"] == hid]
            reg.record_verdict(hid, "SUPPORTED-in-dev" if "SUPPORTED-in-dev" in vs else "NOT SUPPORTED",
                               {"plan": out["plan"], "pbo": pb.get("pbo"), "configs": [r["config"] for r in res if r["hypothesis_id"] == hid]})
    return out


if __name__ == "__main__":
    o = main(record="--no-record" not in sys.argv, amend="--amend-a1" in sys.argv)
    print(json.dumps(o["panel"]), "PBO", o["pbo"].get("pbo"))
    for r in o["trials"]:
        b = r["base"]
        print(f'{r["hypothesis_id"]:8s} {json.dumps(r["config"]):18s} n={b.get("n")} ann={b.get("ann", 0):+.3%} t={b.get("nw_t", 0):+.2f} '
              f'h1={b.get("half1_mean_m") or 0:+.4f} h2={b.get("half2_mean_m") or 0:+.4f} RWp={r["romano_wolf"]["p_adj"]:.3f} '
              f'dl_t={r["stress_delist_m30"].get("nw_t", 0):+.2f} c50_t={r["stress_cost_50bps"].get("nw_t", 0):+.2f} gross={r["gross"].get("ann",0):+.3%} {r["verdict_dev"]}')
