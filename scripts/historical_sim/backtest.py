"""Point-in-time counterfactual backtest inside the hist-sim daily passes (D-143).

The lived (host) pass and the rule_dac_v1 control tree each make one bet per target and day. When the
outcome of that bet is published (the same settlement step that scores Brier and the P&L proxy), this
module scores a fixed menu of alternative strategies on the SAME as-of inputs and the SAME outcome:

  ACTUAL        the probability and weight the day actually used (host or rule brain)
  FLAT          p = 0.5, weight 0 (no bet; the zero line for P&L and the 0.25 Brier line)
  BASE_M0       the blind M0 base rate, sized by the rule RSK function
  RULE_INRUN    the deterministic rule_dac_v1 draft of the same day and state (host days, new days only)
  RULE_CONTROL  the rule_dac_v1 control tree (studies/historical_sim/advanced/) for the same made-day
                (offline recompute only; independent state, leakage-free)
  BLEND_50      halfway between BASE_M0 and ACTUAL (JUI shrink-to-base), rule RSK sizing
  ACTUAL_HALF   ACTUAL probability, half the weight
  ACTUAL_RSK    ACTUAL probability, rule RSK sizing (edge * 0.5, cap 3%)
  ACTUAL_CAP    ACTUAL direction at the 3% cap (conviction sizing; |p - 0.5| < 0.01 stays flat)
  ROLE_<R>      one role alone (QNT, MAC, host_QNT, host_MAC), rule RSK sizing
  ACTUAL_RECAL  ACTUAL p through a PIT histogram recalibration map, rule RSK sizing (D-144)
  BASE_M0_RECAL BASE_M0 p through the same kind of map fitted on BASE_M0's own history, rule RSK sizing (D-144)

PIT recalibration (D-144, plan item S2). Per series, a shrunk histogram map fitted only on outcomes whose
settlement day is on or before the made-day of the bet being scored (settlement runs before the decision of
the same day, so those outcomes are known at the decision instant). p_cal = (y_bin + M*c) / (n_bin + M),
with c the Laplace-smoothed base rate of those outcomes and M = RECAL_PRIOR. Until RECAL_MIN_N outcomes are
known, or if the guard sees an outcome settled after the made-day, the map is the identity (raw p). The map
is updated with the outcome only after the bet is scored. These strategies are backtest rows only: they are
promoted to the actual probability only after `promotion_gate` reports `better` (|t| >= 2, n >= 30) and an
explicit decision-log entry; nothing in this module changes a decision.

What it is: a scored comparison of rules that were fully specified before the outcome existed. Every
alternative uses only fields stored at the made-day (probabilities, weights, drawdown) plus the
revealed outcome. Nothing is re-optimised on the outcome, and no parameter is fitted here.
What it is not: proof of edge. A paired difference is labelled `better` / `worse` only when |t| >= 2
over at least 30 paired outcomes; otherwise `not_demonstrated`. Host-derived strategies carry the
host's parametric leakage risk.

Two entry points:
  * `score_pending(pend, up, ret)` and `accumulate(...)`, called by advanced._settle for every
    newly settled outcome (forward-only; finished days are not rewritten).
  * `python3 -m scripts.historical_sim.backtest --root lived [--control rule]` recomputes the menu for
    every scored outcome already in <root>/lessons.jsonl and writes <root>/backtest/ only
    (counterfactual.jsonl, summary.json, BACKTEST.md). It never writes lessons, decisions or state.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    from .advanced_debate_host import CAP, _rsk
except ImportError:  # plain script
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.historical_sim.advanced_debate_host import CAP, _rsk  # type: ignore

BT_VERSION = "hist-sim-backtest-1"
DUR = 8.0  # same duration proxy as advanced.DUR
MIN_N = 30
T_SIG = 2.0
T_CAP = 99.0  # constant non-zero difference: finite, JSON-safe stand-in for an infinite t
LEAKAGE_FREE = {"FLAT", "BASE_M0", "RULE_INRUN", "RULE_CONTROL", "ROLE_QNT", "ROLE_MAC", "BASE_M0_RECAL"}
RECAL_KINDS = {"ACTUAL_RECAL": "ACTUAL", "BASE_M0_RECAL": "BASE_M0"}
RECAL_EDGES = (0.40, 0.45, 0.48, 0.50, 0.52, 0.55, 0.60)  # bins concentrated where the lived p actually sit
RECAL_MIN_N = 30
RECAL_PRIOR = 30.0
RECAL_CLIP = (0.02, 0.98)
STRATEGY_DOC = {
    "ACTUAL": "the bet the day actually made",
    "FLAT": "no bet: p=0.5, weight 0",
    "BASE_M0": "blind M0 base rate, rule RSK sizing",
    "RULE_INRUN": "rule_dac_v1 draft of the same day and state",
    "RULE_CONTROL": "rule_dac_v1 control tree, same made-day (independent state)",
    "BLEND_50": "midpoint of BASE_M0 and ACTUAL p, rule RSK sizing",
    "ACTUAL_HALF": "ACTUAL p, half weight",
    "ACTUAL_RSK": "ACTUAL p, rule RSK sizing",
    "ACTUAL_CAP": "ACTUAL direction at the 3% cap",
    "ROLE_QNT": "rule QNT alone, rule RSK sizing",
    "ROLE_MAC": "rule MAC alone, rule RSK sizing",
    "ROLE_host_QNT": "host QNT alone, rule RSK sizing",
    "ROLE_host_MAC": "host MAC alone, rule RSK sizing",
    "ACTUAL_RECAL": "ACTUAL p through a PIT histogram recalibration (outcomes settled by the made-day), rule RSK sizing",
    "BASE_M0_RECAL": "BASE_M0 p through a PIT histogram recalibration (outcomes settled by the made-day), rule RSK sizing",
}


def _ok_p(p) -> bool:
    return isinstance(p, (int, float)) and not isinstance(p, bool) and 0.0 < float(p) < 1.0


# ---------------------------------------------------------------- PIT recalibration (D-144)
def recal_blank() -> dict:
    return {"n": 0, "y": 0, "last_settle": None, "bins": {k: {} for k in RECAL_KINDS.values()}}


def _bin(p: float) -> str:
    return str(bisect.bisect_right(RECAL_EDGES, p))


def base_rate(rs: dict | None) -> float | None:
    """Laplace-smoothed share of up outcomes known to the map; None before RECAL_MIN_N outcomes."""
    if not rs or rs.get("n", 0) < RECAL_MIN_N:
        return None
    return (rs["y"] + 1.0) / (rs["n"] + 2.0)


def recal_p(rs: dict | None, kind: str, p: float, made_day: str | None) -> tuple[float, bool]:
    """(p_cal, fitted). Identity unless >= RECAL_MIN_N outcomes are known and none settled after made_day."""
    c = base_rate(rs)
    if c is None:
        return p, False
    if made_day is None or (rs.get("last_settle") and rs["last_settle"] > made_day):
        return p, False  # PIT guard: an outcome in the map was not yet known at the made-day
    nb, yb = (rs["bins"].get(kind) or {}).get(_bin(p), (0, 0))
    q = (yb + RECAL_PRIOR * c) / (nb + RECAL_PRIOR)
    return min(RECAL_CLIP[1], max(RECAL_CLIP[0], q)), True


def recal_update(rs: dict, ps: dict[str, float], up: bool, settle_day: str | None) -> None:
    """Fold one revealed outcome into the map (called only after the bet was scored)."""
    y = int(bool(up))
    c = base_rate(rs)
    if c is not None:  # running self-check of the base-rate rule: base rate vs 0.5 on the same outcomes
        rs["n_chk"] = rs.get("n_chk", 0) + 1
        rs["b_base"] = rs.get("b_base", 0.0) + (c - y) ** 2
        rs["b_half"] = rs.get("b_half", 0.0) + 0.25
    rs["n"] += 1
    rs["y"] += y
    if settle_day and (rs.get("last_settle") is None or settle_day > rs["last_settle"]):
        rs["last_settle"] = settle_day
    for kind, p in ps.items():
        if not _ok_p(p):
            continue
        cell = rs["bins"].setdefault(kind, {}).setdefault(_bin(float(p)), [0, 0])
        cell[0] += 1
        cell[1] += y


def climatology_block(recal: dict | None, last_day: str | None) -> dict | None:
    """PIT base rate per series for the host packet (D-144 standing rule: no second channel -> base rate)."""
    rows = {}
    for s, rs in sorted((recal or {}).items()):
        c = base_rate(rs)
        if c is not None:
            rows[s] = {"n": rs["n"], "base_rate_up": round(c, 4)}
            if rs.get("n_chk"):
                rows[s]["brier_base_rate"] = round(rs["b_base"] / rs["n_chk"], 5)
                rows[s]["brier_half"] = 0.25
                rows[s]["n_check"] = rs["n_chk"]
    if not rows:
        return None
    return {"id": "bt:climatology", "through": last_day, "series": rows,
            "note": "Share of scored outcomes that resolved up, from outcomes settled by this as-of only. Without a "
                    "second channel or a demonstrated edge, a role's p(up) is this base rate, not 0.5. brier_base_rate vs "
                    "brier_half is the running check of that rule on the same past outcomes. Cite as bt:climatology."}


def promotion_gate(summary: dict, name: str = "ACTUAL_RECAL", series: str = "ALL") -> dict:
    """Whether a recalibrated strategy has earned promotion to the actual probability. Evidence only:
    `better` on Brier vs ACTUAL with |t| >= T_SIG and n >= MIN_N. Promotion itself needs a decision-log entry."""
    r = (summary.get(series) or {}).get(name)
    if not r:
        return {"strategy": name, "series": series, "promotable": False, "reason": "no rows"}
    ok = r["brier_verdict"] == "better"
    return {"strategy": name, "series": series, "promotable": ok, "n": r["n"], "t_brier": r["t_brier"],
            "d_brier": r["d_brier_vs_actual"],
            "reason": "better with |t| >= 2, n >= 30" if ok else f"verdict {r['brier_verdict']}"}


def strategies(rec: dict, recal: dict | None = None) -> dict[str, tuple[float, float]]:
    """Alternative (p, weight) pairs from made-day fields only.

    rec keys: pre, post, weight, dd (drawdown at the made-day), optional rule_post/rule_weight,
    raw {QNT, MAC}, host {host_QNT, host_MAC}, control {p, weight}, day (made-day, for the recal guard).
    recal: this series' PIT recalibration state (outcomes known at the made-day); None skips the RECAL rows."""
    pre, post, w = float(rec["pre"]), float(rec["post"]), float(rec.get("weight") or 0.0)
    dd = float(rec.get("dd") or 0.0)
    out = {"ACTUAL": (post, w), "FLAT": (0.5, 0.0), "BASE_M0": (pre, _rsk(pre, dd))}
    if _ok_p(rec.get("rule_post")):
        out["RULE_INRUN"] = (float(rec["rule_post"]), float(rec.get("rule_weight") or 0.0))
    ctl = rec.get("control") or {}
    if _ok_p(ctl.get("p")):
        out["RULE_CONTROL"] = (float(ctl["p"]), float(ctl.get("weight") or 0.0))
    blend = 0.5 * (pre + post)
    out["BLEND_50"] = (blend, _rsk(blend, dd))
    out["ACTUAL_HALF"] = (post, w / 2.0)
    out["ACTUAL_RSK"] = (post, _rsk(post, dd))
    edge = post - 0.5
    out["ACTUAL_CAP"] = (post, 0.0 if abs(edge) < 0.01 else math.copysign(CAP, edge))
    for r in ("QNT", "MAC"):
        p = (rec.get("raw") or {}).get(r)
        if _ok_p(p):
            out[f"ROLE_{r}"] = (float(p), _rsk(float(p), dd))
    for r in ("host_QNT", "host_MAC"):
        p = (rec.get("host") or {}).get(r)
        if _ok_p(p):
            out[f"ROLE_{r}"] = (float(p), _rsk(float(p), dd))
    if recal is not None:
        for name, kind in RECAL_KINDS.items():
            q, _ = recal_p(recal, kind, out[kind][0], rec.get("day"))
            out[name] = (q, _rsk(q, dd))
    return out


