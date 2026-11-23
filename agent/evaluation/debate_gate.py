"""Eval gate for the multi-round debate (D-174): debate vs scripted (no debate) vs BASE, per target type.

Why: the debate is the most expensive repetitive process in the project (~12 points of weekly quota per Westworld
key day) and is only worth running where it measurably beats the cheap path. "Evals over vibes": a process is kept
only where an out-of-sample paired comparison shows it helps.

Evidence (all read-only; nothing here writes to the hist-sim tree or to the live debate days):
  westworld_keyday  `scripts.historical_sim.keyday.scores(lived)`: per settled key-day target, the debate p, the
                    scripted-host shadow p (same policy as the drain; no debate) and BASE (climatology / m0 before).
                    Target type = keyday:<series>. Days were chosen WITH HINDSIGHT: valid for routing the hist-sim
                    key-day debate, never for promoting anything live.
  live              debate/placar/ledger.jsonl (D-155 bot board). Debate p = post-debate p (thesis_post, winner_post);
                    no-debate p = the same thesis before any challenge (thesis_pre, thesis_r0_blind); BASE = the
                    printed baseline (ref_p of the pre forecast). Target type = live:thesis.

Routing rule (config/debate_gate.json):
  full_debate  when, for that context and target type, debate beats scripted with n >= min_n, paired HAC t >= t_sig
               and the bootstrap CI of mean(Brier_scripted - Brier_debate) above 0;
               OR when a promoted (BSS > 0) channel exists for the question being debated (something to debate).
  cheap_path   otherwise (compact single round: QNT/MAC blind theses, JUI check, RSK size; no attack rounds).
Mode per context: enforce (caller follows the route) or shadow (caller keeps the full debate, logs the route).
Owner doctrine is unchanged: a debate that runs continues while challenge still changes the decision, and the DAC
always forms a directional thesis.

CLI:
  python -m agent.evaluation.debate_gate report [--write]          evaluate and (optionally) write reports/debate_gate/
  python -m agent.evaluation.debate_gate route --context C --target-type T [--promoted Q ...]
Exit codes: 0 ok (route printed; `route` exits 0 for full_debate, 3 for cheap_path), 2 error.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "debate_gate/1"
REPO = Path(__file__).resolve().parents[2]
CONFIG = Path("config") / "debate_gate.json"
OUT_DIR = Path("reports") / "debate_gate"
LIVED = Path("studies") / "historical_sim" / "advanced_lived"
DEFAULT_CFG = {"enabled": True, "mode": {"westworld_keyday": "enforce", "live": "shadow"}, "min_n": 30,
               "t_sig": 2.0, "ci_level": 0.95, "n_boot": 10000, "seed": 19, "cheap_path": "compact_single_round",
               "decision": "D-174"}
EXIT_FULL, EXIT_CHEAP, EXIT_ERR = 0, 3, 2


def load_config(base: Path = REPO) -> dict:
    p = Path(base) / CONFIG
    cfg = dict(DEFAULT_CFG)
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


# ------------------------------------------------------------------ evidence
def keyday_rows(base: Path = REPO, lived: Path | None = None) -> list[dict]:
    """Paired rows from the Westworld key-day scores (read-only import of the existing scorer)."""
    lived = Path(lived) if lived else Path(base) / LIVED
    if not (lived / "keyday").exists():
        return []
    sys.path.insert(0, str(REPO))
    from scripts.historical_sim.keyday import scores
    out = []
    for r in scores(lived):
        if None in (r.get("brier_debate"), r.get("brier_scripted"), r.get("brier_base")):
            continue
        out.append({"context": "westworld_keyday", "target_type": f"keyday:{r['series']}", "day": r["day"],
                    "b_debate": float(r["brier_debate"]), "b_scripted": float(r["brier_scripted"]),
                    "b_base": float(r["brier_base"]), "y": int(bool(r["up"]))})
    return out


def live_rows(base: Path = REPO) -> list[dict]:
    """Paired rows from the live bot board: post-debate vs pre-challenge p of the same thesis, BASE = printed baseline."""
    from agent.evaluation.bot_board import read_ledger
    rows = read_ledger(Path(base))
    fc = {r["fid"]: r for r in rows if r.get("kind") == "forecast" and r.get("context") == "live"}
    st = {r["fid"]: r for r in rows if r.get("kind") == "settle"}
    out = []
    for fid, f in fc.items():
        pre = None
        if f["family"] == "thesis_post" and fid.endswith(":post"):
            pre = fc.get(fid[:-5] + ":pre")
        elif f["family"] == "winner_post":
            pre = fc.get(f"live:t:{f.get('root_thesis_id')}:thesis_r0_blind")
        s = st.get(fid)
        if not pre or not s:
            continue
        y = int(s["y"])
        pb = float(pre.get("ref_p", 0.5))
        out.append({"context": "live", "target_type": "live:thesis", "day": f.get("date"), "fid": fid,
                    "b_debate": (float(f["p"]) - y) ** 2, "b_scripted": (float(pre["p"]) - y) ** 2,
                    "b_base": (pb - y) ** 2, "y": y})
    return out


# ------------------------------------------------------------------ statistics
def hac_t(d: list[float]) -> float | None:
    n = len(d)
    if n < 3:
        return None
    m = sum(d) / n
    e = [x - m for x in d]
    lag = int(4 * (n / 100) ** (2 / 9))
    s = sum(x * x for x in e) / n
    for k in range(1, lag + 1):
        s += 2 * (1 - k / (lag + 1)) * sum(e[i] * e[i - k] for i in range(k, n)) / n
    if s <= 0:
        return None
    return m / math.sqrt(s / n)


def boot_ci(d: list[float], level: float, n_boot: int, seed: int) -> tuple[float, float] | None:
    n = len(d)
    if n < 2:
        return None
    rng = random.Random(seed)
    ms = sorted(sum(rng.choice(d) for _ in range(n)) / n for _ in range(n_boot))
    a = (1 - level) / 2
    return ms[int(a * n_boot)], ms[min(n_boot - 1, int((1 - a) * n_boot))]


def cell(rows: list[dict], cfg: dict) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0, "verdict": "no_data"}
    bd = sum(r["b_debate"] for r in rows) / n
    bs = sum(r["b_scripted"] for r in rows) / n
    bb = sum(r["b_base"] for r in rows) / n
    d = [r["b_scripted"] - r["b_debate"] for r in rows]  # > 0: debate better
    t = hac_t(d)
    ci = boot_ci(d, float(cfg["ci_level"]), int(cfg["n_boot"]), int(cfg["seed"]))
    wins = sum(1 for x in d if x > 1e-12)
    losses = sum(1 for x in d if x < -1e-12)
    if n >= int(cfg["min_n"]) and t is not None and t >= float(cfg["t_sig"]) and ci and ci[0] > 0:
        verdict = "debate_better"
    elif n >= int(cfg["min_n"]) and t is not None and t <= -float(cfg["t_sig"]) and ci and ci[1] < 0:
        verdict = "debate_worse"
    else:
        verdict = "not_demonstrated"
    bss = lambda a, b: None if b == 0 else round(1 - a / b, 4)
    return {"n": n, "brier_debate": round(bd, 4), "brier_scripted": round(bs, 4), "brier_base": round(bb, 4),
            "bss_debate_vs_scripted": bss(bd, bs), "bss_debate_vs_base": bss(bd, bb),
            "bss_scripted_vs_base": bss(bs, bb), "mean_gain_vs_scripted": round(sum(d) / n, 5),
            "t_hac": None if t is None else round(t, 2),
            "ci": None if ci is None else [round(ci[0], 5), round(ci[1], 5)],
            "debate_wins": wins, "debate_losses": losses, "ties": n - wins - losses, "verdict": verdict,
            "min_n": int(cfg["min_n"])}


def evaluate(base: Path = REPO, cfg: dict | None = None, rows: list[dict] | None = None) -> dict:
    cfg = cfg or load_config(base)
    rows = rows if rows is not None else keyday_rows(base) + live_rows(base)
    by: dict[tuple, list] = {}
    for r in rows:
        by.setdefault((r["context"], r["target_type"]), []).append(r)
        by.setdefault((r["context"], "ALL"), []).append(r)
    cells = {}
    for (ctx, tt), rs in sorted(by.items()):
        cells.setdefault(ctx, {})[tt] = cell(rs, cfg)
    allc = cell(rows, cfg) if rows else {"n": 0, "verdict": "no_data"}
    return {"schema": SCHEMA, "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "config": {k: cfg[k] for k in ("mode", "min_n", "t_sig", "ci_level", "n_boot", "seed", "cheap_path")},
            "cells": cells, "pooled_all_contexts": allc,
            "rules": ["Contexts are never pooled for routing; the pooled row is descriptive only.",
                      "westworld_keyday is hindsight-selected: routes hist-sim key days only, never promotes live.",
                      "Debate better = n >= min_n AND paired HAC t >= t_sig AND bootstrap CI of the Brier gain > 0."]}


# ------------------------------------------------------------------ routing
def promoted_channels(base: Path = REPO) -> list[str]:
    """Questions with a promoted (BSS > 0) channel: latest precomputed ML channel file + live board cells."""
    out = set()
    try:
        from agent.evaluation import model_questions as MQ
        d = MQ.precomputed_dir()
        files = sorted(Path(d).glob("*.json")) if Path(d).exists() else []
        if files:
            doc = json.loads(files[-1].read_text())
            for item in (doc.get("channels") or {}).get("items", []) if isinstance(doc.get("channels"), dict) else []:
                if item.get("promoted"):
                    out.add(str(item.get("question") or item.get("id")))
    except Exception:  # missing optional deps or cache: no promoted channel
        pass
    bp = Path(base) / "debate" / "placar.json"
    if bp.exists():
        try:
            brd = json.loads(bp.read_text())
            for bot, fams in (brd.get("contexts", {}).get("live") or {}).items():
                for fam, c in fams.items():
                    if c.get("promotion_eligible"):
                        out.add(fam)
        except (OSError, json.JSONDecodeError):
            pass
    return sorted(out)


def _relevant(target_type: str, promoted: list[str]) -> list[str]:
    """Direction targets only: a volatility promotion does not promote direction (D-149)."""
    if target_type.startswith("keyday:"):
        s = target_type.split(":", 1)[1]
        return [q for q in promoted if s in q and "vol" not in q]
    if target_type.startswith("live:"):
        return [q for q in promoted if "vol" not in q]
    return []


def route(context: str, target_type: str, report: dict | None = None, promoted: list[str] | None = None,
          base: Path = REPO, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config(base)
    report = report or evaluate(base, cfg)
    promoted = promoted if promoted is not None else promoted_channels(base)
    c = (report["cells"].get(context) or {}).get(target_type) or {"n": 0, "verdict": "no_data"}
    rel = _relevant(target_type, promoted)
    if not cfg.get("enabled", True):
        r, why = "full_debate", "gate disabled in config"
    elif c.get("verdict") == "debate_better":
        r, why = "full_debate", f"debate beats scripted OOS (n={c['n']}, t={c.get('t_hac')}, CI={c.get('ci')})"
    elif rel:
        r, why = "full_debate", f"promoted channel(s) to debate: {', '.join(rel)}"
    else:
        r = "cheap_path"
        why = (f"debate not demonstrated vs scripted (n={c.get('n', 0)}/{cfg['min_n']}, verdict {c.get('verdict')}"
               f", Brier debate {c.get('brier_debate')} vs scripted {c.get('brier_scripted')} vs BASE "
               f"{c.get('brier_base')}) and no promoted channel")
    mode = (cfg.get("mode") or {}).get(context, "shadow")
    effective = r if mode == "enforce" else "full_debate"
    return {"schema": "debate_gate_route/1", "context": context, "target_type": target_type, "route": r,
            "mode": mode, "effective_route": effective, "cheap_path": cfg.get("cheap_path"), "reason": why,
            "evidence": c, "promoted_relevant": rel, "decision": cfg.get("decision"),
            "doctrine": ["A debate that runs continues while challenge still changes the decision.",
                         "The DAC always forms a directional thesis (cheap path included)."]}


def write_report(base: Path = REPO, report: dict | None = None) -> Path:
    report = report or evaluate(base)
    d = Path(base) / OUT_DIR
    d.mkdir(parents=True, exist_ok=True)
    report = dict(report)
    report["routes"] = {ctx: {tt: route(ctx, tt, report, base=base)["route"] for tt in cells}
                        for ctx, cells in report["cells"].items()}
    day = report["generated_utc"][:10]
    body = json.dumps(report, indent=1, sort_keys=True) + "\n"
    (d / f"{day}.json").write_text(body, encoding="utf-8")
    (d / "latest.json").write_text(body, encoding="utf-8")
    return d / "latest.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="debate_gate", description="Debate eval gate (D-174)")
    ap.add_argument("--base-dir", default=str(REPO))
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("report")
    r.add_argument("--write", action="store_true")
    q = sp.add_parser("route")
    q.add_argument("--context", required=True, choices=("westworld_keyday", "live"))
    q.add_argument("--target-type", required=True)
    q.add_argument("--promoted", nargs="*", default=None, help="override the promoted-channel list")
    a = ap.parse_args(argv)
    base = Path(a.base_dir)
    try:
        if a.cmd == "report":
            rep = evaluate(base)
            if a.write:
                rep["written"] = str(write_report(base, rep))
            print(json.dumps(rep, indent=1))
            return 0
        out = route(a.context, a.target_type, promoted=a.promoted, base=base)
        print(json.dumps(out, indent=1))
        return EXIT_FULL if out["route"] == "full_debate" else EXIT_CHEAP
    except Exception as e:  # noqa: BLE001 - CLI boundary
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}))
        return EXIT_ERR


if __name__ == "__main__":
    raise SystemExit(main())
