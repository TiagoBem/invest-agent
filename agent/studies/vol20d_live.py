"""D-181 study: vol_20d live questions (plan D181-VOL20D-LIVE-2026-11-23, frozen in agent.hypotheses.catalogue_vol20d).

Read-only on the free PIT cache (`data-cache/historical_sim/agg`); every observation after 2024-09-30 is dropped right
after parsing and before any computation (asserted), so the locked holdout 2024-10..2026-09 never reaches a forecast,
a label or a score. No hist-sim file is edited (brier_levers helpers are imported read-only).

  python3 -m agent.studies.vol20d_live register        # append the 5 trial specs to the D-177 registry (idempotent)
  python3 -m agent.studies.vol20d_live run --write     # graph run + portfolio gate + report
"""
from __future__ import annotations

import argparse
import json
import math
import os
from datetime import date, timedelta
from pathlib import Path

from agent.hypotheses import catalogue_vol20d as P
from agent.hypotheses import graph as G

REPO = Path(__file__).resolve().parents[2]


def _bl():
    from scripts.historical_sim import brier_levers as bl
    return bl


def _cache() -> Path:
    env = os.environ.get("INVEST_AGENT_HIST_CACHE")
    return Path(env) if env else REPO / "data-cache" / "historical_sim"


# ------------------------------------------------------------------ data (holdout dropped at parse)
def load_dev(cache: Path | None = None, cutoff: str = P.CUTOFF) -> dict:
    bl = _bl()
    raw = bl.load_corpus(Path(cache or _cache()))
    c = bl.truncate(raw, cutoff)
    del raw
    if "fomc" in c:
        c["fomc"] = [d for d in c["fomc"] if d <= cutoff]
    mx = []
    for k, v in c.items():
        if k in ("cpi", "cle", "gdelt", "fomc"):
            continue
        if isinstance(v, list) and v and isinstance(v[0], tuple):
            mx.append(max(p[0] for p in v))
    mx += [r["pub"][:10] for r in c.get("cpi", [])] + list(c.get("fomc", [])) + [r["obs"] for r in c.get("gdelt", [])]
    for r in c.get("cle", []):
        mx += [x[0] for x in (r.get("nowcast_cpi") or []) + (r.get("nowcast_core") or [])]
        if r.get("release"):
            mx.append(r["release"])
    c["data_max_date"] = max(mx) if mx else None
    assert c["data_max_date"] is None or c["data_max_date"] <= cutoff, "holdout guard"
    return c


# ------------------------------------------------------------------ scoring
def blocks(d: list[float], h: int) -> list[float]:
    nb = len(d) // h
    return [sum(d[i * h:(i + 1) * h]) / h for i in range(nb)]


def window(fc: list[dict], lo: str, hi: str, h: int = P.H) -> dict:
    from agent.evaluation.debate_gate import hac_t
    from agent.hypotheses.multiple_testing import _hac_sd
    sel = [r for r in fc if r["y"] is not None and r["made"] >= lo and r["settle"] <= hi]
    n = len(sel)
    if not n:
        return {"n": 0, "n_blocks": 0, "_blocks": []}
    bm = [(r["p"] - r["y"]) ** 2 for r in sel]
    bc = [(r["clim"] - r["y"]) ** 2 for r in sel]
    d = [c - m for c, m in zip(bc, bm)]  # positive = model better
    bk = blocks(d, h)
    lag = max(int(4 * (n / 100) ** (2 / 9)), 2 * h)
    mu = sum(d) / n
    sd = _hac_sd(d, lags=lag) if n >= 3 else 0.0
    return {"n": n, "first": sel[0]["made"], "last": sel[-1]["made"], "brier_model": sum(bm) / n,
            "brier_clim": sum(bc) / n, "bss_vs_clim": 1 - sum(bm) / sum(bc) if sum(bc) else None,
            "base_rate": sum(r["y"] for r in sel) / n, "n_blocks": len(bk),
            "block_hac_t": hac_t(bk) if len(bk) >= 3 else None,
            "row_hac_t": (math.sqrt(n) * mu / sd) if sd else None, "row_hac_lag": lag, "_blocks": bk}


def _month_hi(made: str) -> str:
    d = date.fromisoformat(made[:7] + "-01") - timedelta(days=1)
    return d.isoformat()