def score(strats: dict[str, tuple[float, float]], up: bool, ret: float | None) -> dict:
    """Brier, signed P&L proxy (weight * ret) and directional hit for each strategy; best by Brier and P&L."""
    y = 1.0 if up else 0.0
    rows = {}
    for name, (p, w) in strats.items():
        rows[name] = {"p": round(p, 6), "w": round(w, 6), "brier": round((p - y) ** 2, 6),
                      "pnl": None if ret is None else w * ret,
                      "hit": None if abs(p - 0.5) < 1e-9 else int((p > 0.5) == up)}
    best_b = min(rows, key=lambda k: (rows[k]["brier"], k != "ACTUAL"))
    best_p = None
    if ret is not None:
        best_p = max(rows, key=lambda k: (rows[k]["pnl"], k == "ACTUAL"))
    act = rows["ACTUAL"]
    return {"version": BT_VERSION, "strategies": rows, "best_brier": best_b, "best_pnl": best_p,
            "beat_actual_brier": sorted(k for k, v in rows.items() if v["brier"] < act["brier"] - 1e-12),
            "beat_actual_pnl": [] if ret is None else
            sorted(k for k, v in rows.items() if v["pnl"] > act["pnl"] + 1e-15)}


def score_pending(pend: dict, up: bool, ret: float | None, recal: dict | None = None,
                  series: str | None = None, settle_day: str | None = None) -> dict:
    """Inline hook for advanced._settle: the pending record already holds the made-day fields.
    With recal (the per-series map dict kept in state), the RECAL rows are scored first and the map is
    updated with this outcome afterwards."""
    rs = None
    if recal is not None and series is not None:
        rs = recal.setdefault(series, recal_blank())
    bt = score(strategies(pend, rs), up, ret)
    if rs is not None:
        recal_update(rs, {"ACTUAL": pend["post"], "BASE_M0": pend["pre"]}, up, settle_day)
    return bt


