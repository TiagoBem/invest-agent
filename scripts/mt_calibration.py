#!/usr/bin/env python3
"""Size check of the multiple-testing implementations under simulated nulls (batch-1 audit).
Null A: K=12 iid N(0,1) differentials, T=240 (all nulls true, mean exactly 0).
Null B: K=12 AR(1) phi=0.3 with cross-correlation 0.5 (dependence like real strategy families).
Reports rejection rates at 5% / 10% for White RC, SPA(c), RW (any rejection = FWER), and DSR>=0.95 for the best of K."""
import json, math, random, sys
from pathlib import Path
from statistics import fmean, pstdev
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import importlib; MT = importlib.import_module("agent.hypotheses." + (sys.argv[2] if len(sys.argv) > 2 else "multiple_testing"))
from agent.backtest.stats import deflated_sharpe

def sim(kind, rng, K=12, T=240):
    if kind == "iid":
        return [[rng.gauss(0, 1) for _ in range(T)] for _ in range(K)]
    out = [[0.0] * T for _ in range(K)]
    prev = [0.0] * K
    for t in range(T):
        f = rng.gauss(0, 1)
        for k in range(K):
            e = math.sqrt(0.5) * f + math.sqrt(0.5) * rng.gauss(0, 1)
            prev[k] = 0.3 * prev[k] + math.sqrt(1 - 0.09) * e
            out[k][t] = prev[k]
    return out

def main(R=int(sys.argv[1]) if len(sys.argv) > 1 else 300, B=499):
    res = {}
    for kind in ("iid", "ar1_corr"):
        rng = random.Random(2026)
        c = {"rc05": 0, "rc10": 0, "spa05": 0, "spa10": 0, "rw05": 0, "rw10": 0, "dsr95": 0}
        for r in range(R):
            d = sim(kind, rng)
            rc = MT.white_reality_check(d, n_boot=B, seed=r)["p_value"]
            spa = MT.hansen_spa(d, n_boot=B, seed=r + 7)["p_value"]
            rw = min(x["p_adj"] for x in MT.romano_wolf(d, n_boot=B, seed=r + 13))
            srs = [fmean(x) / pstdev(x) for x in d]
            best = d[max(range(len(d)), key=lambda k: srs[k])]
            dsr = deflated_sharpe(best, len(d), pstdev(srs) ** 2)["dsr"]
            c["rc05"] += rc <= .05; c["rc10"] += rc <= .10; c["spa05"] += spa <= .05; c["spa10"] += spa <= .10
            c["rw05"] += rw <= .05; c["rw10"] += rw <= .10; c["dsr95"] += dsr >= .95
        res[kind] = {k: v / R for k, v in c.items()} | {"R": R, "n_boot": B}
        print(kind, res[kind], flush=True)
    # power check: one strategy with SR 0.25/month (~0.87 annual)
    rng = random.Random(7); hits = 0; R2 = max(50, R // 3)
    for r in range(R2):
        d = sim("iid", rng); d[0] = [x + 0.25 for x in d[0]]
        hits += min(x["p_adj"] for x in MT.romano_wolf(d, n_boot=B, seed=r)) <= .10
    res["power_rw10_sr0.25pp"] = hits / R2
    print("power", res["power_rw10_sr0.25pp"])
    (ROOT / "reports" / f"mt_calibration_2026-10-20{'_' + sys.argv[2] if len(sys.argv) > 2 else ''}.json").write_text(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
