"""Offline Westworld analyses (D-155). Read-only on the lived run; writes only under studies/historical_sim/offline/.

1. QNT momentum, recalibrated (audit item 16): the rule-QNT row (ROLE_QNT) had the best P&L of every alternative
   (+0.034, t=1.89) but the worst Brier (t=+1.81): some direction signal, badly calibrated. Here its p goes through
   the same PIT histogram recalibration as ACTUAL_RECAL (backtest.recal_p; map fitted only on outcomes whose print
   was revealed on or before the made-day). Offline alternative ONLY: nothing is promoted; promotion would need
   BSS > 0, HAC better and n >= 30 AND a multiple-testing correction (this is the 13th+ alternative tried), plus a
   decision-log entry.
2. Costs and slippage (audit item 15) for FUTURE days only: config/westworld_costs.json fixes `cutover` = the last
   lived day when the model was switched on (2016-03-15). Days after the cutover get net P&L next to the gross P&L;
   days up to the cutover stay gross (lived days are never rewritten). Costs are per round trip of the traded
   vehicle, in bps of notional: |w| x cost.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIVED = ROOT / "studies" / "historical_sim" / "advanced_lived"
OUT = ROOT / "studies" / "historical_sim" / "offline"


def _rows(lived: Path):
    for line in (lived / "lessons.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        for s in r.get("settled") or []:
            st = ((s.get("backtest") or {}).get("strategies")) or {}
            if s.get("status") == "scored" and "ROLE_QNT" in st and "ACTUAL" in st:
                yield s


def _ret(st: dict) -> float | None:
    for k in ("ROLE_QNT", "ACTUAL", "ACTUAL_CAP", "BASE_M0_RECAL"):
        r = st.get(k) or {}
        if r.get("w") and r.get("pnl") is not None:
            return float(r["pnl"]) / float(r["w"])
    return None


def hac_t(d):
    n = len(d)
    if n < 3:
        return None
    m = sum(d) / n
    e = [x - m for x in d]
    lag = int(4 * (n / 100.0) ** (2 / 9))
    s = sum(x * x for x in e) / n
    for k in range(1, lag + 1):
        s += 2 * (1 - k / (lag + 1)) * sum(e[i] * e[i - k] for i in range(k, n)) / n
    return None if s <= 0 else m / math.sqrt(s / n)


def qnt_recal(lived: Path = LIVED) -> dict:
    from scripts.historical_sim import backtest as BT
    rows = sorted(_rows(lived), key=lambda s: (s["made_day"], s["series"]))
    maps: dict = {}
    pending: list = []  # outcomes not yet revealed at the current made-day
    res = {}
    for s in rows:
        ser = s["series"]
        # fold every outcome whose print was revealed by this made-day
        keep = []
        for o in pending:
            if o["obs"] <= s["made_day"]:
                BT.recal_update(maps.setdefault(o["series"], BT.recal_blank()), {"ROLE_QNT": o["p"]}, o["up"], o["obs"])
            else:
                keep.append(o)
        pending = keep
        st = s["backtest"]["strategies"]
        p = float(st["ROLE_QNT"]["p"])
        q, fitted = BT.recal_p(maps.get(ser), "ROLE_QNT", p, s["made_day"])
        y = 1.0 if s["up"] else 0.0
        ret = _ret(st)
        w = BT._rsk(q, 0.0)
        row = res.setdefault(ser, {"b_q": [], "b_act": [], "b_base": [], "b_flat": [], "pnl_q": [], "pnl_act": [],
                                   "fitted": 0})
        row["fitted"] += int(fitted)
        row["b_q"].append((q - y) ** 2)
        row["b_act"].append(float(st["ACTUAL"]["brier"]))
        row["b_base"].append(float((st.get("BASE_M0_RECAL") or st["BASE_M0"])["brier"]))
        row["b_flat"].append(0.25)
        if ret is not None and st["ACTUAL"].get("pnl") is not None:
            row["pnl_q"].append(w * ret)
            row["pnl_act"].append(float(st["ACTUAL"]["pnl"]))
        pending.append({"series": ser, "p": p, "up": s["up"], "obs": s.get("obs") or s["made_day"]})
    out = {}
    for ser, r in sorted(res.items()):
        n = len(r["b_q"])
        d_act = [a - b for a, b in zip(r["b_q"], r["b_act"])]
        d_base = [a - b for a, b in zip(r["b_q"], r["b_base"])]
        dp = [a - b for a, b in zip(r["pnl_q"], r["pnl_act"])]
        bq, bf = sum(r["b_q"]) / n, 0.25
        t_act, t_base, t_p = hac_t(d_act), hac_t(d_base), hac_t(dp)
        out[ser] = {"n": n, "fitted": r["fitted"], "brier": round(bq, 5), "bss_vs_half": round(1 - bq / bf, 5),
                    "brier_actual": round(sum(r["b_act"]) / n, 5), "brier_base_recal": round(sum(r["b_base"]) / n, 5),
                    "t_hac_vs_actual": None if t_act is None else round(t_act, 2),
                    "t_hac_vs_base_recal": None if t_base is None else round(t_base, 2),
                    "pnl_minus_actual": round(sum(dp), 5), "t_hac_pnl": None if t_p is None else round(t_p, 2),
                    "verdict_vs_base_recal": ("better" if t_base is not None and t_base <= -2 and n >= 30 else
                                              "worse" if t_base is not None and t_base >= 2 else "not_demonstrated")}
    return {"alternative": "QNT_MOMENTUM_RECAL", "offline_only": True, "series": out,
            "multiple_testing_note": "at least 13 alternatives have been scored on this run; a single |t|>=2 is not "
                                     "promotion evidence without a Holm/BH correction"}


def costs(lived: Path = LIVED, cfg_path: Path = ROOT / "config" / "westworld_costs.json") -> dict:
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cut = cfg["cutover"]
    agg = {}
    for s in _rows(lived):
        st = s["backtest"]["strategies"]["ACTUAL"]
        if st.get("pnl") is None:
            continue
        ser = s["series"]
        c = cfg["round_trip_bps"].get(ser, cfg["round_trip_bps"]["default"]) / 1e4
        a = agg.setdefault(ser, {"pre_n": 0, "pre_gross": 0.0, "post_n": 0, "post_gross": 0.0, "post_cost": 0.0})
        if s["made_day"] <= cut:
            a["pre_n"] += 1
            a["pre_gross"] += float(st["pnl"])
        else:
            a["post_n"] += 1
            a["post_gross"] += float(st["pnl"])
            a["post_cost"] += abs(float(st.get("w") or 0.0)) * c
    for a in agg.values():
        a["post_net"] = a["post_gross"] - a["post_cost"]
        for k in list(a):
            if isinstance(a[k], float):
                a[k] = round(a[k], 6)
    return {"cutover": cut, "rule": "net = gross - |w| x round-trip cost, only for made-days after the cutover; "
                                    "lived days up to the cutover stay gross and are never rewritten",
            "round_trip_bps": cfg["round_trip_bps"], "series": agg}


def net_pnl(series: str, w: float, ret: float, made_day: str, cfg: dict) -> tuple[float, float]:
    """Hook for the runner after its next clean restart: (gross, net) for one settled bet."""
    gross = w * ret
    if made_day <= cfg["cutover"]:
        return gross, gross
    c = cfg["round_trip_bps"].get(series, cfg["round_trip_bps"]["default"]) / 1e4
    return gross, gross - abs(w) * c


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    rep = {"qnt_momentum_recal": qnt_recal(), "costs": costs()}
    if a.write:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "d155_offline.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
