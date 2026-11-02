#!/usr/bin/env python3
"""Read-only Murphy decomposition of the lived counterfactual backtest (D-144).

Brier = reliability - resolution + uncertainty. Uncertainty is fixed by the question
(base rate), so on ~50/50 daily direction no forecaster can go materially below ~0.25
without real resolution. Reports per series and strategy: Brier, REL, RES, UNC,
Brier skill score vs expanding PIT climatology (base rate from outcomes settled
strictly before each made-day), and sharpness (RMS of p-0.5).

Usage: python3 -m scripts.historical_sim.brier_decompose [--root lived] [--write]
Writes only advanced_lived/backtest/BRIER_DECOMPOSITION.md (+ .json) with --write.
"""
import argparse, collections, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TREES = {"lived": ROOT / "studies/historical_sim/advanced_lived"}


def murphy(ps, ys, nb=10):
    n = len(ps); yb = sum(ys) / n
    bins = collections.defaultdict(list)
    for p, y in zip(ps, ys):
        bins[min(int(p * nb), nb - 1)].append((p, y))
    rel = sum(len(b) * (sum(p for p, _ in b) / len(b) - sum(y for _, y in b) / len(b)) ** 2 for b in bins.values()) / n
    res = sum(len(b) * (sum(y for _, y in b) / len(b) - yb) ** 2 for b in bins.values()) / n
    bs = sum((p - y) ** 2 for p, y in zip(ps, ys)) / n
    sharp = (sum((p - 0.5) ** 2 for p in ps) / n) ** 0.5
    return {"n": n, "brier": bs, "rel": rel, "res": res, "unc": yb * (1 - yb), "base_rate": yb, "sharpness": sharp}


def pit_climatology(rows):
    """Brier of the expanding base rate known at each made-day (outcomes settled before it)."""
    out = []; settled = []
    for r in sorted(rows, key=lambda r: r["made_day"]):
        known = [y for d, y in settled if d < r["made_day"]]
        p = sum(known) / len(known) if len(known) >= 30 else 0.5
        y = 1 if r["up"] else 0
        out.append((p - y) ** 2); settled.append((r["settle_day"], y))
    return sum(out) / len(out) if out else None


def analyse(rows):
    res = {}
    groups = {"ALL": rows}
    for r in rows:
        groups.setdefault(r["series"], []).append(r)
    for g, R in groups.items():
        ys = [1 if r["up"] else 0 for r in R]
        clim = pit_climatology(R)
        strategies = sorted(R[0]["backtest"]["strategies"])
        res[g] = {"pit_climatology_brier": clim, "strategies": {}}
        for k in strategies:
            ps = [r["backtest"]["strategies"][k]["p"] for r in R]
            m = murphy(ps, ys)
            m["bss_vs_pit_climatology"] = 1 - m["brier"] / clim if clim else None
            res[g]["strategies"][k] = m
    return res


def to_md(res, n):
    L = ["# Brier decomposition of the lived counterfactual backtest (D-144)", "",
         f"- outcomes: {n}; read-only over `backtest/counterfactual.jsonl`.",
         "- Brier = REL - RES + UNC. UNC is set by the question; only RES (real signal) and REL (calibration) are controllable.",
         "- BSS > 0 means better than the base rate known at the time (PIT expanding climatology).", ""]
    for g, v in res.items():
        L += [f"## {g} (PIT climatology Brier {v['pit_climatology_brier']:.5f})", "",
              "| strategy | n | Brier | REL | RES | UNC | BSS | sharpness |", "|---|---|---|---|---|---|---|---|"]
        for k, m in sorted(v["strategies"].items(), key=lambda kv: kv[1]["brier"]):
            L.append(f"| {k} | {m['n']} | {m['brier']:.5f} | {m['rel']:.5f} | {m['res']:.5f} | {m['unc']:.5f} | {m['bss_vs_pit_climatology']:+.4f} | {m['sharpness']:.4f} |")
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", default="lived"); ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    bt = TREES[a.root] / "backtest"
    rows = [json.loads(l) for l in open(bt / "counterfactual.jsonl") if l.strip()]
    rows = [r for r in rows if "backtest" in r and "strategies" in r["backtest"]]
    res = analyse(rows); md = to_md(res, len(rows))
    if a.write:
        (bt / "BRIER_DECOMPOSITION.md").write_text(md + "\n")
        (bt / "brier_decomposition.json").write_text(json.dumps(res, indent=1, sort_keys=True))
    print(md)


if __name__ == "__main__":
    main()
