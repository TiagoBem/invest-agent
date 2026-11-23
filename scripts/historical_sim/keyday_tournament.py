"""Key-day tournament adapter (D-156): the live tournament format on Westworld key days, without touching keyday.py.

Order (D-154 protocol blind_r0_reveal_r1 is kept):
  1. QNT and MAC write keyday/answers/<rid>/<ROLE>.r0.json blind (keyday request .md only).
  2. ORQ runs `python3 -m scripts.historical_sim.keyday reveal <rid>` (refuses without both r0 files).
  3. `python3 -m scripts.historical_sim.keyday_tournament sync <rid>` turns each r0 commit into one tournament thesis
     per series under keyday/tournament/<rid>/<series>/R0/<ROLE>.json and seals round 0 (hashes in the ledger).
  4. `... keyday_tournament next <rid>`: which bots to wake (ADV, QNT, MAC, JUI, RSK; EXE writes its usual
     answers/<rid>/EXE.json note) and with which delta file; rounds R1..n until no new material attack, then F, then
     RSK signs SIZE for each series winner. D-172: tournaments sealed by this adapter carry a ledger `policy`
     event (early stop after a decision-stable round >= R2, F skipped when every survivor is climatology,
     compact relay deltas); tournaments sealed before D-172 have no such event and are unchanged.
  5. `... keyday_tournament assemble <rid> --out <file>` builds the answer in keyday.ANSWER_SCHEMA (m0_after = winner
     p, weight = RSK signed weight capped at 0.03) and prints the `keyday answer <rid> <file>` command for ORQ.
The bot-facing deltas never include the scripted-host shadow, BASE p or rule draft before the reveal; after the
reveal the reveal file is the bots' own reading (keyday.py writes it). Scores go to the per-bot board under context
westworld_keyday (hindsight-selected: never promotes).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agent.debate import tournament as T  # noqa: E402

KD = Path(__file__).resolve().parents[2] / "studies" / "historical_sim" / "advanced_lived" / "keyday"


def troot(rid: str, series: str, kd: Path = KD) -> Path:
    return kd / "tournament" / rid / series / "rounds"


# D-172 early stop (see keyday/README.md): after round >= 2 with rulings in, if no role moved p by more than
# EARLY_STOP_TOL, no stance/leader change and no elimination, the attack phase ends; all-climatology
# survivors skip F and go to SIZE. Owner doctrine kept: no round cap while challenge still changes the decision.
EARLY_STOP_TOL = 0.01
EARLY_STOP_MIN_ROUND = 2


def sync(rid: str, kd: Path = KD, early_stop: bool = True) -> dict:
    ans = kd / "answers" / rid
    led = [json.loads(x) for x in (kd / "ledger.jsonl").read_text().splitlines() if x.strip()]
    if not any(r.get("event") == "revealed" and r.get("request_id") == rid for r in led):
        raise T.TournamentError("keyday reveal has not run for this request (order: r0 -> reveal -> rounds)")
    r0 = {}
    for role in ("QNT", "MAC"):
        p = ans / f"{role}.r0.json"
        if not p.exists():
            raise T.TournamentError(f"missing {p.name}")
        r0[role] = json.loads(p.read_text())
    series = sorted(set().union(*[set((d.get("targets") or {})) for d in r0.values()]))
    out = {}
    for s in series:
        root = troot(rid, s, kd)
        (root / "R0").mkdir(parents=True, exist_ok=True)
        for role, d in r0.items():
            t = (d.get("targets") or {}).get(s)
            if not t:
                continue
            th = {"thesis_id": f"{role}-{rid[:8]}-{s}-v0", "kind": "forecast", "question": f"{s} next print up",
                  "mechanism": t.get("why") or "", "resolution": "Westworld settle of the next print (lessons.jsonl)",
                  "horizon": "next print", "p": float(t["p"]), "baseline": float(t.get("baseline", 0.5)),
                  "evidence_ids": t.get("evidence") or ["packet"], "series": s}
            (root / "R0" / f"{role}.json").write_text(json.dumps(
                {"role": role, "round": 0, "blind": True, "theses": [th], "source": f"answers/{rid}/{role}.r0.json"}))
        if not any(r.get("event") == "sealed" for r in T.read_ledger(root)):
            T.seal(root)
            # D-172: only tournaments sealed from now on opt in; answered key days keep their original rule.
            if early_stop:
                T._append(root, {"event": "policy", "key": T.EARLY_STOP_KEY, "tol": EARLY_STOP_TOL,
                                 "min_round": EARLY_STOP_MIN_ROUND, "compact_relay": True,
                                 "climatology": _climatology(rid, s, kd), "decision": "D-172"})
        out[s] = str(root)
    return out


def _climatology(rid: str, series: str, kd: Path = KD):
    """PIT base rate of the series from the key-day request packet (bt:climatology), or None."""
    for p in sorted((kd / "requests").glob(f"*_{rid}.json")):
        try:
            v = json.loads(p.read_text())["packet"]["climatology"]["series"][series]["base_rate_up"]
            return float(v)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None
    return None


def next_all(rid: str, kd: Path = KD) -> dict:
    res = {}
    for d in sorted((kd / "tournament" / rid).glob("*/rounds")):
        st = T.next_actions(d)
        res[d.parent.name] = {"phase": st["phase"], "wake": st["wake"], "messages": st.get("messages")}
        if st.get("early_stop"):
            res[d.parent.name]["early_stop"] = {**st["early_stop"], "f_skipped": st.get("f_skipped")}
    return res


def assemble(rid: str, kd: Path = KD) -> dict:
    targets, roles = {}, {}
    for d in sorted((kd / "tournament" / rid).glob("*/rounds")):
        st = T.record(d)
        if st.get("phase") != "DONE":
            raise T.TournamentError(f"{d.parent.name}: not done ({st.get('phase')})")
        w = st["theses"][st["winner"]]
        size = st["size"]
        wt = 0.0 if size["veto"] else max(-0.03, min(0.03, float(size["weight"])))
        targets[d.parent.name] = {"m0_after": float(w["p"]), "weight": wt,
                                  "roles": {"winner": {"p": float(w["p"]), "why": w["mechanism"][:400],
                                                       "owner": st["owner"][st["winner"]]}},
                                  "adv_attack": "; ".join(f"{h['thesis_id']} {h['event']}" for h in st["history"])[:400]
                                  or "no upheld attack", "evidence": w.get("evidence_ids") or []}
    # D-167: validate_lived_roles needs a numeric p per debater. Use the mean of each role's own
    # final thesis p across series (its last-owned thesis id); fall back to the winners' mean.
    win_mean = sum(t["m0_after"] for t in targets.values()) / max(1, len(targets))
    role_p = {}
    for role in ("QNT", "MAC"):
        ps = []
        for d in sorted((kd / "tournament" / rid).glob("*/rounds")):
            st = T.record(d)
            own = [tid for tid, o in st["owner"].items() if o == role and tid in st["theses"]]
            if own:
                ps.append(float(st["theses"][own[-1]]["p"]))
        role_p[role] = round(sum(ps) / len(ps), 4) if ps else round(win_mean, 4)
    roles = {"QNT": {"p": role_p["QNT"], "why": "own final tournament thesis p (mean over series); see ledger"},
             "MAC": {"p": role_p["MAC"], "why": "own final tournament thesis p (mean over series); see ledger"},
             "ADV": {"fresh_context": True, "objection": "tournament attacks (ledger)", "lenses": {
                 k: {"material": False, "note": "see tournament ledger"} for k in ("correct", "current", "source_real")}},
             "JUI": {"scoreable": True}, "RSK": {"veto": all(t["weight"] == 0 for t in targets.values())},
             "EXE": {"chooses_size": False}}
    return {"targets": targets, "roles": roles, "lesson": "tournament winner per series; see ledger",
            "protocol": "tournament/D-156"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("sync", "next", "assemble"))
    ap.add_argument("rid")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "sync":
            out = sync(a.rid)
        elif a.cmd == "next":
            out = next_all(a.rid)
        else:
            out = assemble(a.rid)
            if a.out:
                Path(a.out).write_text(json.dumps(out, indent=1))
                out = {"file": a.out, "next": f"python3 -m scripts.historical_sim.keyday answer {a.rid} {a.out}"}
    except T.TournamentError as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
