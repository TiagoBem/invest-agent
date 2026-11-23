"""E1 study: HAR volatility learner vs the current (production) vol learner (plan E1-HARVOL-2026-11-23, D-179).

The plan, gates and features are frozen in `agent.hypotheses.catalogue_har_vol` (pre-registered in
experiments/hyp_graph/registry.jsonl before this module computed anything). Read-only on the free PIT cache
(`data-cache/historical_sim/agg`); every observation after the cutoff (2024-09-30) is dropped while parsing, so the
locked holdout 2024-10..2026-09 never reaches a computation. Uses the unchanged brier_levers learner (no edit to
hist-sim code).

  python3 -m agent.studies.har_vol register          # append the 10 trial specs to the D-177 registry (idempotent)
  python3 -m agent.studies.har_vol run --write       # graph run + report (reports/E1_HARVOL_2026-11-23.{md,json})
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

from agent.hypotheses import catalogue_har_vol as P
from agent.hypotheses import graph as G

REPO = Path(__file__).resolve().parents[2]


def _bl():
    from scripts.historical_sim import brier_levers as bl
    return bl


def _cache() -> Path:
    env = os.environ.get("INVEST_AGENT_HIST_CACHE")
    return Path(env) if env else REPO / "data-cache" / "historical_sim"


# ------------------------------------------------------------------ data (holdout never loaded)
def _pts(raw, cutoff: str) -> list[tuple[str, float]]:
    out = sorted((r["obs"], float(r["value"])) for r in raw if r.get("value") is not None and r["obs"] <= cutoff)
    assert not out or out[-1][0] <= cutoff
    return out


def load(cache: Path | None = None, cutoff: str = P.CUTOFF) -> dict:
    """Series and calendars with every date > cutoff dropped at parse time (asserted)."""
    agg = Path(cache or _cache()) / "agg"
    rd = lambda n: json.loads((agg / n).read_text(encoding="utf-8"))  # noqa: E731
    ext = rd("pit_ext.json")["series"]
    out = {"ust10y": _pts(rd("ust_10y.json"), cutoff), "eurusd": _pts(rd("eurusd.json"), cutoff),
           "ust2y": _pts(ext["ust2y"], cutoff), "usdjpy": _pts(ext["usdjpy"], cutoff)}
    d2 = dict(out["ust2y"])
    out["us2s10s"] = [(o, v - d2[o]) for o, v in out["ust10y"] if o in d2]
    fomc = sorted(r["decision"] for r in rd("fomc_calendar.json")["scheduled"] if r["decision"] <= cutoff)
    cpi = sorted({r["release"] for r in rd("cle_nowcast.json")["rows"] if r.get("release") and r["release"] <= cutoff})
    out["calendar"] = sorted(set(fomc) | set(cpi))
    out["calendar_meta"] = {"fomc_n": len(fomc), "cpi_n": len(cpi), "cpi_first": cpi[0] if cpi else None}
    out["data_max_date"] = max(v[-1][0] for k, v in out.items() if k in P.SERIES and v)
    assert out["data_max_date"] <= cutoff, "holdout guard"
    assert all(d <= cutoff for d in out["calendar"]), "holdout guard"
    return out


# ------------------------------------------------------------------ rows
def build_rows(pts: list[tuple[str, float]], logret: bool, h: int, calendar: list[str]) -> tuple[list, list]:
    """(prod_rows, har_rows): same made / settle / y, different x. Features use observations <= made only."""
    bl = _bl()
    obs = [o for o, _ in pts]
    v = [x for _, x in pts]
    ch = bl._chg(v, logret)  # ch[k] ends at obs[k+1]
    rv = [sum(x * x for x in ch[k - h + 1:k + 1]) for k in range(h - 1, len(ch))]  # rv[k-h+1] ends at obs[k+1]
    k0 = math.log(math.sqrt(2 / math.pi))
    cz = lambda z: max(-P.CLIP_Z, min(P.CLIP_Z, z))  # noqa: E731
    prod, har = [], []
    for t in range(bl.WINDOW + 70, len(v) - 1):
        if t + h >= len(v):
            break
        k = t - 1
        r = rv[max(0, k - (h - 1) - bl.WINDOW + 1):k - (h - 1) + 1]
        if len(r) < 100:
            continue
        m = sorted(r)[len(r) // 2] + 1e-18
        sd = bl._ewma_sd(ch, k)
        fut = sum(x * x for x in ch[t:t + h])
        base = {"made": obs[t], "settle": obs[t + h], "y": 1 if fut > m else 0}
        prod.append({**base, "x": [math.log(h * sd * sd / m), math.log(rv[k - h + 1] / m + 1e-6) / 3.0]})
        s = math.sqrt(m / h)
        e = P.EPS_FRAC * s
        xs = [cz(math.log((sum(abs(c) for c in ch[k - j + 1:k + 1]) / j + e) / s) - k0) for j in P.HAR_LAGS]
        sg = float((ch[k] > 0) - (ch[k] < 0))
        flag = float(bl.fomc_in_window(calendar, obs[t], h, include_made=False)) if calendar else 0.0
        har.append({**base, "x": xs + [sg, flag]})
    return prod, har


# ------------------------------------------------------------------ scoring
def _hac_t(d: list[float], lags: int | None = None) -> float | None:
    from agent.hypotheses.multiple_testing import _hac_sd
    n = len(d)
    if n < 3:
        return None
    m = sum(d) / n
    if all(abs(x - m) < 1e-15 for x in d):
        return 0.0
    return math.sqrt(n) * m / _hac_sd(d, lags=lags)


def blocks(d: list[float], h: int) -> list[float]:
    nb = len(d) // h
    return [sum(d[i * h:(i + 1) * h]) / h for i in range(nb)]


def window(fp: list[dict], fh: list[dict], lo: str, hi: str, h: int) -> dict:
    sel = [(a, b) for a, b in zip(fp, fh) if a["made"] >= lo and a["settle"] <= hi]
    n = len(sel)
    if not n:
        return {"n": 0}
    bp = [(a["p"] - a["y"]) ** 2 for a, _ in sel]
    bh = [(b["p"] - b["y"]) ** 2 for _, b in sel]
    bc = [(a["clim"] - a["y"]) ** 2 for a, _ in sel]
    d = [x - y for x, y in zip(bp, bh)]
    auto = int(4 * (n / 100) ** (2 / 9))
    bm = blocks(d, h)
    tb = _hac_t(bm)
    sp, sh, sc = sum(bp), sum(bh), sum(bc)
    return {"n": n, "first": sel[0][0]["made"], "last": sel[-1][0]["made"], "brier_prod": sp / n, "brier_har": sh / n,
            "brier_clim": sc / n, "bss_har_vs_prod": 1 - sh / sp if sp else None,
            "bss_prod_vs_clim": 1 - sp / sc if sc else None, "bss_har_vs_clim": 1 - sh / sc if sc else None,
            "row_hac_t": _hac_t(d, lags=max(auto, 2 * h)), "row_hac_lag": max(auto, 2 * h),
            "n_blocks": len(bm), "block_hac_t": tb, "base_rate": sum(a["y"] for a, _ in sel) / n,
            "_d": d, "_blocks": bm}


def evaluate_all(corpus: dict) -> dict:
    bl = _bl()
    res = {}
    for s, h in P.TRIALS:
        prod, har = build_rows(corpus[s], P.SERIES[s], h, corpus["calendar"])
        assert [r["made"] for r in prod] == [r["made"] for r in har]
        fp = bl.walk([dict(r) for r in prod], 2)
        fh = bl.walk([dict(r) for r in har], 5)
        res[(s, h)] = {"full": window(fp, fh, *P.FULL, h), "recent": window(fp, fh, *P.RECENT, h),
                       "n_rows_walked": len(prod)}
    return res


def candidates(res: dict, corpus: dict) -> list[G.Candidate]:
    out = []
    for s, h in P.TRIALS:
        r = res.get((s, h)) if res else None

        def ev(r=r, s=s):
            return {"d": r["recent"]["_blocks"], "sources": P.SOURCES[s] + P.CAL_SOURCES,
                    "data_max_date": corpus["data_max_date"], "cutoff": P.CUTOFF,
                    "holdout_touched": corpus["data_max_date"] > P.CUTOFF}
        out.append(G.Candidate(P.trial_id(s, h), "vol_learner", P.spec(s, h), ev))
    return out


def register(base: Path) -> int:
    return G.register(base, candidates({}, {"data_max_date": P.CUTOFF}))


def gates(res: dict, run: dict) -> dict:
    mt = run["multiple_testing"]
    total = mt["tried_total"]
    from statistics import NormalDist
    nd = NormalDist()
    p_all = {P.trial_id(s, h): 1 - nd.cdf(res[(s, h)]["recent"]["block_hac_t"] or 0.0) for s, h in P.TRIALS}
    holm_all = G.holm(p_all, max(total, len(p_all)))
    out = {}
    for s, h in P.TRIALS:
        tid = P.trial_id(s, h)
        rc, fu = res[(s, h)]["recent"], res[(s, h)]["full"]
        g = {"G1": (rc.get("bss_har_vs_prod") or 0) > 0, "G2": (rc.get("block_hac_t") or 0) >= 2.0,
             "G3": rc.get("n", 0) >= 30 and rc.get("n_blocks", 0) >= 30,
             "G4": mt["holm_adj_over_total"].get(tid, 1.0) < P.GRAPH_CFG["alpha"],
             "G5": tid in run["verified"], "G6": (fu.get("bss_har_vs_prod") or 0) > 0}
        out[tid] = {"gates": g, "holm_p_adj_all": holm_all[tid], "p_one_sided": p_all[tid],
                    "outcome": "PROMOTE-ELIGIBLE" if all(g.values()) else "NOT SUPPORTED"}
    return out


def _f(x, nd=4):
    return "n/a" if x is None else f"{x:+.{nd}f}"


def report(res: dict, run: dict, gt: dict, corpus: dict) -> tuple[str, dict]:
    rows = []
    for s, h in P.TRIALS:
        tid = P.trial_id(s, h)
        fu, rc = res[(s, h)]["full"], res[(s, h)]["recent"]
        rows.append({"trial": tid, "question": f"{s}_vol_{h}d",
                     "full": {k: v for k, v in fu.items() if not k.startswith("_")},
                     "recent": {k: v for k, v in rc.items() if not k.startswith("_")}, **gt[tid]})
    lines = [f"# E1 HAR-vol vs current vol learner ({P.PLAN_ID}, D-179)", "",
             f"Run `{run['run_id']}` ({run['finished_utc']} UTC). Data cut at {P.CUTOFF} while parsing (max date used "
             f"{corpus['data_max_date']}); locked holdout {P.HOLDOUT[0]}..{P.HOLDOUT[1]} never loaded. Calendar: "
             f"{corpus['calendar_meta']}. Trials logged in the D-177 ledger: {run['tried_total']} (Holm m).", "",
             "BSS = 1 - Brier_HAR / Brier_PROD (positive = HAR better). t = HAC t of d = B_PROD - B_HAR "
             "(RECENT: block means of H rows, the graph statistic; FULL: row level, lag max(auto, 2H)).", "",
             "| question | FULL n | FULL BSS vs PROD | FULL t | RECENT n (blocks) | RECENT BSS vs PROD | RECENT block t | "
             "PROD BSS vs clim (RECENT) | Holm p | G1 G2 G3 G4 G5 G6 | outcome |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        fu, rc, g = r["full"], r["recent"], r["gates"]
        lines.append(f"| {r['question']} | {fu['n']} | {_f(fu['bss_har_vs_prod'])} | {_f(fu['row_hac_t'], 2)} | "
                     f"{rc['n']} ({rc['n_blocks']}) | {_f(rc['bss_har_vs_prod'])} | {_f(rc['block_hac_t'], 2)} | "
                     f"{_f(rc['bss_prod_vs_clim'])} | {r['holm_p_adj_all']:.3g} | "
                     f"{' '.join('Y' if g[k] else 'n' for k in sorted(g))} | {r['outcome']} |")
    lines += ["", f"Graph stop: {run['stop_reason']}; verified: {run['verified'] or 'none'}; survivors (Holm over all "
              f"logged trials): {run['survivors'] or 'none'}.",
              "Nothing in production changes from this report; a PROMOTE-ELIGIBLE row needs a decision-log entry and "
              "the owner's OK."]
    return "\n".join(lines) + "\n", {"plan_id": P.PLAN_ID, "run": {k: v for k, v in run.items() if k != "rounds"},
                                     "rows": rows, "calendar_meta": corpus["calendar_meta"],
                                     "data_max_date": corpus["data_max_date"]}


def run(base: Path, write: bool = False, cache: Path | None = None) -> dict:
    corpus = load(cache)
    res = evaluate_all(corpus)
    cands = candidates(res, corpus)
    out = G.run(base, lambda rnd, surv: cands if rnd == 1 else [], cfg=P.GRAPH_CFG, run_id=P.PLAN_ID + "-run1")
    gt = gates(res, out)
    md, js = report(res, out, gt, corpus)
    if write:
        rp = base / "reports"
        rp.mkdir(exist_ok=True)
        (rp / "E1_HARVOL_2026-11-23.md").write_text(md, encoding="utf-8")
        (rp / "e1_harvol_2026-11-23.json").write_text(json.dumps(js, indent=1, default=str), encoding="utf-8")
    return {"md": md, "json": js}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="E1 HAR-vol study (D-179)")
    ap.add_argument("--base-dir", default=str(REPO))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("register")
    r = sub.add_parser("run")
    r.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    base = Path(a.base_dir)
    if a.cmd == "register":
        print(json.dumps({"registered_new": register(base)}))
        return 0
    print(run(base, write=a.write)["md"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
