#!/usr/bin/env python3
"""Run plan PX2-2026-10-21 (registered in commit 96bc7a5 before any dev-window result) on the development window only."""
import json, math, subprocess, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue_px2 as C
from agent.hypotheses.multiple_testing_v2 import romano_wolf
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE
from agent.studies.factor_timing import nw_t
from agent.views import market_data as MD

END = "2024-09-30"


def crypto_trial(sym, n, bps):
    s = [(d, p) for d, p in MD.binance_daily((sym,))[sym] if d <= END]
    assert s[-1][0] <= END
    px = [p for _, p in s]
    by_m = defaultdict(lambda: [0.0, 0.0, 0])   # month -> [timed log-ish sum, bh sum, switches]
    pos_prev = None
    for i in range(n, len(s) - 1):
        sma = fmean(px[i - n + 1:i + 1])
        pos = 1 if px[i] > sma else 0
        r = px[i + 1] / px[i] - 1
        sw = 1 if (pos_prev is not None and pos != pos_prev) else 0
        pos_prev = pos
        m = s[i + 1][0][:7]
        by_m[m][0] += pos * r - sw * bps / 1e4
        by_m[m][1] += r
        by_m[m][2] += sw
    return [{"month": m, "active": v[0] - v[1], "timed": v[0], "bh": v[1], "switches": v[2]} for m, v in sorted(by_m.items())]


def etf_trial(n, bps):
    ms, _ = MD.iex_monthly()
    per = defaultdict(list)
    for sym, ser in ms.items():
        ser = [(d, p) for d, p in ser if d <= END]
        for i in range(n, len(ser) - 1):
            sma = fmean(p for _, p in ser[i - n + 1:i + 1])
            pos = 1 if ser[i][1] > sma else 0
            prev = 1 if ser[i - 1][1] > fmean(p for _, p in ser[i - n:i]) else 0
            r = ser[i + 1][1] / ser[i][1] - 1
            if abs(r) > 0.6:      # IEX split artefacts (ETF splits are rare; flagged and excluded)
                continue
            sw = int(pos != prev)
            per[ser[i + 1][0][:7]].append((pos * r - sw * bps / 1e4, r, sw))
    return [{"month": m, "active": fmean(a - b for a, b, _ in v), "timed": fmean(a for a, _, _ in v), "bh": fmean(b for _, b, _ in v),
             "switches": sum(s for *_, s in v)} for m, v in sorted(per.items())]


def stats(series):
    a = [x["active"] for x in series]
    t, b = [x["timed"] for x in series], [x["bh"] for x in series]
    def mdd(r):
        eq, pk, dd = 1.0, 1.0, 0.0
        for x in r:
            eq *= 1 + x; pk = max(pk, eq); dd = min(dd, eq / pk - 1)
        return dd
    sr = lambda r: fmean(r) / pstdev(r) * math.sqrt(12) if pstdev(r) > 0 else None  # noqa: E731
    h1 = [x["active"] for x in series if x["month"] <= "2021-03"]; h2 = [x["active"] for x in series if x["month"] > "2021-03"]
    return {"n": len(a), "active_ann": 12 * fmean(a), "nw_t": nw_t(a, 3), "half1": fmean(h1) if h1 else None, "half2": fmean(h2) if h2 else None,
            "sharpe_timed": sr(t), "sharpe_bh": sr(b), "mdd_timed": mdd(t), "mdd_bh": mdd(b), "switches": sum(x["switches"] for x in series)}


def main(record=True):
    trials = []
    for sym, hid in (("BTCUSDT", "H-CRY-TREND-BTC"), ("ETHUSDT", "H-CRY-TREND-ETH")):
        for n in (50, 100, 200):
            trials.append((hid, {"sma_days": n}, crypto_trial(sym, n, 10), crypto_trial(sym, n, 20)))
    for n in (6, 10, 12):
        trials.append(("H-ETF-TREND", {"sma_months": n}, etf_trial(n, 5), etf_trial(n, 10)))
    assert len(trials) == C.PLAN["trials"]
    months = sorted(set().union(*[{x["month"] for x in t[2]} for t in trials]))
    mat = [[{x["month"]: x["active"] for x in t[2]}.get(m, 0.0) for m in months] for t in trials]
    rw = romano_wolf(mat, n_boot=2000, mean_block=6)
    res = []
    for (hid, cfg, base, stress), w in zip(trials, rw):
        b, s = stats(base), stats(stress)
        ok = b["active_ann"] > 0 and b["nw_t"] > 2 and w["p_adj"] < 0.05 and (b["half1"] or 0) > 0 and (b["half2"] or 0) > 0 and s["nw_t"] > 2
        res.append({"hypothesis_id": hid, "config": cfg, "base": b, "stress_2x_cost": s, "romano_wolf": w, "verdict_dev": "SUPPORTED-in-dev" if ok else "NOT SUPPORTED"})
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = {"generated": datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds"), "plan": C.PLAN["plan_id"], "code": code, "trials": res}
    (ROOT / "reports/study_PX2_2026-10-21.json").write_text(json.dumps(out, indent=1))
    if record:
        reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
        for r in res:
            reg.record_trial(r["hypothesis_id"], r["config"], {k: r[k] for k in ("base", "stress_2x_cost", "romano_wolf", "verdict_dev")}, code)
        for hid in sorted({r["hypothesis_id"] for r in res}):
            vs = [r["verdict_dev"] for r in res if r["hypothesis_id"] == hid]
            reg.record_verdict(hid, "SUPPORTED-in-dev" if "SUPPORTED-in-dev" in vs else "NOT SUPPORTED", {"plan": C.PLAN["plan_id"]})
    return out


if __name__ == "__main__":
    o = main(record="--no-record" not in sys.argv)
    for r in o["trials"]:
        b = r["base"]
        print(f'{r["hypothesis_id"]:16s} {json.dumps(r["config"]):20s} n={b["n"]} active={b["active_ann"]:+.1%}/y t={b["nw_t"]:+.2f} RWp={r["romano_wolf"]["p_adj"]:.3f} '
              f'SR timed {b["sharpe_timed"]:.2f} vs B&H {b["sharpe_bh"]:.2f} MDD {b["mdd_timed"]:.0%} vs {b["mdd_bh"]:.0%} -> {r["verdict_dev"]}')