# ---------------------------------------------------------------- aggregation (state-safe, additive)
def _blank() -> dict:
    return {"n": 0, "brier": 0.0, "pnl": 0.0, "pnl_n": 0, "calls": 0, "hits": 0,
            "db": 0.0, "db2": 0.0, "dp": 0.0, "dp2": 0.0, "best_b": 0, "best_p": 0}


def accumulate(agg: dict, series: str, bt: dict) -> None:
    """Add one scored outcome to agg (keys 'series|STRAT' and 'ALL|STRAT'). Paired diffs are vs ACTUAL."""
    act = bt["strategies"]["ACTUAL"]
    for name, r in bt["strategies"].items():
        for key in (f"{series}|{name}", f"ALL|{name}"):
            a = agg.setdefault(key, _blank())
            a["n"] += 1
            a["brier"] += r["brier"]
            d = r["brier"] - act["brier"]
            a["db"] += d
            a["db2"] += d * d
            if r["pnl"] is not None and act["pnl"] is not None:
                a["pnl_n"] += 1
                a["pnl"] += r["pnl"]
                e = r["pnl"] - act["pnl"]
                a["dp"] += e
                a["dp2"] += e * e
            if r["hit"] is not None:
                a["calls"] += 1
                a["hits"] += r["hit"]
            a["best_b"] += int(bt["best_brier"] == name)
            a["best_p"] += int(bt["best_pnl"] == name)