def use_brier(fc: list[dict], lo: str, hi: str) -> dict:
    """Mean Brier of the live p_use rule (monthly running verdict) and of the climatology over the window."""
    bl = _bl()
    cache: dict = {}
    bu = bcl = 0.0
    n = n_use = 0
    for r in fc:
        if r["y"] is None or r["made"] < lo or r["settle"] > hi:
            continue
        mk = r["made"][:7]
        if mk not in cache:
            s = bl.score_rows(fc, bl.EVAL_FROM, _month_hi(r["made"]))
            cache[mk] = s.get("verdict") == "better" and (s.get("bss") or 0) > 0 and s.get("n", 0) >= bl.MIN_N
        p = r["p"] if cache[mk] else r["clim"]
        n_use += 1 if cache[mk] else 0
        bu += (p - r["y"]) ** 2
        bcl += (r["clim"] - r["y"]) ** 2
        n += 1
    if not n:
        return {"n": 0}
    return {"n": n, "brier": bu / n, "brier_ref": bcl / n, "share_model": n_use / n,
            "bss": 1 - bu / bcl if bcl else None}


def current_live_names() -> dict:
    from agent.evaluation import model_questions as MQ
    return {q: v for q, v in list(MQ.LIVE_QUESTIONS.items()) + list(MQ.D153_QUESTIONS.items())}


def portfolio_eval(corpus: dict, vol20: dict) -> dict:
    """Per-window per-question p_use Brier for the 13 current live questions and the 5 vol_20d questions."""
    bl = _bl()
    from agent.evaluation import model_questions as MQ
    qf = bl.question_forecasts(corpus)
    per = {"recent": {}, "full": {}}
    for q in current_live_names():
        name = q if qf.get(q) else MQ.FALLBACK.get(q)
        fc = qf.get(name) if name else None
        if not fc:
            continue
        per["recent"][q] = use_brier(fc, *P.RECENT)
        per["full"][q] = use_brier(fc, *P.FULL)
    for q, fc in vol20.items():
        per["recent"][q] = use_brier(fc, *P.RECENT)
        per["full"][q] = use_brier(fc, *P.FULL)
    return per


def portfolio(per: dict, members: list[str]) -> dict:
    from agent.evaluation.model_questions import portfolio as pf
    return {**pf({q: per[q] for q in members if q in per}), "members": sorted(q for q in members if q in per)}


# ------------------------------------------------------------------ graph
def candidates(res: dict, corpus: dict) -> list[G.Candidate]:
    out = []
    for s in P.SERIES:
        r = res.get(s) if res else None

        def ev(r=r, s=s):
            return {"d": r["recent"]["_blocks"], "sources": P.SOURCES[s], "data_max_date": corpus["data_max_date"],
                    "cutoff": P.CUTOFF, "holdout_touched": corpus["data_max_date"] > P.CUTOFF}
        out.append(G.Candidate(P.trial_id(s), "live_question", P.spec(s), ev))
    return out


def register(base: Path) -> int:
    return G.register(base, candidates({}, {"data_max_date": P.CUTOFF}))


def gates(res: dict, run: dict) -> dict:
    mt = run["multiple_testing"]
    out = {}
    for s in P.SERIES:
        tid = P.trial_id(s)
        rc, fu = res[s]["recent"], res[s]["full"]
        g = {"G1": (rc.get("bss_vs_clim") or 0) > 0, "G2": (rc.get("block_hac_t") or 0) >= 2.0,
             "G3": rc.get("n", 0) >= 30 and rc.get("n_blocks", 0) >= 30,
             "G4": mt["holm_adj_over_total"].get(tid, 1.0) < P.GRAPH_CFG["alpha"],
             "G5": tid in run["verified"], "G6": (fu.get("bss_vs_clim") or 0) > 0}
        out[s] = {"gates": g, "holm_p_adj": mt["holm_adj_over_total"].get(tid, 1.0),
                  "outcome": "PASS" if all(g.values()) else "FAIL"}
    return out


def portfolio_gate(per: dict, passing: list[str], res: dict) -> dict:
    before = list(current_live_names())
    S = sorted(passing, key=lambda s: -(res[s]["recent"].get("bss_vs_clim") or 0))
    steps = []
    b = {w: portfolio(per[w], before) for w in ("recent", "full")}
    while True:
        after = before + [f"{s}_vol_20d" for s in S]
        a = {w: portfolio(per[w], after) for w in ("recent", "full")}
        ok = all((a[w].get("portfolio_bss") or -9) >= (b[w].get("portfolio_bss") or -9) for w in ("recent", "full"))
        steps.append({"S": list(S), "after": {w: a[w].get("portfolio_bss") for w in a}, "ok": ok})
        if ok or not S:
            break
        S = S[:-1]
    return {"before": b, "after": a, "steps": steps, "promoted": list(S) if steps[-1]["ok"] else []}


