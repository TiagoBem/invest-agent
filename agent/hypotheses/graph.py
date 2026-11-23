"""Hypothesis factory as a graph (D-177): fan-out -> reduce in code -> fresh-context verifier -> loop with a hard cap.

Orchestration only: the factor / signal code lives elsewhere (e.g. the ML4T factor ports); a candidate supplies an
`evaluate()` callable. Pattern ("diamond" + "loop until nothing new"):

  register   every candidate is pre-registered (append-only ledger, spec digest) BEFORE any result is seen; the run
             refuses unregistered or changed candidates.
  fan_out    evaluate all candidates of a round in parallel (threads); each returns a fixed node (hyp_node/1).
  reduce     code only, no tokens: drop errors and n < min_n, keep t >= t_min, prune near-duplicates (|corr| > 0.9
             keeps the stronger).
  verify     each surviving node goes to a verifier that sees ONLY that node (fresh context, no run log): three
             skeptics -- correct (statistic recomputed from the series), current (PIT: data <= cutoff, holdout
             untouched, registered before the run), source_real (every source has a storage + AI-use licence in
             agent.core.contracts). Majority of 2/3 passes; standing rules are hard vetoes: a licence failure, a
             touched holdout, or data after the cutoff (lookahead). A late registration alone is a majority matter.
  loop       `propose(round, survivors)` may add new candidates; stop when two consecutive rounds add no new verified
             survivor, when proposals run out, or at the hard caps (max_rounds, max_trials).
  account    multiple testing across EVERYTHING tried (this run + all earlier trials in the ledger): Holm over the
             total count, plus Romano-Wolf (stationary bootstrap) on the verified set when the series align.

Ledgers (append-only, under <base>/experiments/hyp_graph/): registry.jsonl, trials.jsonl, runs.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Callable

LEDGER_DIR = Path("experiments") / "hyp_graph"
DEFAULTS = {"min_n": 60, "t_min": 2.0, "corr_max": 0.9, "alpha": 0.05, "max_rounds": 6, "max_trials": 200,
            "patience": 2, "workers": 8, "rw_boot": 1000}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Candidate:
    """`evaluate()` -> {"d": [per-period active return or loss gain, positive = good], "sources": [source ids],
    "data_max_date": ISO, "cutoff": ISO, "holdout_touched": bool, "stat_claimed": {"mean", "t"} (optional)}."""
    id: str
    family: str
    spec: dict
    evaluate: Callable[[], dict] = field(repr=False, compare=False)

    def digest(self) -> str:
        return hashlib.sha256(json.dumps({"id": self.id, "family": self.family, "spec": self.spec},
                                         sort_keys=True, default=str).encode()).hexdigest()


# ------------------------------------------------------------------ ledgers
def _ledger(base: Path, name: str) -> Path:
    p = Path(base) / LEDGER_DIR / name
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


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


def _append(p: Path, rows: list[dict]) -> None:
    with p.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True, default=str) + "\n")


def register(base: Path, cands: list[Candidate]) -> int:
    """Pre-register candidates (idempotent on id+digest). A changed spec under the same id is refused."""
    p = _ledger(base, "registry.jsonl")
    have = {r["id"]: r for r in _read(p)}
    new = []
    for c in cands:
        if c.id in have:
            if have[c.id]["digest"] != c.digest():
                raise ValueError(f"{c.id}: spec changed after registration; register a new id/version")
            continue
        new.append({"id": c.id, "family": c.family, "digest": c.digest(), "spec": c.spec, "registered_utc": _now()})
    _append(p, new)
    return len(new)


# ------------------------------------------------------------------ nodes
def _t(d: list[float]) -> tuple[float, float]:
    from agent.evaluation.debate_gate import hac_t
    n = len(d)
    m = sum(d) / n if n else 0.0
    t = hac_t(d) if n >= 3 else None
    return m, (0.0 if t is None else t)


def node_of(c: Candidate, rnd: int, reg: dict) -> dict:
    try:
        r = c.evaluate() or {}
        d = [float(x) for x in r.get("d") or []]
        if any(math.isnan(x) or math.isinf(x) for x in d):
            raise ValueError("non-finite values in series")
        m, t = _t(d) if d else (0.0, 0.0)
        status = "ok" if d else "insufficient_data"
        err = None
    except Exception as e:  # noqa: BLE001 - a failing node is recorded, not fatal
        r, d, m, t, status, err = {}, [], 0.0, 0.0, "error", f"{type(e).__name__}: {e}"
    return {"schema": "hyp_node/1", "id": c.id, "family": c.family, "status": status, "round": rnd, "n": len(d),
            "d": d, "stat": {"mean": m, "t": t, "claimed": r.get("stat_claimed")},
            "sources": list(r.get("sources") or []),
            "pit": {"data_max_date": r.get("data_max_date"), "cutoff": r.get("cutoff"),
                    "holdout_touched": bool(r.get("holdout_touched", False)),
                    "registered_utc": (reg.get(c.id) or {}).get("registered_utc")},
            "error": err}


def fan_out(cands: list[Candidate], rnd: int, reg: dict, workers: int) -> list[dict]:
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        return list(ex.map(lambda c: node_of(c, rnd, reg), cands))


def _corr(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n < 3:
        return 0.0
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def reduce_nodes(nodes: list[dict], cfg: dict) -> tuple[list[dict], dict]:
    """Prune in code. Returns (kept, reasons{id: why dropped})."""
    why, ok = {}, []
    for n in nodes:
        if n["status"] != "ok":
            why[n["id"]] = n["status"] + (f": {n['error']}" if n.get("error") else "")
        elif n["n"] < cfg["min_n"]:
            why[n["id"]] = f"n {n['n']} < {cfg['min_n']}"
        elif n["stat"]["t"] < cfg["t_min"]:
            why[n["id"]] = f"t {n['stat']['t']:.2f} < {cfg['t_min']}"
        else:
            ok.append(n)
    ok.sort(key=lambda n: -n["stat"]["t"])
    kept = []
    for n in ok:
        dup = next((k for k in kept if abs(_corr(n["d"], k["d"])) > cfg["corr_max"]), None)
        if dup:
            why[n["id"]] = f"near-duplicate of {dup['id']}"
        else:
            kept.append(n)
    return kept, why


# ------------------------------------------------------------------ verifier (fresh context: sees one node only)
def verify(node: dict, run_started_utc: str, tol: float = 1e-9) -> dict:
    d = node.get("d") or []
    m, t = _t(d) if d else (0.0, 0.0)
    cl = (node.get("stat") or {}).get("claimed") or {}
    correct_ok = bool(d) and abs(m - node["stat"]["mean"]) <= tol and abs(t - node["stat"]["t"]) <= 1e-6
    note = "recomputed mean/t match"
    if correct_ok and cl:
        if "mean" in cl and abs(float(cl["mean"]) - m) > max(1e-6, 0.01 * abs(m)):
            correct_ok, note = False, f"claimed mean {cl['mean']} != recomputed {m:.6g}"
        if "t" in cl and abs(float(cl["t"]) - t) > 0.1:
            correct_ok, note = False, f"claimed t {cl['t']} != recomputed {t:.3f}"
    pit = node.get("pit") or {}
    cur_ok, cur_note, pit_veto = True, "data within cutoff, holdout untouched, registered before run", False
    if pit.get("holdout_touched"):
        cur_ok, cur_note, pit_veto = False, "holdout touched", True
    elif not pit.get("data_max_date") or not pit.get("cutoff") or str(pit["data_max_date"]) > str(pit["cutoff"]):
        cur_ok, cur_note, pit_veto = False, f"data_max_date {pit.get('data_max_date')} vs cutoff {pit.get('cutoff')}", True
    elif not pit.get("registered_utc") or pit["registered_utc"] > run_started_utc:
        cur_ok, cur_note = False, "not pre-registered before the run"
    from agent.core import contracts as C
    src_ok, licence_veto, bad = bool(node.get("sources")), False, []
    for s in node.get("sources") or []:
        try:
            C.require(s, "storage")
            C.require(s, "ai_use")
        except Exception as e:  # noqa: BLE001 - LicenceError or unknown source
            src_ok, licence_veto = False, True
            bad.append(f"{s}: {e}")
    sk = {"correct": {"pass": correct_ok, "note": note},
          "current": {"pass": cur_ok, "note": cur_note},
          "source_real": {"pass": src_ok, "note": "; ".join(bad) or ("no sources declared" if not src_ok else
                                                                      "all sources licensed for storage + AI use")}}
    passes = sum(1 for v in sk.values() if v["pass"])
    verdict = "pass" if passes >= 2 and not (licence_veto or pit_veto) else "fail"
    return {"schema": "verifier_verdict/1", "id": node["id"], "skeptics": sk, "passes": passes, "verdict": verdict,
            "licence_veto": licence_veto, "pit_veto": pit_veto}


# ------------------------------------------------------------------ multiple testing
def holm(pvals: dict, total: int) -> dict:
    """Holm step-down over `total` tests (untested ones count with p = 1)."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    out, prev = {}, 0.0
    for i, (k, p) in enumerate(items):
        adj = min(1.0, max(prev, (total - i) * p))
        out[k], prev = adj, adj
    return out