def _t(s: float, s2: float, n: int) -> float | None:
    if n < 2:
        return None
    m = s / n
    var = (s2 - n * m * m) / (n - 1)
    if var <= 1e-30:
        return 0.0 if abs(m) < 1e-15 else math.copysign(T_CAP, m)
    return max(-T_CAP, min(T_CAP, m / math.sqrt(var / n)))


def _verdict(t: float | None, n: int, lower_is_better: bool) -> str:
    if t is None or n < MIN_N or abs(t) < T_SIG:
        return "not_demonstrated"
    good = t < 0 if lower_is_better else t > 0
    return "better" if good else "worse"


def summarize(agg: dict) -> dict:
    """{series: {strategy: metrics}} with paired t vs ACTUAL and an honest verdict."""
    out: dict[str, dict] = {}
    for key, a in sorted(agg.items()):
        series, name = key.split("|", 1)
        n = a["n"]
        if not n:
            continue
        tb = _t(a["db"], a["db2"], n)
        tp = _t(a["dp"], a["dp2"], a["pnl_n"])
        out.setdefault(series, {})[name] = {
            "n": n, "brier": round(a["brier"] / n, 5),
            "d_brier_vs_actual": round(a["db"] / n, 6), "t_brier": None if tb is None else round(tb, 2),
            "brier_verdict": "reference" if name == "ACTUAL" else _verdict(tb, n, True),
            "pnl_sum": round(a["pnl"], 6), "pnl_n": a["pnl_n"],
            "d_pnl_vs_actual": round(a["dp"], 6), "t_pnl": None if tp is None else round(tp, 2),
            "pnl_verdict": "reference" if name == "ACTUAL" else _verdict(tp, a["pnl_n"], False),
            "hit_rate": round(a["hits"] / a["calls"], 4) if a["calls"] else None, "calls": a["calls"],
            "best_brier_share": round(a["best_b"] / n, 4), "best_pnl_share": round(a["best_p"] / n, 4),
            "leakage_free": name in LEAKAGE_FREE,
        }
    return out