def _f(x, nd=4):
    return "n/a" if x is None else f"{x:+.{nd}f}"


def run(base: Path, write: bool = False, cache: Path | None = None) -> dict:
    from agent.evaluation import vol20d_questions as V
    corpus = load_dev(cache)
    vol20 = V.forecasts(corpus)
    res = {s: {"full": window(vol20[V.question(s)], *P.FULL), "recent": window(vol20[V.question(s)], *P.RECENT)}
           for s in P.SERIES}
    cands = candidates(res, corpus)
    out = G.run(base, lambda rnd, surv: cands if rnd == 1 else [], cfg=P.GRAPH_CFG, run_id=P.PLAN_ID + "-run1")
    gt = gates(res, out)
    per = portfolio_eval(corpus, vol20)
    pg = portfolio_gate(per, [s for s in P.SERIES if gt[s]["outcome"] == "PASS"], res)
    lines = [f"# D-181 vol_20d live questions ({P.PLAN_ID})", "",
             f"Run `{out['run_id']}` ({out['finished_utc']} UTC). Data cut at {P.CUTOFF} right after parsing (max date "
             f"used {corpus['data_max_date']}); locked holdout {P.HOLDOUT[0]}..{P.HOLDOUT[1]} never reached a "
             f"computation. Trials logged in the D-177 ledger: {out['tried_total']} (Holm m).", "",
             "BSS = 1 - Brier_model / Brier_clim (PIT climatology). Block t = HAC t on means of non-overlapping 20-row "
             "blocks (the gate); row t = row-level HAC, lag max(auto, 40) (reported only).", "",
             "| question | FULL n | FULL BSS | FULL row t | RECENT n (blocks) | RECENT BSS | RECENT block t | RECENT row t "
             "| Holm p | G1..G6 | outcome |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in P.SERIES:
        fu, rc, g = res[s]["full"], res[s]["recent"], gt[s]
        lines.append(f"| {s}_vol_20d | {fu['n']} | {_f(fu['bss_vs_clim'])} | {_f(fu['row_hac_t'], 2)} | {rc['n']} "
                     f"({rc['n_blocks']}) | {_f(rc['bss_vs_clim'])} | {_f(rc['block_hac_t'], 2)} | "
                     f"{_f(rc['row_hac_t'], 2)} | {g['holm_p_adj']:.3g} | "
                     f"{' '.join('Y' if g['gates'][k] else 'n' for k in sorted(g['gates']))} | {g['outcome']} |")
    lines += ["", "## Portfolio gate (live p_use rule, monthly running verdict; each question once)", "",
              "| window | BEFORE (13 live) | AFTER | members after |", "|---|---|---|---|"]
    for w in ("recent", "full"):
        lines.append(f"| {w} | {_f(pg['before'][w].get('portfolio_bss'))} | {_f(pg['after'][w].get('portfolio_bss'))} | "
                     f"{pg['after'][w].get('n_questions')} |")
    lines += ["", f"Steps: {pg['steps']}", "", f"Promoted to live: {pg['promoted'] or 'none'}.",
              "Per-question p_use BSS (RECENT): " + ", ".join(
                  f"{q} {_f(v.get('bss'), 3)} (model share {v.get('share_model', 0):.2f})"
                  for q, v in sorted(per['recent'].items()) if v.get('n'))]
    md = "\n".join(lines) + "\n"
    js = {"plan_id": P.PLAN_ID, "run": {k: v for k, v in out.items() if k != "rounds"},
          "rows": {s: {"full": {k: v for k, v in res[s]["full"].items() if not k.startswith("_")},
                       "recent": {k: v for k, v in res[s]["recent"].items() if not k.startswith("_")}, **gt[s]}
                   for s in P.SERIES},
          "portfolio": {**pg, "per_question": per}, "promoted": pg["promoted"],
          "data_max_date": corpus["data_max_date"]}
    if write:
        rp = Path(base) / "reports"
        rp.mkdir(exist_ok=True)
        (rp / "D181_VOL20D_2026-11-23.md").write_text(md, encoding="utf-8")
        (rp / "d181_vol20d_2026-11-23.json").write_text(json.dumps(js, indent=1, default=str), encoding="utf-8")
    return {"md": md, "json": js}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="D-181 vol_20d live questions study")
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
