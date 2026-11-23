"""Compact per-bot feedback file (D-175): the closed verification loop's last step.

After every board refresh, each bot gets a short, fixed-shape summary of how its own settled forecasts scored, so the
next day starts from measured outcomes rather than memory. File: debate/placar/FEEDBACK.json (schema bot_feedback/1),
well under 4 KB per bot. Bots read only their own section, on demand; numbers are copied from the board, never
recomputed. Westworld key-day rows are labelled hindsight-selected (learning only, never promotion).
"""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA = "bot_feedback/1"
PATH = Path("debate") / "placar" / "FEEDBACK.json"
LAST_K = 5


def build(base: Path, brd: dict) -> dict:
    from agent.evaluation.bot_board import read_ledger
    from agent.evaluation.settlement import disputed
    rows = read_ledger(Path(base))
    fc = {r["fid"]: r for r in rows if r.get("kind") == "forecast"}
    bad = disputed(rows)
    st = [r for r in rows if r.get("kind") == "settle" and r["fid"] not in bad]
    bots: dict = {}
    for ctx, by_bot in (brd.get("contexts") or {}).items():
        for bot, fams in by_bot.items():
            b = bots.setdefault(bot, {"cells": [], "last_settled": [], "open": 0})
            for fam, c in sorted(fams.items()):
                b["open"] += int(c.get("open") or 0)
                if not c.get("n"):
                    continue
                b["cells"].append({"context": ctx, "family": fam, "n": c["n"], "brier": c.get("brier"),
                                   "brier_ref": c.get("brier_ref"), "bss": c.get("bss_vs_ref"), "ref_kind": c.get("ref_kind"),
                                   "verdict": c.get("verdict"), "promotion_eligible": bool(c.get("promotion_eligible"))})
    for s in st:
        f = fc.get(s["fid"])
        if not f or f.get("bot") not in bots:
            continue
        bots[f["bot"]]["last_settled"].append({"date": f.get("date"), "context": f.get("context"),
                                               "family": f.get("family"), "symbol": f.get("symbol") or f.get("series"),
                                               "p": f.get("p"), "y": s.get("y"), "brier": s.get("brier"),
                                               "brier_ref": s.get("brier_ref"),
                                               "quality": s.get("settle_quality") or "primary"})
    for b in bots.values():
        b["last_settled"] = sorted(b["last_settled"], key=lambda x: str(x["date"]))[-LAST_K:]
        better = [c for c in b["cells"] if c["verdict"] == "better"]
        worse = [c for c in b["cells"] if (c.get("bss") or 0) < 0]
        b["takeaway"] = ("No family is demonstrated better than its reference (n >= 30, HAC t <= -2): stay at the "
                         "base rate / model p unless a qualified second channel exists." if not better else
                         "Demonstrated better on: " + ", ".join(f"{c['context']}:{c['family']}" for c in better))
        if worse:
            b["takeaway"] += " Negative BSS so far on: " + ", ".join(f"{c['family']}" for c in worse[:4]) + "."
    gate = None
    gp = Path(base) / "reports" / "debate_gate" / "latest.json"
    if gp.exists():
        try:
            g = json.loads(gp.read_text())
            gate = {"routes": g.get("routes"), "generated_utc": g.get("generated_utc")}
        except (OSError, json.JSONDecodeError):
            gate = None
    return {"schema": SCHEMA, "generated_utc": brd.get("generated_utc"), "chain_ok": (brd.get("chain") or {}).get("ok"),
            "how_to_read": "Read only your own role section. Copy numbers; do not recompute. westworld_keyday rows are "
                           "hindsight-selected (learning only).",
            "debate_gate": gate, "bots": bots}


def write_feedback(base: Path, brd: dict) -> Path:
    p = Path(base) / PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(build(base, brd), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return p