def packet_block(agg: dict, last_day: str | None) -> dict | None:
    """Compact cumulative table for the host packet (D-143). Built from outcomes revealed at or before the
    as-of only (settlement runs before the packet is built), so it is point-in-time. ALL series pooled."""
    sm = summarize(agg).get("ALL") if agg else None
    if not sm or "ACTUAL" not in sm:
        return None
    rows = {}
    for name, r in sm.items():
        if name == "ACTUAL":
            continue
        rows[name] = {"n": r["n"], "d_brier": r["d_brier_vs_actual"], "t_brier": r["t_brier"], "brier": r["brier_verdict"],
                      "d_pnl": r["d_pnl_vs_actual"], "t_pnl": r["t_pnl"], "pnl": r["pnl_verdict"]}
    a = sm["ACTUAL"]
    return {"id": "bt:cumulative", "through": last_day, "actual": {"n": a["n"], "brier": a["brier"], "pnl_sum": a["pnl_sum"]},
            "vs_actual": rows,
            "note": "Your own past bets vs alternative strategies on the same as-of inputs (paired; d<0 Brier and d>0 "
                    "P&L favour the alternative). Only `better`/`worse` verdicts (|t|>=2, n>=30) are evidence; "
                    "`not_demonstrated` is noise. Cite as bt:cumulative."}


def lesson_note(series: str, bt: dict) -> str:
    """One short, tool-printed line for the day lesson."""
    s = bt["strategies"]
    act, bb = s["ACTUAL"], s[bt["best_brier"]]
    txt = (f"backtest {series}: best Brier {bt['best_brier']} {bb['brier']:.4f} vs ACTUAL {act['brier']:.4f}")
    if bt["best_pnl"] is not None:
        bp = s[bt["best_pnl"]]
        txt += f"; best P&L {bt['best_pnl']} {bp['pnl']:+.6f} vs ACTUAL {act['pnl']:+.6f}"
    return txt


def headline(summary: dict, series: str = "ALL") -> list[str]:
    """Lines for INJECT / consolidated lessons: only verdicts backed by the paired t-test."""
    rows = summary.get(series) or {}
    act = rows.get("ACTUAL")
    if not act:
        return []
    lines = [f"ACTUAL n={act['n']} Brier {act['brier']:.4f} P&L sum {act['pnl_sum']:+.5f}"]
    for name, r in sorted(rows.items(), key=lambda kv: kv[1]["d_brier_vs_actual"]):
        if name == "ACTUAL":
            continue
        lines.append(f"{name} n={r['n']}: Brier {r['brier']:.4f} (d {r['d_brier_vs_actual']:+.5f}, t {r['t_brier']}, "
                     f"{r['brier_verdict']}); P&L d {r['d_pnl_vs_actual']:+.5f} (t {r['t_pnl']}, {r['pnl_verdict']})"
                     + ("" if r["leakage_free"] else " [host-derived]"))
    return lines


# ---------------------------------------------------------------- offline recompute (read-only inputs)
def _read_jsonl(p: Path) -> list[dict]:
    out = []
    if not p.exists():
        return out
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # partial trailing line while a runner writes
    return out


