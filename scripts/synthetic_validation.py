"""EXP-0001: multiple-testing demonstration on SYNTHETIC data (zero-drift random
walk, seeded). Declares the experiment, records every configuration tried, and
prints the disclosure + deflated Sharpe of the best trial. Not a strategy test.

Usage: .venv/bin/python scripts/synthetic_validation.py [--registry experiments/experiments.jsonl]
"""
import argparse
import json
import random
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.backtest import stats as ST                      # noqa: E402
from agent.backtest.costs import CostModel                  # noqa: E402
from agent.backtest.experiments import ExperimentRegistry   # noqa: E402
from agent.backtest.simulator import run                    # noqa: E402
from agent.core.observations import Observation             # noqa: E402
from agent.core.pit import PointInTimeStore                 # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", default="experiments/experiments.jsonl")
    a = ap.parse_args()
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rng = random.Random(20261019)
    n_is, n_oos = 500, 250
    cal = [f"{date(2020, 1, 1) + timedelta(days=i)}T21:00:00+00:00" for i in range(n_is + n_oos)]
    p = [100.0]
    for _ in range(len(cal) - 1):
        p.append(p[-1] * (1 + rng.gauss(0.0, 0.01)))
    obs = [Observation("SYN:A", "close", v, "USD", "USD", "daily", t, t, t, None, "synthetic", None) for t, v in zip(cal, p)]
    st = PointInTimeStore(obs)
    er = ExperimentRegistry(Path(a.registry))
    er.declare("EXP-0001", "On a zero-drift synthetic random walk, randomly-timed long/flat signals have no edge; "
               "the best of N in-sample trials will look good by chance.",
               "Best in-sample config must reach deflated Sharpe > 0.95 AND positive out-of-sample Sharpe to be called an edge.",
               [cal[0], cal[n_is - 1]], [cal[n_is], cal[-1]], "synthetic random walk, seed 20261019, sigma 1%/day", True)
    cm = CostModel(commission_bps=5, half_spread_bps=2, slippage_bps=3)
    res = {}
    for k in range(20):
        g = random.Random(1000 + k)
        r = run(st, cal[:n_is], ["SYN:A"], lambda v, t, w, g=g: {"SYN:A": g.choice([0.0, 1.0])}, cm)
        m = ST.summary(r)
        m["sharpe_pp"] = ST.sharpe(r.returns, ppy=1)
        res[k] = (m, r)
        er.record_run("EXP-0001", {"signal": "random long/flat", "seed": 1000 + k, "costs_bps": 10}, "in_sample",
                      {kk: m[kk] for kk in ("sharpe", "sharpe_pp", "total_return", "max_drawdown", "turnover_ann", "n_periods")},
                      head)
    best = max(res, key=lambda k: res[k][0]["sharpe_pp"])
    dsc = er.disclosure("EXP-0001")
    dsr = ST.deflated_sharpe(res[best][1].returns, dsc["n_trials"], dsc["var_trial_sharpe_pp"])
    g = random.Random(1000 + best)
    oos = run(st, cal[n_is - 1:], ["SYN:A"], lambda v, t, w, g=g: {"SYN:A": g.choice([0.0, 1.0])}, cm)
    mo = ST.summary(oos)
    mo["sharpe_pp"] = ST.sharpe(oos.returns, ppy=1)
    er.record_run("EXP-0001", {"signal": "random long/flat", "seed": 1000 + best, "costs_bps": 10}, "out_of_sample",
                  {kk: mo[kk] for kk in ("sharpe", "sharpe_pp", "total_return", "max_drawdown", "turnover_ann", "n_periods")}, head)
    out = {"best_seed": 1000 + best, "best_in_sample_sharpe_ann": res[best][0]["sharpe"],
           "deflated_sharpe": dsr["dsr"], "n_trials_disclosed": er.disclosure("EXP-0001")["n_trials"],
           "out_of_sample_sharpe_ann": mo["sharpe"],
           "edge_claimed": bool(dsr["dsr"] and dsr["dsr"] > 0.95 and mo["sharpe"] and mo["sharpe"] > 0)}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
