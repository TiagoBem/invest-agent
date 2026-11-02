"""Model-only volatility questions with Brier skill score reporting (D-144, plan item S5, first step).

Questions (binary, one forecast per observation day, scored on the next observation):
  ust10y_vol   next |change| of the 10y Treasury par yield > median |change| of the trailing 250 changes
  eurusd_vol   next |log return| of the ECB EURUSD reference rate > median |log return| of the trailing 250

Point-in-time construction:
  * The threshold and the features at day t use only changes observed at or before t.
  * The learner is an online logistic regression with fixed hyper-parameters (LR, L2) chosen before any
    evaluation; the forecast for day t uses weights updated only on labels already revealed (rows < t).
  * The reference forecast is the expanding PIT climatology: the share of revealed labels before t
    (0.5 until MIN_CLIM labels exist). BSS = 1 - Brier(model) / Brier(climatology).
  * Paired loss difference vs climatology: `better` / `worse` only with |t| >= 2 and n >= 30
    (same rule as the D-143 backtest); otherwise `not_demonstrated`.

No host tokens: the forecasts are tool-printed by this module. Read-only on the corpus; with --write it
writes <root>/backtest/VOL_QUESTIONS.md and vol_questions.json only. It never touches lessons, decisions or
state of a lived or rule tree. A lower raw Brier on these questions is not edge on direction; the headline
is BSS per question.

Usage: python3 -m scripts.historical_sim.vol_questions [--root lived] [--from 2000-01-03] [--through DAY] [--write]
--through defaults to the tree's checkpointed last_day (state.json).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    from .backtest import _t, _verdict
    from .brier_decompose import murphy
except ImportError:  # plain script
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.historical_sim.backtest import _t, _verdict  # type: ignore
    from scripts.historical_sim.brier_decompose import murphy  # type: ignore

VQ_VERSION = "hist-sim-vol-questions-1"
WINDOW = 250
EWMA_LAMBDA = 0.94
EWMA_SPAN = 60
WARMUP = 260
LR = 0.05
L2 = 1e-3
MIN_CLIM = 30
QUESTIONS = {
    "ust10y_vol": {"file": "ust_10y.json", "series": "UST:PAR:10Yr", "transform": "diff",
                   "doc": "next |Δ 10y par yield| > trailing-250 median |Δ|"},
    "eurusd_vol": {"file": "eurusd.json", "series": "FX:EURUSD", "transform": "logret",
                   "doc": "next |log Δ EURUSD| > trailing-250 median |log Δ|"},
}


def changes(points: list[tuple[str, float]], transform: str) -> list[tuple[str, float]]:
    """(obs, change) from consecutive observations sorted by obs; obs is the day the change is known."""
    pts = sorted((o, v) for o, v in points if v is not None)
    out = []
    for (_, a), (o, b) in zip(pts, pts[1:]):
        if transform == "logret":
            if a <= 0 or b <= 0:
                continue
            out.append((o, math.log(b / a)))
        else:
            out.append((o, b - a))
    return out


def rows(ch: list[tuple[str, float]]) -> list[dict]:
    """One row per forecast day t: features from changes <= t, label from change t+1."""
    d = [x for _, x in ch]
    out = []
    for t in range(WARMUP, len(d) - 1):
        ab = sorted(abs(x) for x in d[t - WINDOW + 1:t + 1])
        med = ab[len(ab) // 2] + 1e-12
        ew = 0.0
        for x in d[t - EWMA_SPAN:t + 1]:
            ew = EWMA_LAMBDA * ew + (1 - EWMA_LAMBDA) * x * x
        sd = math.sqrt(ew) + 1e-12
        out.append({"made": ch[t][0], "settle": ch[t + 1][0], "threshold": med,
                    "x": [1.0, math.log(sd / med), math.log(abs(d[t]) / med + 1e-3) / 5.0],
                    "y": 1 if abs(d[t + 1]) > med else 0})
    return out


def forecast(rs: list[dict]) -> list[dict]:
    """Online logistic and expanding climatology, both PIT (row t sees only labels of rows < t)."""
    w = [0.0] * len(rs[0]["x"]) if rs else []
    ys = 0
    out = []
    for i, r in enumerate(rs):
        z = sum(a * b for a, b in zip(w, r["x"]))
        p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
        c = ys / i if i >= MIN_CLIM else 0.5
        out.append({**r, "p": p, "clim": c})
        g = p - r["y"]
        w = [wi - LR * (g * xi + L2 * wi) for wi, xi in zip(w, r["x"])]
        ys += r["y"]
    return out


def score(fc: list[dict], lo: str, hi: str | None) -> dict:
    # scored only when the label is revealed by `hi` (the tree's clock), so nothing past the lived as-of is used
    sel = [r for r in fc if r["made"] >= lo and (hi is None or r["settle"] <= hi)]
    if not sel:
        return {"n": 0}
    n = len(sel)
    bm = [(r["p"] - r["y"]) ** 2 for r in sel]
    bc = [(r["clim"] - r["y"]) ** 2 for r in sel]
    diff = [a - b for a, b in zip(bm, bc)]
    t = _t(sum(diff), sum(x * x for x in diff), n)
    m = murphy([r["p"] for r in sel], [r["y"] for r in sel])
    brier, clim = sum(bm) / n, sum(bc) / n
    by_year: dict[str, list] = {}
    for r, a, b in zip(sel, bm, bc):
        by_year.setdefault(r["made"][:4], []).append((a, b))
    return {"n": n, "first": sel[0]["made"], "last": sel[-1]["made"], "brier": round(brier, 5),
            "brier_pit_climatology": round(clim, 5), "brier_half": 0.25,
            "bss_vs_pit_climatology": round(1 - brier / clim, 4) if clim else None,
            "bss_vs_half": round(1 - brier / 0.25, 4), "t_vs_climatology": None if t is None else round(t, 2),
            "verdict_vs_climatology": _verdict(t, n, True), "base_rate": round(m["base_rate"], 4),
            "rel": round(m["rel"], 5), "res": round(m["res"], 5), "sharpness": round(m["sharpness"], 4),
            "by_year": {y: {"n": len(v), "bss": round(1 - sum(a for a, _ in v) / sum(b for _, b in v), 4)}
                        for y, v in sorted(by_year.items()) if sum(b for _, b in v) > 0}}


def _load(cache: Path, q: dict) -> list[tuple[str, float]]:
    raw = json.loads((cache / "agg" / q["file"]).read_text(encoding="utf-8"))
    return [(r["obs"], r["value"]) for r in raw if r.get("value") is not None]


def run(cache: Path, lo: str, hi: str | None) -> dict:
    out = {}
    for name, q in QUESTIONS.items():
        fc = forecast(rows(changes(_load(cache, q), q["transform"])))
        out[name] = {"doc": q["doc"], **score(fc, lo, hi)}
    return out


def render_md(res: dict, meta: dict) -> str:
    L = ["# Model-only volatility questions (D-144)", "",
         f"- window: forecasts made from {meta['from']}, labels revealed through {meta['through']}; generated (Lisbon) {meta['generated_at_lisbon']}; {VQ_VERSION}",
         "- PIT: threshold, features and learner weights use only data observed before the label is revealed; "
         "reference = expanding PIT climatology. No host tokens.",
         "- `better`/`worse` vs climatology only with |t| >= 2 and n >= 30. BSS per question is the headline; "
         "a low raw Brier here is not edge on direction.", "",
         "| question | n | Brier | PIT climatology | BSS vs climatology | BSS vs 0.5 | t | verdict | base rate | REL | RES |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in res.items():
        if not r.get("n"):
            L.append(f"| {k} | 0 | | | | | | | | | |")
            continue
        L.append(f"| {k} | {r['n']} | {r['brier']:.5f} | {r['brier_pit_climatology']:.5f} | {r['bss_vs_pit_climatology']:+.4f} | "
                 f"{r['bss_vs_half']:+.4f} | {r['t_vs_climatology']} | {r['verdict_vs_climatology']} | {r['base_rate']:.3f} | "
                 f"{r['rel']:.5f} | {r['res']:.5f} |")
    L.append("")
    for k, r in res.items():
        if r.get("by_year"):
            L.append(f"- {k} BSS by year: " + ", ".join(f"{y} {v['bss']:+.3f}" for y, v in r["by_year"].items()))
    L += ["", "## Questions", ""] + [f"- `{k}`: {q['doc']}" for k, q in QUESTIONS.items()] + [""]
    return "\n".join(L)


def main(argv=None) -> int:
    try:
        from .export_role_expertise import LISBON, resolve_root
        from .load import CACHE
    except ImportError:
        from scripts.historical_sim.export_role_expertise import LISBON, resolve_root  # type: ignore
        from scripts.historical_sim.load import CACHE  # type: ignore
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="lived")
    ap.add_argument("--from", dest="lo", default="2000-01-03")
    ap.add_argument("--through", default=None)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    root = resolve_root(a.root)
    hi = a.through
    if hi is None:
        try:
            hi = json.loads((root / "state.json").read_text(encoding="utf-8")).get("last_day")
        except (OSError, ValueError):
            hi = None
    res = run(Path(a.cache or CACHE), a.lo, hi)
    meta = {"schema": "hist_sim_vol_questions/1", "version": VQ_VERSION, "root": str(root), "from": a.lo,
            "through": hi, "generated_at_lisbon": datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z"),
            "hyper": {"window": WINDOW, "ewma_lambda": EWMA_LAMBDA, "lr": LR, "l2": L2, "min_clim": MIN_CLIM}}
    md = render_md(res, meta)
    if a.write:
        out = root / "backtest"
        out.mkdir(parents=True, exist_ok=True)
        for name, text in (("vol_questions.json", json.dumps({**meta, "questions": res}, indent=1, sort_keys=True) + "\n"),
                           ("VOL_QUESTIONS.md", md + "\n")):
            tmp = out / (name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, out / name)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