def _ret(series: str, settled: dict, made: dict, fx_level) -> float | None:
    w = (made.get("rsk_weight") or {}).get(series)
    if w and abs(w) > 1e-12 and settled.get("pnl_frac") is not None:
        return settled["pnl_frac"] / w
    move = settled.get("move")
    if move is None:
        return None
    if series == "ust10y":
        return DUR * move / 100.0
    if series == "us_mkt":
        return move
    lvl = fx_level(settled["obs"]) if fx_level else None
    return None if not lvl or lvl == move else move / (lvl - move)


def _fx_lookup():
    """eurusd level by observation date from the local corpus (published values only)."""
    try:
        from .load import load_corpus
    except ImportError:
        from scripts.historical_sim.load import load_corpus  # type: ignore
    try:
        c = load_corpus()
    except Exception:  # corpus not on disk: P&L of zero-weight eurusd days stays None
        return None
    table = {p.obs: p.value for p in c.fx}
    return table.get


def recompute(root: Path, control: Path | None = None, fx_level=None, through: str | None = None) -> dict:
    lessons = [r for r in _read_jsonl(root / "lessons.jsonl") if r.get("record_type") == "day"
               and (through is None or r["day"] <= through)]
    decisions = [r for r in _read_jsonl(root / "decisions.jsonl") if r.get("record_type") == "decision"]
    peak, dd = 1.0, {}
    for d in decisions:
        nav = float(d.get("nav") or 1.0)
        dd[d["day"]] = nav / peak - 1.0
        peak = max(peak, nav)
    by_day = {r["day"]: r for r in lessons}
    ctl = {}
    if control is not None:
        for d in _read_jsonl(control / "decisions.jsonl"):
            if d.get("record_type") == "decision":
                ctl[d["day"]] = d.get("targets") or {}
    rows, agg, missing, recal = [], {}, 0, {}
    for r in lessons:
        for s in r.get("settled") or []:
            if s.get("status") != "scored":
                continue
            made = by_day.get(s["made_day"])
            ser = s["series"]
            if not made or ser not in (made.get("m0_after") or {}):
                missing += 1
                continue
            roles = (made.get("roles") or {}).get(ser) or {}
            inline = s.get("backtest") or {}
            irr = (inline.get("strategies") or {}).get("RULE_INRUN") or {}
            c = (ctl.get(s["made_day"]) or {}).get(ser) or {}
            rec = {"day": s["made_day"], "pre": made["m0_before"][ser], "post": made["m0_after"][ser],
                   "weight": (made.get("rsk_weight") or {}).get(ser, 0.0), "dd": dd.get(s["made_day"], 0.0),
                   "raw": {k: (roles.get(k) or {}).get("p") for k in ("QNT", "MAC")},
                   "host": {k: (roles.get(k) or {}).get("p") for k in ("host_QNT", "host_MAC")},
                   "rule_post": irr.get("p"), "rule_weight": irr.get("w"),
                   "control": {"p": c.get("m0_after"), "weight": c.get("weight")} if c.get("scoreable", True) else {}}
            if made.get("brain") != "host":  # rule-brain day: the rule draft IS the actual bet
                rec["rule_post"], rec["rule_weight"] = rec["post"], rec["weight"]
            rs = recal.setdefault(ser, recal_blank())
            bt = score(strategies(rec, rs), bool(s["up"]), _ret(ser, s, made, fx_level))
            recal_update(rs, {"ACTUAL": rec["post"], "BASE_M0": rec["pre"]}, bool(s["up"]), r["day"])
            accumulate(agg, ser, bt)
            rows.append({"settle_day": r["day"], "made_day": s["made_day"], "series": ser, "up": s["up"],
                         "brain": made.get("brain"), "parametric_leakage_risk": made.get("parametric_leakage_risk"),
                         "backtest": bt})
    return {"rows": rows, "agg": agg, "recal": recal, "missing_made_day": missing,
            "first_settle": rows[0]["settle_day"] if rows else None,
            "last_settle": rows[-1]["settle_day"] if rows else None}


