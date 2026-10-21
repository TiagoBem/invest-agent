#!/usr/bin/env python3
"""Evidence for reports/batch1_audit_2026-10-20.md (read-only w.r.t. the registry; nothing is re-recorded)."""
import json, math, sys
from pathlib import Path
from statistics import fmean, pstdev
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue, data as D1, data_v2 as V, metrics as MX, engine_v2 as E2
from agent.hypotheses.engine import LookAhead, backtest
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.runner import Universe, current_complete, HOLDOUT_MONTHS
from agent.hypotheses.strategies import SIGNALS
from agent.studies import STUDIES_BASE

out = {}
reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
E = reg.entries()
out["registry"] = {"ok": reg.verify().ok, "entries": len(E),
                   "holdout_touch_records": sum(e["record_type"] in ("holdout_touch", "holdout_result") for e in E),
                   "trial_windows": sorted({e["window"] for e in E if e["record_type"] == "trial"}),
                   "record_types": sorted({e["record_type"] for e in E})}

# 1. holdout independence: re-run batch-1 trials on panels physically truncated at the development end
bp = D1.bond_panel(D1.load_treasury()); fxp = D1.fx_panel(D1.load_fx(), D1.load_policy())
be, fe = current_complete(bp["months"], "2026-10"), current_complete(fxp["months"], "2026-10")
bps_, fxs = V.seal(bp, be - HOLDOUT_MONTHS), V.seal(fxp, fe - HOLDOUT_MONTHS)
U = {"rates_duration": Universe("rates_duration", bps_, ["2Yr", "10Yr"], lambda a, i: bps_["ret"][a][i], lambda i: bps_["cash"][i], True, 40, be - 24, be - 24, "bh_10y"),
     "fx": Universe("fx", fxs, list(D1.FX_CCY), lambda a, i: fxs["rx"][a][i], lambda i: fxs["eur_cash"][i], False, 62, fe - 24, fe - 24, "fx_none")}
rec = {(e["hypothesis_id"], json.dumps(e["config"], sort_keys=True)): e["metrics"] for e in E if e["record_type"] == "trial"}
same, diff = 0, []
for s in catalogue.BATCH1:
    u = U[s.family]; bps = s.est_costs["bps_per_unit_turnover"]
    bench = u.run(u.bench_signal, {}, u.start, u.dev_end, bps)
    for g in s.grid():
        r = u.run(s.signal, g, u.start, u.dev_end, bps)
        m = MX.summary(r["net"], r["rf"], bench["net"], r["turnover"])
        o = rec[(s.hypothesis_id, json.dumps(g, sort_keys=True))]
        if all(abs((m[k] or 0) - (o[k] or 0)) < 1e-12 for k in ("ann_return", "sharpe", "active_ann", "max_drawdown")):
            same += 1
        else:
            diff.append([s.hypothesis_id, g])
out["holdout_independence"] = {"trials_recomputed_on_sealed_panels": same + len(diff), "identical": same, "different": diff,
                               "sealed_at": {"rates": bps_["sealed_at"], "fx": fxs["sealed_at"]}}

# 2. PIT audit of the batch-1 access pattern (lag 0 = v1 semantics) with availability timestamps
tr = V.load_treasury_all(); b2 = V.bond_panel(tr)
f0 = V.fx_panel(D1.load_fx(), D1.load_policy(), rate_lag=0)
pit = {}
for s in catalogue.BATCH1:
    p = b2 if s.family == "rates_duration" else f0
    assets = ["2Yr", "10Yr"] if s.family == "rates_duration" else list(D1.FX_CCY)
    ar = (lambda a, i, p=p: p["ret"][a][i]) if s.family == "rates_duration" else (lambda a, i, p=p: p["rx"][a][i])
    cr = (lambda i, p=p: p["cash"][i]) if s.family == "rates_duration" else (lambda i, p=p: p["eur_cash"][i])
    start = 40 if s.family == "rates_duration" else 62
    end = p["months"].index("2024-10")
    viol, first = 0, None
    for g in s.grid():
        n0 = E2.STATS["violations"]
        try:
            E2.backtest(p, assets, ar, cr, SIGNALS[s.signal], g, start, end, 0, s.family == "rates_duration")
        except LookAhead as e:
            first = first or str(e)
        viol += E2.STATS["violations"] - n0
    pit[s.hypothesis_id] = {"trials_with_violation": viol, "first": first}
out["pit_batch1_access_pattern"] = pit
out["pit_checks_total"] = E2.STATS["checks"]

# 3. bond approximation error (development months only)
dev = b2["months"].index("2024-10")
be2 = {}
for t in ("10Yr", "2Yr"):
    a = [(x, y) for x, y in zip(b2["ret"][t][1:dev], b2["ret_v1"][t][1:dev]) if x is not None and y is not None]
    d = [x - y for x, y in a]
    be2[t] = {"n": len(a), "mean_diff_ann": fmean(d) * 12, "rmse_monthly": math.sqrt(fmean([x * x for x in d])),
              "max_abs_monthly": max(map(abs, d)), "exact_mean_ann": fmean([x for x, _ in a]) * 12, "v1_mean_ann": fmean([y for _, y in a]) * 12}
out["bond_v1_vs_exact"] = be2

# 4. FX: v1 vs v2 excess returns, inversion check
f1 = V.fx_panel(D1.load_fx(), D1.load_policy(), rate_lag=1)
fxd = {}
for c in D1.FX_CCY:
    a = [(x, y) for x, y in zip(f1["rx"][c][:fe - 24], fxp["rx"][c][:fe - 24]) if x is not None and y is not None]
    d = [x - y for x, y in a]
    fxd[c] = {"n": len(a), "mean_diff_ann": fmean(d) * 12, "max_abs_monthly": max(map(abs, d))}
out["fx_v1_vs_v2"] = fxd
# EUR/USD 1.10 -> 1.00 (USD appreciates 10%), zero rates: holding USD must gain +10%
out["fx_inversion_check"] = {"S0": 1.10, "S1": 1.00, "rx": 1.10 / 1.00 - 1, "expected_sign": "+ (USD appreciated)"}
mt = ROOT / "reports/mt_calibration_2026-10-20.json"
out["mt_calibration"] = json.loads(mt.read_text()) if mt.exists() else "pending"
(ROOT / "reports/batch1_audit_evidence_2026-10-20.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str)[:6000])