def account(base: Path, verified: list[dict], tried_this_run: int, cfg: dict) -> dict:
    prior = len(_read(_ledger(base, "trials.jsonl")))
    total = prior + tried_this_run
    nd = NormalDist()
    p1 = {n["id"]: 1 - nd.cdf(n["stat"]["t"]) for n in verified}
    adj = holm(p1, max(total, len(p1))) if p1 else {}
    rw = None
    lens = {len(n["d"]) for n in verified}
    if len(verified) >= 1 and len(lens) == 1 and lens.pop() >= 10:
        from agent.hypotheses.multiple_testing_v2 import romano_wolf
        res = romano_wolf([n["d"] for n in verified], n_boot=int(cfg["rw_boot"]))
        rw = {n["id"]: round(r["p_adj"], 4) for n, r in zip(verified, res)}
    return {"tried_prior": prior, "tried_this_run": tried_this_run, "tried_total": total, "alpha": cfg["alpha"],
            "p_one_sided": {k: round(v, 6) for k, v in p1.items()},
            "holm_adj_over_total": {k: round(v, 6) for k, v in adj.items()},
            "romano_wolf_adj_verified_set": rw,
            "note": "Holm counts every trial ever logged in this ledger, not only the survivors."}


# ------------------------------------------------------------------ loop
def run(base: Path, propose: Callable[[int, list[dict]], list[Candidate]], cfg: dict | None = None,
        run_id: str | None = None) -> dict:
    cfg = {**DEFAULTS, **(cfg or {})}
    started = _now()
    reg = {r["id"]: r for r in _read(_ledger(base, "registry.jsonl"))}
    tried: set = {r["id"] for r in _read(_ledger(base, "trials.jsonl"))}
    rounds, verified, quiet, stop, n_tried = [], [], 0, None, 0
    for rnd in range(1, int(cfg["max_rounds"]) + 1):
        cands = [c for c in (propose(rnd, list(verified)) or []) if c.id not in tried]
        unreg = [c.id for c in cands if c.id not in reg or reg[c.id]["digest"] != c.digest()]
        if unreg:
            raise ValueError(f"not pre-registered (or spec changed): {unreg}")
        room = int(cfg["max_trials"]) - n_tried
        if room <= 0:
            stop = "max_trials"
            break
        cands = cands[:room]
        nodes = fan_out(cands, rnd, reg, int(cfg["workers"])) if cands else []
        n_tried += len(nodes)
        tried.update(c.id for c in cands)
        kept, dropped = reduce_nodes(nodes, cfg)
        verdicts = [verify(n, started) for n in kept]
        new = [n for n, v in zip(kept, verdicts) if v["verdict"] == "pass"
               and all(abs(_corr(n["d"], s["d"])) <= cfg["corr_max"] for s in verified)]
        verified.extend(new)
        _append(_ledger(base, "trials.jsonl"),
                [{"run_id": run_id, "round": rnd, "id": n["id"], "family": n["family"], "status": n["status"],
                  "n": n["n"], "t": round(n["stat"]["t"], 4), "mean": n["stat"]["mean"], "at_utc": _now(),
                  "dropped": dropped.get(n["id"]),
                  "verdict": next((v["verdict"] for v in verdicts if v["id"] == n["id"]), None)} for n in nodes])
        rounds.append({"round": rnd, "candidates": len(cands), "kept_after_reduce": len(kept),
                       "verified_new": [n["id"] for n in new], "dropped": dropped,
                       "verdicts": {v["id"]: {k: s["pass"] for k, s in v["skeptics"].items()} | {"verdict": v["verdict"]}
                                    for v in verdicts}})
        quiet = 0 if new else quiet + 1
        if not cands and rnd > 1 and quiet >= int(cfg["patience"]):
            stop = "no_new_proposals"
            break
        if quiet >= int(cfg["patience"]):
            stop = f"{cfg['patience']}_rounds_without_new_survivor"
            break
        if n_tried >= int(cfg["max_trials"]):
            stop = "max_trials"
            break
    stop = stop or "max_rounds"
    mt = account(base, verified, 0, cfg)  # trials of this run are already in the ledger
    survivors = [n["id"] for n in verified if mt["holm_adj_over_total"].get(n["id"], 1.0) < cfg["alpha"]]
    out = {"schema": "hyp_graph_run/1", "run_id": run_id, "started_utc": started, "finished_utc": _now(),
           "config": cfg, "rounds": rounds, "stop_reason": stop, "tried_total": mt["tried_total"],
           "tried_this_run": n_tried, "verified": [n["id"] for n in verified], "multiple_testing": mt,
           "survivors": survivors,
           "next": "Survivors enter the simulation as shadow candidate signals only; promotion still needs BSS > 0 "
                   "out of sample (n >= 30, HAC t >= 2) in the normal harness."}
    _append(_ledger(base, "runs.jsonl"), [{k: v for k, v in out.items() if k != "rounds"} | {"n_rounds": len(rounds)}])
    return out