def recal_seed(root: Path, through: str | None) -> dict:
    """Rebuild the PIT recalibration maps from the scored outcomes already in <root>/lessons.jsonl up to
    `through` (the checkpointed last day). Read-only; used when a runner starts on a state without maps."""
    return recompute(Path(root), None, None, through)["recal"]


def render_md(summary: dict, meta: dict) -> str:
    lines = ["# Hist-sim counterfactual backtest (D-143)", "",
             f"- root: `{meta['root']}`; control: `{meta.get('control')}`",
             f"- scored outcomes: {meta['n_outcomes']} (settled {meta['first_settle']} → {meta['last_settle']})",
             f"- generated (Lisbon): {meta['generated_at_lisbon']}; version {BT_VERSION}",
             "- Paired difference vs ACTUAL; `better`/`worse` only with |t| >= 2 and n >= 30, else `not_demonstrated`.",
             "- Strategies tagged [host-derived] inherit the host's parametric leakage risk.", ""]
    for series, rows in summary.items():
        lines += [f"## {series}", "", "| strategy | n | Brier | dBrier vs ACTUAL | t | verdict | P&L sum | dP&L | t | verdict | hit |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for name, r in sorted(rows.items(), key=lambda kv: kv[1]["brier"]):
            tag = "" if r["leakage_free"] else " [host-derived]"
            lines.append(f"| {name}{tag} | {r['n']} | {r['brier']:.4f} | {r['d_brier_vs_actual']:+.5f} | {r['t_brier']} | "
                         f"{r['brier_verdict']} | {r['pnl_sum']:+.5f} | {r['d_pnl_vs_actual']:+.5f} | {r['t_pnl']} | "
                         f"{r['pnl_verdict']} | {r['hit_rate']} |")
        lines.append("")
    lines += ["## Strategy menu", ""] + [f"- `{k}`: {v}" for k, v in STRATEGY_DOC.items()] + [""]
    return "\n".join(lines)


def _atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main(argv=None) -> int:
    try:
        from .export_role_expertise import LISBON, resolve_root
    except ImportError:
        from scripts.historical_sim.export_role_expertise import LISBON, resolve_root  # type: ignore
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="lived")
    ap.add_argument("--control", default="rule", help="rule|none|<path>: rule_dac_v1 control tree for RULE_CONTROL")
    ap.add_argument("--no-corpus", action="store_true", help="skip the corpus load (zero-weight eurusd P&L stays None)")
    a = ap.parse_args(argv)
    root = resolve_root(a.root)
    control = None if a.control == "none" else resolve_root(a.control)
    if control is not None and control.resolve() == root.resolve():
        control = None
    res = recompute(root, control, None if a.no_corpus else _fx_lookup())
    summary = summarize(res["agg"])
    out = root / "backtest"
    out.mkdir(parents=True, exist_ok=True)
    meta = {"schema": "hist_sim_backtest_summary/1", "version": BT_VERSION, "root": str(root),
            "control": None if control is None else str(control), "n_outcomes": len(res["rows"]),
            "missing_made_day": res["missing_made_day"], "first_settle": res["first_settle"],
            "last_settle": res["last_settle"],
            "generated_at_lisbon": datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z"),
            "min_n": MIN_N, "t_sig": T_SIG, "strategies": STRATEGY_DOC,
            "recal": {"edges": RECAL_EDGES, "min_n": RECAL_MIN_N, "prior": RECAL_PRIOR},
            "climatology": climatology_block(res["recal"], res["last_settle"]),
            "promotion_gate": {k: promotion_gate(summary, k) for k in RECAL_KINDS}}
    _atomic(out / "counterfactual.jsonl", "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"
                                                  for r in res["rows"]))
    _atomic(out / "summary.json", json.dumps({**meta, "summary": summary}, indent=1, sort_keys=True) + "\n")
    _atomic(out / "BACKTEST.md", render_md(summary, meta))
    print(f"backtest written: {out} outcomes={len(res['rows'])} settled {res['first_settle']} -> {res['last_settle']}")
    for ln in headline(summary):
        print("  " + ln)
    for name in RECAL_KINDS:
        g = promotion_gate(summary, name)
        print(f"  promotion gate {name}: promotable={g['promotable']} ({g['reason']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
