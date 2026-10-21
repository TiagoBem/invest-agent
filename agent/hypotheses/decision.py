"""Decision engine: ranks candidate opportunities on evidence, not point forecasts.

Per candidate (inputs: walk-forward OOS net returns + rf, benchmark returns, holdout outcome, multiple-testing result,
data quality, liquidity, cost, horizon) it computes an expected active-return INTERVAL (block bootstrap), downside
(5% ES, max drawdown), a 12-month scenario range (bootstrap 5/50/95% of cumulative active return) and correlation to
the other candidates (diversification). Decision per candidate:
  'candidate_for_paper_tracking' only if ALL gates pass: multiple-testing pass, deflated Sharpe >= 0.95, active CI90
  lower bound > 0 after base costs, positive after stress costs, locked holdout passed; otherwise
  'wait / do not invest' with the failed gates listed. Ranking never turns a failed candidate into a recommendation."""
import math
import random
from statistics import fmean, pstdev

from .metrics import block_bootstrap_ci, expected_shortfall, max_drawdown


def _corr(a, b):
    n = min(len(a), len(b))
    a, b = a[-n:], b[-n:]
    ma, mb = fmean(a), fmean(b)
    sa, sb = pstdev(a), pstdev(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (n * sa * sb) if sa and sb else 0.0


def scenario_range(active, months=12, n_boot=2000, block=6, seed=3):
    rng = random.Random(seed)
    n = len(active)
    out = []
    for _ in range(n_boot):
        path = []
        while len(path) < months:
            i = rng.randrange(0, max(1, n - block + 1))
            path += active[i:i + block]
        g = 1.0
        for x in path[:months]:
            g *= 1 + x
        out.append(g - 1)
    out.sort()
    return {"p05": out[int(0.05 * n_boot)], "p50": out[n_boot // 2], "p95": out[int(0.95 * n_boot) - 1]}


def evaluate(c: dict, others: list) -> dict:
    act = [a - b for a, b in zip(c["net"], c["bench"])]
    lo, hi = block_bootstrap_ci(act)
    gates = {
        "multiple_testing": bool(c.get("mt_pass")),
        "deflated_sharpe": (c.get("dsr") or 0) >= 0.95,
        "active_ci_lower_gt_0": lo > 0,
        "stress_costs_positive": (c.get("stress_active_ann") or -1) > 0,
        "holdout_passed": c.get("holdout_passed") is True,
    }
    failed = [k for k, ok in gates.items() if not ok]
    div = [abs(_corr(act, [a - b for a, b in zip(o["net"], o["bench"])])) for o in others if o["id"] != c["id"]]
    return {"id": c["id"], "family": c.get("family"),
            "expected_active_ann_ci90": [lo * 12, hi * 12], "active_ann_point": fmean(act) * 12,
            "es_5pct_monthly": expected_shortfall(c["net"]), "max_drawdown": max_drawdown(c["net"]),
            "scenario_12m_active": scenario_range(act), "uncertainty_ann": pstdev(act) * math.sqrt(12),
            "data_quality": c.get("data_quality"), "liquidity": c.get("liquidity"), "cost_bps": c.get("cost_bps"),
            "horizon": c.get("horizon"), "max_abs_corr_to_others": max(div) if div else None, "gates": gates,
            "decision": "candidate_for_paper_tracking" if not failed else "wait / do not invest",
            "failed_gates": failed}


def rank(candidates: list) -> list:
    """Score only orders candidates for review: lower CI bound per unit downside, penalised by data quality."""
    ev = [evaluate(c, candidates) for c in candidates]
    for e in ev:
        lo = e["expected_active_ann_ci90"][0]
        e["score"] = lo / max(1e-6, abs(e["es_5pct_monthly"])) * (e["data_quality"] or 0.5)
    ev.sort(key=lambda e: (e["decision"] != "candidate_for_paper_tracking", -e["score"]))
    return ev


def overall(ranked: list) -> str:
    ok = [e for e in ranked if e["decision"] == "candidate_for_paper_tracking"]
    return ("WAIT / DO NOT INVEST: no candidate passed every evidence gate" if not ok else
            f"{len(ok)} candidate(s) may enter PAPER tracking only (no real money; holdout is small)")
