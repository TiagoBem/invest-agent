"""E3 live SHADOW channel: anchor (model p) + DAC average on promoted model questions (plan E3-ANCHORDAC-2026-11-23,
D-180). Scoring only: no extra bot call, no change to any production probability, order or packet.

Pre-registered (experiments/hyp_graph/registry.jsonl id E3-ANCHORDAC-2026-11-23) before any eligible live row
existed. Frozen design:
  eligible row   a live model-question forecast in debate/model_questions/ledger.jsonl with fid "<q>:<made>" (no ML
                 channel), verdict_at_registration "better" and p_use == p_model (the model was the promoted p that
                 day), registered at or after REGISTERED_UTC, AND the owner role's DAC probability for the same
                 question and made-day in debate/<date>/12_mq_<ROLE>.json with date >= FIRST_DAY.
  arms           MODEL = p_model; AVG = sigmoid((logit p_model + logit p_DAC) / 2);
                 EXT = sigmoid(A * (logit p_model + logit p_DAC) / 2), A = 1.5 (fixed in advance). Inputs and
                 outputs clipped to [0.01, 0.99]. EXT is a shadow arm only (odds_pool still refuses extremizing).
  label          the model_questions settle row for the same fid (pit_ok), never recomputed here.
  family         one per question; never pooled.
  stop rule      per family, the first STOP_N settled eligible rows in made order decide; later rows are logged as
                 after_stop and never enter the verdict. Verdict only at n = STOP_N: an arm is `better` iff
                 BSS vs MODEL > 0 and HAC t >= 2 on d = B_MODEL - B_arm, Holm over (2 arms x families that
                 reached STOP_N) at alpha 0.05. Before STOP_N the board says `running` (not a verdict).
Writes only debate/shadow_e3/ledger.jsonl (append-only, idempotent on fid, sha256) and debate/shadow_e3/board.json.

  python3 -m agent.evaluation.shadow_pool [--base-dir .] refresh
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

PLAN_ID = "E3-ANCHORDAC-2026-11-23"
REGISTERED_UTC = "2026-11-23T00:33:53+00:00"  # = registry timestamp of the plan
FIRST_DAY = "2026-11-23"
A_EXT = 1.5
STOP_N = 60
CLIP = (0.01, 0.99)
T_SIG = 2.0
ALPHA = 0.05
ARMS = ("AVG", "EXT")
LEDGER = Path("debate") / "shadow_e3" / "ledger.jsonl"
BOARD = Path("debate") / "shadow_e3" / "board.json"
MQ_LEDGER = Path("debate") / "model_questions" / "ledger.jsonl"

SPEC = {"plan_id": PLAN_ID, "arms": {"MODEL": "p_model", "AVG": "sigmoid(mean(logit p_model, logit p_DAC))",
                                     "EXT": f"sigmoid({A_EXT} * mean(logit p_model, logit p_DAC))"},
        "clip": list(CLIP), "a_ext": A_EXT, "stop_n_per_family": STOP_N, "first_day": FIRST_DAY,
        "eligible": "mq fid <q>:<made>, verdict_at_registration better, p_use == p_model, registered >= plan; "
                    "owner DAC p from debate/<date>/12_mq_<ROLE>.json, date >= first_day",
        "verdict": "at n = stop_n only: BSS vs MODEL > 0 and HAC t >= 2, Holm over arms x families at 0.05",
        "label": "model_questions settle row (pit_ok)", "quota": "none (scoring only)",
        "production": "unchanged (shadow)"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clip(p: float) -> float:
    return min(CLIP[1], max(CLIP[0], float(p)))


def logit(p: float) -> float:
    p = _clip(p)
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


def arms(p_model: float, p_dac: float) -> dict:
    z = (logit(p_model) + logit(p_dac)) / 2
    return {"MODEL": _clip(p_model), "AVG": _clip(sigmoid(z)), "EXT": _clip(sigmoid(A_EXT * z))}


def _read(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def dac_forecasts(base: Path) -> dict:
    """(question, made) -> {p_dac, role, date, source} from 12_mq_<ROLE>.json files dated >= FIRST_DAY.
    Accepts the list form {"forecasts": [{question, made, p}]} and the dict form {"questions": {q: {p, evidence}}}."""
    out = {}
    for f in sorted((Path(base) / "debate").glob("*/12_mq_*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        day = str(d.get("date") or d.get("as_of") or f.parent.name)[:10]
        if day < FIRST_DAY or f.parent.name < FIRST_DAY:
            continue
        role = d.get("role") or f.stem.split("_")[-1]
        items = []
        for r in d.get("forecasts") or []:
            if isinstance(r, dict):
                items.append((r.get("question"), r.get("made"), r.get("p")))
        for q, r in (d.get("questions") or {}).items():
            if not isinstance(r, dict):
                continue
            made = r.get("made")
            if not made:
                ev = [e for e in r.get("evidence") or r.get("evidence_ids") or [] if str(e).startswith(f"mq:{q}:")]
                made = ev[0].split(":")[-1] if ev else None
            items.append((q, made, r.get("p")))
        for q, made, p in items:
            if not q or not made or not isinstance(p, (int, float)) or not 0.0 <= float(p) <= 1.0:
                continue
            out.setdefault((q, made), {"p_dac": float(p), "role": role, "date": day,
                                       "source": f"{f.parent.name}/{f.name}"})
    return out


def eligible(base: Path) -> list[dict]:
    rows = _read(Path(base) / MQ_LEDGER)
    st = {r["fid"]: r for r in rows if r.get("kind") == "settle" and r.get("pit_ok", True)}
    dac = dac_forecasts(base)
    out = []
    for f in rows:
        if f.get("kind") != "forecast" or f.get("fid") != f"{f.get('question')}:{f.get('made')}":
            continue
        if f.get("verdict_at_registration") != "better" or f.get("p_use") is None or f.get("p_model") is None:
            continue
        if abs(float(f["p_use"]) - float(f["p_model"])) > 1e-9:
            continue
        if str(f.get("registered_utc") or "") < REGISTERED_UTC:
            continue
        d = dac.get((f["question"], f["made"]))
        if not d:
            continue
        s = st.get(f["fid"])
        out.append({"fid": f["fid"], "question": f["question"], "made": f["made"], "p_model": float(f["p_model"]),
                    **d, "y": None if s is None else int(s["y"])})
    return sorted(out, key=lambda r: (r["question"], r["made"], r["fid"]))


def _sha(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def append(base: Path, rows: list[dict]) -> int:
    """Append one shadow row per eligible SETTLED fid (idempotent). Order within a family fixes the stop rule."""
    p = Path(base) / LEDGER
    p.parent.mkdir(parents=True, exist_ok=True)
    have = _read(p)
    seen = {r["fid"] for r in have}
    count: dict = {}
    for r in have:
        count[r["question"]] = count.get(r["question"], 0) + 1
    new = []
    for r in rows:
        if r["y"] is None or r["fid"] in seen:
            continue
        k = count.get(r["question"], 0) + 1
        count[r["question"]] = k
        a = arms(r["p_model"], r["p_dac"])
        body = {"plan_id": PLAN_ID, "fid": r["fid"], "question": r["question"], "made": r["made"],
                "p_dac": r["p_dac"], "role": r["role"], "dac_source": r["source"], "y": r["y"],
                "p": {k2: round(v, 6) for k2, v in a.items()},
                "brier": {k2: round((v - r["y"]) ** 2, 6) for k2, v in a.items()},
                "seq": k, "after_stop": k > STOP_N, "logged_utc": _now()}
        new.append({**body, "sha256": _sha(body)})
    with p.open("a", encoding="utf-8") as fh:
        for r in new:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    return len(new)


def _hac_t(d: list[float]) -> float | None:
    from agent.evaluation.debate_gate import hac_t
    if len(d) < 3:
        return None
    m = sum(d) / len(d)
    if all(abs(x - m) < 1e-15 for x in d):
        return 0.0
    return hac_t(d)


def board(base: Path, write: bool = True) -> dict:
    from statistics import NormalDist
    rows = [r for r in _read(Path(base) / LEDGER) if not r.get("after_stop")]
    fams: dict = {}
    for r in rows:
        fams.setdefault(r["question"], []).append(r)
    out, pv = {}, {}
    for q, rs in sorted(fams.items()):
        n = len(rs)
        bm = sum(r["brier"]["MODEL"] for r in rs)
        fam = {"n": n, "stop_n": STOP_N, "status": "decided" if n >= STOP_N else "running",
               "brier_model": bm / n, "identical_share": sum(1 for r in rs if abs(r["p_dac"] - r["p"]["MODEL"]) < 1e-9) / n,
               "arms": {}}
        for a in ARMS:
            ba = sum(r["brier"][a] for r in rs)
            d = [r["brier"]["MODEL"] - r["brier"][a] for r in rs]
            t = _hac_t(d)
            fam["arms"][a] = {"brier": ba / n, "bss_vs_model": (1 - ba / bm) if bm > 0 else None,
                              "t_hac": t, "verdict": None}
            if n >= STOP_N:
                pv[(q, a)] = 1 - NormalDist().cdf(t or 0.0)
        out[q] = fam
    items = sorted(pv.items(), key=lambda kv: kv[1])
    prev, m = 0.0, len(items)
    for i, ((q, a), p) in enumerate(items):
        prev = max(prev, min(1.0, (m - i) * p))
        arm = out[q]["arms"][a]
        arm["holm_p_adj"] = prev
        arm["verdict"] = ("better" if (arm["bss_vs_model"] or 0) > 0 and (arm["t_hac"] or 0) >= T_SIG and prev < ALPHA
                          else "not_better")
    doc = {"schema": "shadow_e3_board/1", "plan_id": PLAN_ID, "spec": SPEC, "updated_utc": _now(), "families": out,
           "note": "Shadow only. No production probability, order or packet uses these arms."}
    if write:
        p = Path(base) / BOARD
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, indent=1, sort_keys=True), encoding="utf-8")
    return doc


def refresh(base: Path) -> dict:
    el = eligible(base)
    n_new = append(base, el)
    b = board(base)
    return {"eligible": len(el), "eligible_open": sum(1 for r in el if r["y"] is None), "appended": n_new,
            "families": {q: {"n": f["n"], "status": f["status"]} for q, f in b["families"].items()}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="E3 anchor+DAC shadow scoring (D-180)")
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("cmd", choices=["refresh", "show"])
    a = ap.parse_args(argv)
    base = Path(a.base_dir)
    print(json.dumps(refresh(base) if a.cmd == "refresh" else board(base, write=False), indent=1, default=str))
    return 0


def register_plan(base: Path) -> int:
    """Pre-register the E3 plan in the D-177 registry (idempotent; refuses a changed spec)."""
    from agent.hypotheses import graph as G
    return G.register(Path(base), [G.Candidate(PLAN_ID, "live_shadow", SPEC, lambda: {})])


if __name__ == "__main__":
    raise SystemExit(main())
