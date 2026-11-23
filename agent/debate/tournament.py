"""DAC thesis tournament: file-based, one session per bot, ORQ only relays (D-156; owner t288u).

Layout (debate/<date>/rounds/ or any root):
  R0/<ROLE>.json            blind round-0 thesis list of each thesis-capable bot (QNT, MAC required; ADV, RSK, JUI
                            may propose alternatives). Written without seeing anything but the packet.
  R<n>/<ROLE>.json          round n (n >= 1): defences of this bot's theses against the attacks of round n-1,
                            attacks on the other bots' live theses, revisions and withdrawals.
  R<n>/JUI_ruling.json      JUI rules on every material attack of round n-1 after reading the defences of round n.
  F/<ROLE>.json             final head-to-head: each bot ranks the surviving theses by expected usefulness.
  SIZE/RSK.json             RSK sizes ONLY the winner (rsk_size/2, signed).
  _to_<ROLE>_R<n>.json      the delta each bot reads for round n (written by this driver; only what changed).
  ledger.jsonl              append-only, hash-chained: sealed, round_closed, eliminated, revised, converged,
                            ranking, winner, sized. JUI's record of every round and every elimination reason.
  state.json                derived state (never a source of truth; rebuilt from files + ledger).

Rules enforced in code (no language model here):
  * Blindness: R0 files are sealed (sha256 in the ledger) before any bot sees another thesis; an R0 file that
    changes after sealing is refused. R0 deltas carry no other bot's thesis, no automatic/host answer, no rule draft.
  * Elimination: a material attack of round n-1 is UPHELD when the owner concedes it, does not answer it in round n,
    or JUI rules it upheld. An upheld attack eliminates the thesis unless the owner revised it in round n (the revision
    is a new version id; the old id is eliminated and the new one can be attacked again).
  * Convergence: no fixed round cap. The attack phase stops after a round with no new material attack, no revision
    and no probability change (D-124). One survivor -> winner. Several -> one F round of rankings; the winner is the
    instant-runoff (repeated elimination of the weakest) of those rankings, ties broken by the deterministic
    usefulness key (scoreable, promoted second channel, expected edge after costs, smaller max loss).
  * Sizing: only SIZE/RSK.json written by RSK, for the winner, with `signed_by: RSK` and `body_sha256`.
  * Deltas: each bot reads only `_to_<ROLE>_R<n>.json` (attacks on its theses, new or revised theses, rulings), not
    the whole packet again (quota).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dac_tournament/1"
REQUIRED_R0 = ("QNT", "MAC")
OPTIONAL_R0 = ("ADV", "RSK", "JUI")
DEBATERS = ("QNT", "MAC", "ADV", "RSK", "JUI")
LENSES = ("lookahead", "base_rate", "evidence_real", "horizon", "sizing", "costs", "scoreability", "mechanism",
          "other")
P_EPS = 1e-4
_ID = re.compile(r"^[A-Z]{3}-[0-9A-Za-z._:-]+$")


class TournamentError(ValueError):
    pass


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(p: Path):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as e:
        raise TournamentError(f"{p.name}: invalid JSON ({e})") from e


# ------------------------------------------------------------------ ledger
def read_ledger(root: Path) -> list[dict]:
    p = Path(root) / "ledger.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _append(root: Path, event: dict) -> dict:
    rows = read_ledger(root)
    body = {"at_utc": _now(), **event, "prev_hash": rows[-1]["entry_hash"] if rows else None}
    body["entry_hash"] = _sha(body)
    with (Path(root) / "ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(body, sort_keys=True) + "\n")
    return body


def verify_ledger(root: Path) -> bool:
    prev = None
    for r in read_ledger(root):
        b = {k: v for k, v in r.items() if k != "entry_hash"}
        if r.get("prev_hash") != prev or _sha(b) != r.get("entry_hash"):
            return False
        prev = r["entry_hash"]
    return True


# ------------------------------------------------------------------ validation
def _p(x, where):
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise TournamentError(f"{where}: probability must be a number")
    if not 0.0 <= v <= 1.0:
        raise TournamentError(f"{where}: probability outside [0,1]")
    return v


def validate_thesis(t: dict, role: str) -> dict:
    where = f"{role} thesis {t.get('thesis_id')}"
    tid = str(t.get("thesis_id") or "")
    if not _ID.match(tid) or not tid.startswith(role + "-"):
        raise TournamentError(f"{where}: thesis_id must start with '{role}-'")
    for k in ("question", "mechanism", "resolution", "horizon"):
        if not isinstance(t.get(k), str) or not t[k].strip():
            raise TournamentError(f"{where}: {k} must be a non-empty string")
    _p(t.get("p"), where)
    _p(t.get("baseline"), where + " baseline")
    if not isinstance(t.get("evidence_ids"), list) or not t["evidence_ids"]:
        raise TournamentError(f"{where}: evidence_ids must be a non-empty list")
    if t.get("kind", "trade") == "trade":
        if t.get("direction") not in ("long", "short") or not t.get("symbol"):
            raise TournamentError(f"{where}: a trade thesis needs symbol and direction long|short")
        # D-160: every trade thesis carries explicit target + invalidation (stock-pitch levels).
        pitch_errs: list[str] = []
        from agent.debate.contracts import validate_pitch_levels
        validate_pitch_levels(t, pitch_errs, required=True)
        if pitch_errs:
            raise TournamentError(f"{where}: " + "; ".join(pitch_errs))
    for k in ("expected_move_bps", "cost_bps"):
        if k in t and not isinstance(t[k], (int, float)):
            raise TournamentError(f"{where}: {k} must be a number")
    return t


def validate_r0(doc: dict, role: str) -> list[dict]:
    if doc.get("role") != role or doc.get("round") != 0:
        raise TournamentError(f"R0/{role}.json: role must be {role} and round 0")
    if doc.get("blind") is not True:
        raise TournamentError(f"R0/{role}.json: blind must be true (written before reading any other thesis)")
    ths = doc.get("theses") or []
    if role in REQUIRED_R0 and not ths:
        raise TournamentError(f"R0/{role}.json: {role} must propose at least one thesis (always-bet, D-125)")
    for k in ("saw_other_theses", "saw_host_answer", "saw_rule_draft"):
        if doc.get(k):
            raise TournamentError(f"R0/{role}.json: {k} is true; round 0 is not blind")
    return [validate_thesis(t, role) for t in ths]


def validate_round(doc: dict, role: str, n: int) -> dict:
    if doc.get("role") != role or doc.get("round") != n:
        raise TournamentError(f"R{n}/{role}.json: role must be {role} and round {n}")
    _aliases = {"defenses": "defences", "revised_theses": "revisions", "revision": "revisions",
                "defence": "defences", "defense": "defences", "withdrawn": "withdraw", "withdrawals": "withdraw"}
    bad = {k: v for k, v in _aliases.items() if k in doc and doc.get(k)}
    if bad:
        raise TournamentError(f"R{n}/{role}.json: unknown key(s) {sorted(bad)}; use "
                              + ", ".join(f"'{v}' instead of '{k}'" for k, v in sorted(bad.items()))
                              + " (fail closed: an unread defence/revision would eliminate the thesis)")
    for a in doc.get("attacks") or []:
        w = f"R{n}/{role} attack {a.get('attack_id')}"
        if not a.get("attack_id") or not a.get("target_thesis_id"):
            raise TournamentError(f"{w}: attack_id and target_thesis_id required")
        if a.get("lens") not in LENSES:
            raise TournamentError(f"{w}: lens must be one of {LENSES}")
        if not isinstance(a.get("material"), bool) or not str(a.get("claim") or "").strip():
            raise TournamentError(f"{w}: material (bool) and claim required")
        if a["material"]:
            _p(a.get("p_materializes"), w)
            if not str(a.get("resolution") or "").strip():
                raise TournamentError(f"{w}: a material attack needs a resolution rule (how it is proved right/wrong)")
    for d in doc.get("defences") or []:
        if not d.get("attack_id") or not isinstance(d.get("concede"), bool):
            raise TournamentError(f"R{n}/{role} defence: attack_id and concede (bool) required")
        if not d["concede"] and not str(d.get("rebuttal") or "").strip():
            raise TournamentError(f"R{n}/{role} defence {d['attack_id']}: rebuttal required unless conceding")
    for r in doc.get("revisions") or []:
        if not r.get("replaces"):
            raise TournamentError(f"R{n}/{role} revision: replaces (old thesis id) required")
        validate_thesis(r.get("thesis") or {}, role)
        if not str(r.get("change_reason") or "").strip():
            raise TournamentError(f"R{n}/{role} revision: change_reason required")
    return doc


# ------------------------------------------------------------------ state machine
EARLY_STOP_KEY = "keyday_early_stop"


def early_stop_policy(led: list[dict]) -> dict | None:
    """D-172 opt-in policy (ledger event written by the key-day adapter only; live DAC never writes it).

    Tournaments without this event (every live DAC and every key day answered before D-172) keep the
    D-124/D-156 convergence rule bit-for-bit.
    """
    return next((r for r in led if r.get("event") == "policy" and r.get("key") == EARLY_STOP_KEY), None)


def _clim_ref(t: dict, pol: dict) -> float:
    c = pol.get("climatology")
    return float(c) if isinstance(c, (int, float)) else float(t["baseline"])


def _side(t: dict, pol: dict, tol: float) -> int:
    d = float(t["p"]) - _clim_ref(t, pol)
    return 0 if abs(d) <= tol else (1 if d > 0 else -1)


def _snapshot(theses: dict, status: dict, owner: dict, pol: dict, tol: float) -> dict:
    """Decision state per role: live thesis p and stance (side of climatology), plus the usefulness leader."""
    live = sorted(t for t, s in status.items() if s == "live")
    by_role: dict[str, list] = {}
    for t in live:
        by_role.setdefault(owner[t], []).append((float(theses[t]["p"]), _side(theses[t], pol, tol)))
    lead = max(live, key=lambda t: usefulness_key(theses[t])) if live else None
    return {"roles": {r: sorted(v) for r, v in by_role.items()}, "leader_role": owner.get(lead),
            "leader_side": _side(theses[lead], pol, tol) if lead else None}


def _decision_stable(a: dict, b: dict, tol: float) -> tuple[bool, str]:
    if a["roles"].keys() != b["roles"].keys():
        return False, "role set of live theses changed"
    for r, xs in a["roles"].items():
        ys = b["roles"][r]
        if len(xs) != len(ys):
            return False, f"{r}: number of live theses changed"
        for (p0, s0), (p1, s1) in zip(xs, ys):
            if abs(p1 - p0) > tol:
                return False, f"{r}: p moved {p0:.4f}->{p1:.4f}"
            if s0 != s1:
                return False, f"{r}: stance changed"
    if (a["leader_role"], a["leader_side"]) != (b["leader_role"], b["leader_side"]):
        return False, "leader changed"
    return True, "no role moved p by more than tol, no stance or leader change, no elimination"


def _round_dirs(root: Path) -> list[int]:
    return sorted(int(p.name[1:]) for p in Path(root).glob("R*") if p.is_dir() and p.name[1:].isdigit())


def compute(root: Path, roles_r0: tuple = REQUIRED_R0 + OPTIONAL_R0) -> dict:
    """Pure read of the files + ledger. Returns the state and what each bot must do next."""
    root = Path(root)
    led = read_ledger(root)
    sealed = next((r for r in led if r.get("event") == "sealed"), None)
    theses: dict[str, dict] = {}
    status: dict[str, str] = {}
    owner: dict[str, str] = {}
    history = []
    r0 = {}
    for role in roles_r0:
        doc = _load(root / "R0" / f"{role}.json")
        if doc is None:
            continue
        r0[role] = doc
        for t in validate_r0(doc, role):
            theses[t["thesis_id"]] = t
            status[t["thesis_id"]] = "live"
            owner[t["thesis_id"]] = role
    # required roles must write theses; optional proposers (not in quota-compact mode) are woken too and may
    # write an empty theses list. Seal needs only the required ones (ORQ seals after the 20-min wait).
    missing_r0 = [r for r in roles_r0 if r not in r0]
    if sealed:
        for role, h in sealed["r0_sha256"].items():
            doc = r0.get(role)
            if doc is None or _sha(doc) != h:
                raise TournamentError(f"R0/{role}.json changed or vanished after sealing")
    st = {"schema": SCHEMA, "root": str(root), "sealed": bool(sealed), "missing_r0": missing_r0,
          "theses": theses, "status": status, "owner": owner, "rounds": [], "phase": None, "wake": {}}
    if not sealed:
        st["phase"] = "R0"
        st["wake"] = {r: "R0" for r in missing_r0}
        return st
    prev_attacks: dict[str, dict] = {}
    seen_attack_keys: set = set()
    converged = False
    early = None
    pol = early_stop_policy(led)
    tol = float((pol or {}).get("tol", 0.01))
    if pol:
        st["policy"] = {k: pol.get(k) for k in ("tol", "min_round", "climatology", "compact_relay")}
    n_done = 0
    for n in _round_dirs(root):
        if n == 0:
            continue
        before = _snapshot(theses, status, owner, pol, tol) if pol else None
        active = sorted({owner[t] for t, s in status.items() if s == "live"} | set(DEBATERS))
        docs = {}
        for role in DEBATERS:
            d = _load(root / f"R{n}" / f"{role}.json")
            if d is not None:
                docs[role] = validate_round(d, role, n)
        expected = [r for r in DEBATERS if r in active]
        ruling = _load(root / f"R{n}" / "JUI_ruling.json") if prev_attacks else {"rulings": []}
        need_ruling = bool([a for a in prev_attacks.values() if a["material"]])
        complete = all(r in docs for r in expected) and (ruling is not None or not need_ruling)
        if not complete:
            st["phase"] = f"R{n}"
            waiting = [r for r in expected if r not in docs]
            st["wake"] = {r: f"R{n}" for r in waiting}
            if not waiting and need_ruling and ruling is None:
                st["wake"] = {"JUI": f"R{n}/JUI_ruling"}
            st["rounds"].append({"n": n, "complete": False})
            return st
        # adjudicate attacks of round n-1
        defences = {}
        for role, d in docs.items():
            for df in d.get("defences") or []:
                defences[df["attack_id"]] = (role, df)
        rulings = {r["attack_id"]: r for r in (ruling or {}).get("rulings") or []}
        revised_now = {}
        changed = False
        for role, d in docs.items():
            for rv in d.get("revisions") or []:
                old = rv["replaces"]
                if owner.get(old) != role or status.get(old) != "live":
                    raise TournamentError(f"R{n}/{role}: cannot revise {old} (not its live thesis)")
                revised_now[old] = rv
            for tid in d.get("withdraw") or []:
                if owner.get(tid) == role and status.get(tid) == "live":
                    status[tid] = "withdrawn"
                    history.append({"round": n, "thesis_id": tid, "event": "withdrawn"})
                    changed = True
        upheld_on: dict[str, list] = {}
        for aid, a in prev_attacks.items():
            if not a["material"] or status.get(a["target_thesis_id"]) != "live":
                continue
            tgt = a["target_thesis_id"]
            df = defences.get(aid)
            if df is None or df[0] != owner[tgt]:
                verdict, why = True, "not answered by the thesis owner"
            elif df[1]["concede"]:
                verdict, why = True, "conceded"
            else:
                r = rulings.get(aid) if owner[tgt] != "JUI" else None
                if owner[tgt] == "JUI":
                    verdict, why = True, "JUI cannot rule on its own thesis; rebutted attacks on it stand (revise instead)"
                elif r is None:
                    verdict, why = True, "rebuttal not ruled by JUI (fail closed)"
                else:
                    verdict, why = bool(r.get("upheld")), str(r.get("reason") or "")
            if verdict:
                upheld_on.setdefault(tgt, []).append({"attack_id": aid, "by": a["by"], "lens": a["lens"], "why": why})
        for tgt, ups in upheld_on.items():
            if tgt in revised_now:
                continue
            status[tgt] = "eliminated"
            history.append({"round": n, "thesis_id": tgt, "event": "eliminated", "upheld": ups})
            changed = True
        for old, rv in revised_now.items():
            new = rv["thesis"]
            if new["thesis_id"] in theses:
                raise TournamentError(f"R{n}: revision id {new['thesis_id']} already used (versions are immutable)")
            status[old] = "revised"
            theses[new["thesis_id"]] = new
            status[new["thesis_id"]] = "live"
            owner[new["thesis_id"]] = owner[old]
            history.append({"round": n, "thesis_id": old, "event": "revised", "new": new["thesis_id"],
                            "p_change": abs(float(new["p"]) - float(theses[old]["p"])) > P_EPS,
                            "upheld": upheld_on.get(old, []), "reason": rv["change_reason"]})
            changed = True
        # new attacks of round n (on live theses only)
        prev_attacks = {}
        new_material = 0
        for role, d in docs.items():
            for a in d.get("attacks") or []:
                tgt = a["target_thesis_id"]
                if status.get(tgt) != "live":
                    continue
                if owner.get(tgt) == role:
                    raise TournamentError(f"R{n}/{role}: cannot attack its own thesis {tgt}")
                key = (tgt, a["lens"], re.sub(r"\W+", " ", a["claim"].lower()).strip()[:160])
                repeat = key in seen_attack_keys
                seen_attack_keys.add(key)
                prev_attacks[a["attack_id"]] = {**a, "by": role, "repeat": repeat,
                                                "material": a["material"] and not repeat}
                new_material += int(a["material"] and not repeat)
        n_done = n
        st["rounds"].append({"n": n, "complete": True, "new_material_attacks": new_material, "changed": changed})
        if new_material == 0 and not changed:
            converged = True
            break
        # D-172 (opt-in): stop the attack phase once a round whose rulings are in (n >= min_round) left the
        # decision unchanged: no elimination/withdrawal, no role p moved by more than tol, no stance flip
        # around climatology, same leader. New attacks raised in that round stay on record as unadjudicated.
        if pol and n >= int(pol.get("min_round", 2)):
            lost = [h for h in history if h["round"] == n and h["event"] in ("eliminated", "withdrawn")]
            ok, why = _decision_stable(before, _snapshot(theses, status, owner, pol, tol), tol)
            if not lost and ok:
                converged = True
                early = {"round": n, "tol": tol, "reason": why, "unadjudicated_material_attacks": new_material}
                break
    live = sorted(t for t, s in status.items() if s == "live")
    st.update(status=status, theses=theses, owner=owner, history=history, live=live, converged=converged,
              open_attacks=sorted(prev_attacks), early_stop=early)
    if not converged:
        n = n_done + 1
        st["phase"] = f"R{n}"
        st["wake"] = {r: f"R{n}" for r in DEBATERS}
        return st
    if not live:
        st["phase"] = "NO_SURVIVOR"
        st["wake"] = {r: "R0-again" for r in REQUIRED_R0}
        return st
    if len(live) == 1:
        st["winner"] = live[0]
    elif early and all(abs(float(theses[t]["p"]) - _clim_ref(theses[t], pol)) <= tol for t in live):
        # D-172: every survivor is climatology (no edge to rank): skip F; deterministic usefulness key picks.
        st["winner"] = max(live, key=lambda t: usefulness_key(theses[t]))
        st["f_skipped"] = "all survivors at climatology within tol"
    else:
        rankings = {}
        for role in DEBATERS:
            d = _load(root / "F" / f"{role}.json")
            if d is not None:
                rk = [t for t in d.get("ranking") or [] if t in live]
                if sorted(rk) != live:
                    raise TournamentError(f"F/{role}.json must rank every survivor exactly once: {live}")
                rankings[role] = rk
        missing = [r for r in DEBATERS if r not in rankings]
        if missing:
            st["phase"] = "F"
            st["wake"] = {r: "F" for r in missing}
            return st
        st["winner"], st["runoff"] = runoff(rankings, {t: theses[t] for t in live})
    size = _load(root / "SIZE" / "RSK.json")
    if size is None:
        st["phase"] = "SIZE"
        st["wake"] = {"RSK": "SIZE"}
        return st
    validate_signed_size(size, st["winner"])
    st["phase"] = "DONE"
    st["size"] = size
    return st


def usefulness_key(t: dict) -> tuple:
    """Deterministic tie-break: scoreable, promoted second channel, expected edge after costs, smaller max loss."""
    edge = abs(float(t["p"]) - float(t["baseline"])) * 2 * float(t.get("expected_move_bps") or 0.0)
    net = edge - float(t.get("cost_bps") or 0.0)
    return (bool(t.get("scoreable", True)), bool(t.get("promoted_channel_ids")), round(net, 6),
            -float(t.get("max_loss_usd") or 0.0), t["thesis_id"])


def runoff(rankings: dict[str, list[str]], theses: dict[str, dict]) -> tuple[str, list[dict]]:
    """Repeatedly eliminate the thesis with the worst Borda score until one remains."""
    alive = set(theses)
    log = []
    while len(alive) > 1:
        score = {t: 0 for t in alive}
        for rk in rankings.values():
            order = [t for t in rk if t in alive]
            for i, t in enumerate(order):
                score[t] += len(order) - 1 - i
        worst = min(alive, key=lambda t: (score[t], usefulness_key(theses[t])))
        log.append({"eliminated": worst, "borda": score})
        alive.discard(worst)
    return alive.pop(), log


def validate_signed_size(doc: dict, winner: str) -> dict:
    if doc.get("role") != "RSK" or doc.get("signed_by") != "RSK":
        raise TournamentError("SIZE/RSK.json must be written and signed by RSK (signed_by: RSK)")
    if doc.get("thesis_id") != winner:
        raise TournamentError(f"SIZE/RSK.json sizes {doc.get('thesis_id')}, not the winner {winner}")
    body = {k: v for k, v in doc.items() if k != "body_sha256"}
    if doc.get("body_sha256") != _sha(body):
        raise TournamentError("SIZE/RSK.json body_sha256 does not match the body (edited after signing?)")
    for k in ("p_used", "kelly_fraction", "weight", "risk_pct_equity", "qty", "stop_price", "max_loss_usd"):
        if not isinstance(doc.get(k), (int, float)):
            raise TournamentError(f"SIZE/RSK.json: {k} must be a number (rsk_size/2)")
    if not isinstance(doc.get("veto"), bool):
        raise TournamentError("SIZE/RSK.json: veto must be a boolean")
    return doc


def sign(doc: dict) -> dict:
    """Helper for RSK's own session: add body_sha256."""
    body = {k: v for k, v in doc.items() if k != "body_sha256"}
    return {**body, "body_sha256": _sha(body)}


# ------------------------------------------------------------------ driver
def _delta(st: dict, role: str, phase: str) -> dict:
    """What `role` must read for `phase`: never the whole packet again, never the host answer."""
    if phase == "R0":
        return {"phase": "R0", "role": role, "read": ["00_pacote.json"],
                "rule": "Blind: write R0/<ROLE>.json from the packet only. Do not read other R0 files, the host answer "
                        "or any rule draft. QNT and MAC must propose >= 1 thesis; ADV, RSK, JUI may propose "
                        "alternatives or write theses: []. Each trade thesis requires target {price, horizon}, "
                        "invalidation (price; RSK stop must match), catalysts[] and key_risks[] (D-160)."}
    if phase == "F":
        return {"phase": "F", "role": role, "survivors": {t: st["theses"][t] for t in st["live"]},
                "rule": "Rank every survivor by expected usefulness for the owner: BSS/Brier evidence, expected P&L "
                        "after costs, risk, scoreability. Write F/<ROLE>.json {role, ranking:[ids best->worst], why}."}
    if phase == "SIZE":
        return {"phase": "SIZE", "role": role, "winner": st["theses"][st["winner"]],
                "rule": "Size only the winner (rsk_size/2: p_used, kelly_fraction, weight, risk_pct_equity, qty, "
                        "stop_price, max_loss_usd, veto) and sign (signed_by RSK, body_sha256). stop_price MUST "
                        "equal the winner thesis invalidation (D-160); do not change risk sizing rules."}
    n = int(phase[1:])
    mine = [t for t, o in st["owner"].items() if o == role and st["status"].get(t) == "live"]
    attacks_on_me = []
    p = Path(st["root"]) / f"R{n - 1}"
    for r in DEBATERS:
        d = _load(p / f"{r}.json") if n > 1 else None
        for a in (d or {}).get("attacks") or []:
            if a.get("target_thesis_id") in mine:
                attacks_on_me.append({**a, "by": r})
    others = {t: st["theses"][t] for t, s in st["status"].items() if s == "live" and st["owner"][t] != role}
    return {"phase": phase, "role": role, "your_live_theses": mine, "attacks_on_you": attacks_on_me,
            "live_theses_of_others": others,
            "history_since_last": [h for h in st.get("history", []) if h["round"] == n - 1],
            "rule": "Defend each attack on your theses (rebut with evidence, concede, or revise with a new thesis_id); "
                    "attack the others' live theses as hard as possible (lenses: lookahead, base_rate, evidence_real, "
                    "horizon, sizing, costs, scoreability, mechanism). A material attack carries p_materializes and a "
                    "resolution rule. Repeated attacks do not count. Write R<n>/<ROLE>.json."}


_KEEP_THESIS = ("thesis_id", "kind", "question", "p", "baseline", "mechanism", "evidence_ids", "horizon",
                "symbol", "direction", "target", "invalidation", "scoreable", "promoted_channel_ids")
_KEEP_ATTACK = ("attack_id", "by", "target_thesis_id", "lens", "claim", "material", "p_materializes", "resolution")


def _trim(d: dict, keep: tuple, cap: int = 320) -> dict:
    out = {}
    for k in keep:
        if k in d:
            v = d[k]
            out[k] = (v[:cap] + "...") if isinstance(v, str) and len(v) > cap else v
    return out


def compact_delta(st: dict, delta: dict) -> dict:
    """D-172 compact relay: only what an opponent needs this round (current theses/attacks, not history).

    Keys stay the same as the full delta (bots and validators are unchanged); thesis and attack bodies are
    trimmed to the fields that matter for attack/defence, and opponents' theses already relayed unchanged in
    an earlier round are referenced by id + p only (`unchanged_others`).
    """
    ph = delta.get("phase", "")
    out = dict(delta, compact=True)
    if ph == "F":
        out["survivors"] = {t: _trim(v, _KEEP_THESIS) for t, v in delta["survivors"].items()}
        return out
    if not (ph.startswith("R") and ph[1:].isdigit()) or ph == "R0":
        return out
    n = int(ph[1:])
    fresh = {h["new"] for h in st.get("history", []) if h.get("event") == "revised" and h["round"] == n - 1}
    others = delta.get("live_theses_of_others") or {}
    if n == 1:
        fresh |= set(others)
    out["live_theses_of_others"] = {t: _trim(v, _KEEP_THESIS) for t, v in others.items() if t in fresh}
    out["unchanged_others"] = {t: float(v["p"]) for t, v in others.items() if t not in fresh}
    out["your_live_p"] = {t: float(st["theses"][t]["p"]) for t in delta.get("your_live_theses") or []}
    out["attacks_on_you"] = [_trim(a, _KEEP_ATTACK) for a in delta.get("attacks_on_you") or []]
    out["history_since_last"] = [{k: h[k] for k in ("round", "thesis_id", "event", "new") if k in h}
                                 for h in delta.get("history_since_last") or []]
    return out


def _doctrine_version() -> str:
    p = Path(__file__).resolve().parents[2] / "docs" / "doctrine" / "DAC_DOCTRINE.md"
    try:
        return p.read_text(encoding="utf-8").split("Version: `", 1)[1].split("`", 1)[0]
    except (OSError, IndexError):
        return "unknown"


def next_actions(root: Path, quota_paused: bool = False) -> dict:
    root = Path(root)
    st = compute(root, roles_r0=REQUIRED_R0 if quota_paused else REQUIRED_R0 + OPTIONAL_R0)
    led = read_ledger(root)
    if st["phase"] != "R0" and not any(r.get("event") == "sealed" for r in led):
        pass
    msgs = {}
    for role, phase in st["wake"].items():
        if phase.startswith("R") and phase[1:].isdigit() or phase in ("R0", "F", "SIZE"):
            dp = root / f"_to_{role}_{phase}.json"
            body = _delta(st, role, phase)
            if (st.get("policy") or {}).get("compact_relay"):
                body = compact_delta(st, body)
            dp.write_text(json.dumps(body, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            opt = " (optional for you: write theses [] if you have no alternative)" if (
                phase == "R0" and role in OPTIONAL_R0) else ""
            msgs[role] = (f"ORQ -> {role}: DAC {root.parent.name} {phase}{opt}. Doctrine {_doctrine_version()}. "
                          f"Read {dp} and write {root / phase / (role + '.json')} (schema in the doctrine). "
                          f"Separate session; do not read other bots' files beyond the delta. "
                          f"Reply only with the file path.")
        else:
            msgs[role] = f"ORQ -> {role}: {phase} at {root}"
    st["messages"] = msgs
    st["quota_compact"] = quota_paused
    return st


def seal(root: Path) -> dict:
    """Seal round 0 once QNT and MAC (and any optional proposer) have written. Refuses a second seal."""
    root = Path(root)
    if any(r.get("event") == "sealed" for r in read_ledger(root)):
        raise TournamentError("already sealed")
    hashes = {}
    for role in REQUIRED_R0 + OPTIONAL_R0:
        d = _load(root / "R0" / f"{role}.json")
        if d is not None:
            validate_r0(d, role)
            hashes[role] = _sha(d)
    miss = [r for r in REQUIRED_R0 if r not in hashes]
    if miss:
        raise TournamentError(f"cannot seal: missing R0 from {miss}")
    return _append(root, {"event": "sealed", "r0_sha256": hashes})


def record(root: Path) -> dict:
    """Append ledger events for everything new in the derived state (idempotent)."""
    root = Path(root)
    st = compute(root)
    led = read_ledger(root)
    have = {(r.get("event"), r.get("key")) for r in led}
    for rd in st.get("rounds", []):
        if rd.get("complete") and ("round_closed", f"R{rd['n']}") not in have:
            _append(root, {"event": "round_closed", "key": f"R{rd['n']}", **rd})
    for h in st.get("history", []):
        k = f"{h['event']}:{h['thesis_id']}"
        if (h["event"], k) not in have:
            _append(root, {"event": h["event"], "key": k, **h})
    if st.get("early_stop") and ("early_stop", "attack_phase") not in have:
        _append(root, {"event": "early_stop", "key": "attack_phase", **st["early_stop"],
                       "f_skipped": st.get("f_skipped")})
    if st.get("converged") and ("converged", "attack_phase") not in have:
        _append(root, {"event": "converged", "key": "attack_phase", "live": st.get("live")})
    if st.get("winner") and ("winner", st["winner"]) not in have:
        _append(root, {"event": "winner", "key": st["winner"], "runoff": st.get("runoff")})
    if st.get("phase") == "DONE" and ("sized", st["winner"]) not in have:
        _append(root, {"event": "sized", "key": st["winner"], "rsk_body_sha256": st["size"]["body_sha256"]})
    return st


def finalize(root: Path, trading_date: str) -> dict:
    """Assemble 90_veredicto.json / orders_intent.json deterministically from the ledger (ORQ writes no content)."""
    root = Path(root)
    st = record(root)
    if st.get("phase") != "DONE":
        raise TournamentError(f"not done: phase {st.get('phase')}")
    w = st["theses"][st["winner"]]
    size = st["size"]
    day = root.parent
    approved = not size["veto"] and size["qty"] > 0
    ver = {"trading_date": trading_date, "decision": "approved" if approved else "hold",
           "tactical_orders": bool(approved), "mode": "torneio",
           "dissent": "; ".join(f"{h['thesis_id']} {h['event']}" for h in st["history"]) or "none",
           "winner": st["winner"], "winner_owner": st["owner"][st["winner"]], "runoff": st.get("runoff"),
           "rounds": len([r for r in st["rounds"] if r.get("complete")]), "ledger_head": read_ledger(root)[-1]["entry_hash"],
           "rsk_body_sha256": size["body_sha256"], "assembled_by": "agent.debate.tournament.finalize (code)"}
    (day / "90_veredicto.json").write_text(json.dumps(ver, indent=1) + "\n", encoding="utf-8")
    if approved:
        try:
            inv = float(w["invalidation"])
        except (KeyError, TypeError, ValueError) as exc:
            raise TournamentError("winner missing invalidation (D-160)") from exc
        stop = float(size["stop_price"])
        if abs(stop - inv) > max(1e-4, 1e-4 * abs(inv)):
            raise TournamentError(
                f"RSK stop_price {stop} must equal winner invalidation {inv} (D-160); sizing rules unchanged")
        try:
            target_price = float(w["target"]["price"])
        except (KeyError, TypeError, ValueError) as exc:
            raise TournamentError("winner missing target.price (D-160)") from exc
        order = {"symbol": w["symbol"], "side": "buy" if w["direction"] == "long" else "sell",
                 "weight": size["weight"], "stop_price": stop, "target_price": target_price,
                 "thesis_id": st["winner"], "day_trade": True, "exit": "stop_limit",
                 "pre_debate_p": float(w.get("p_r0", w["p"])), "post_debate_p": float(w["p"]),
                 "change_reason": w.get("change_reason", "tournament winner"),
                 "new_evidence": w.get("new_evidence", []), "rsk_signed": True}
        oi = {"protocol": "ALPACA-PAPER-002", "trading_date": trading_date, "verdict": "approved", "rsk_ok": True,
              "orders": [order]}
        (day / "orders_intent.json").write_text(json.dumps(oi, indent=1) + "\n", encoding="utf-8")
    return ver


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="DAC thesis tournament driver (D-156)")
    ap.add_argument("cmd", choices=("next", "seal", "record", "finalize", "status"))
    ap.add_argument("--root", required=True, help="debate/<date>/rounds (or a key-day tournament root)")
    ap.add_argument("--trading-date")
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    a = ap.parse_args(argv)
    root = Path(a.root)
    root.mkdir(parents=True, exist_ok=True)
    try:
        if a.cmd == "seal":
            out = seal(root)
        elif a.cmd == "record":
            out = record(root)
        elif a.cmd == "finalize":
            out = finalize(root, a.trading_date or root.parent.name)
        elif a.cmd == "status":
            out = compute(root)
        else:
            from agent.ops.quota_reserve import paused
            out = next_actions(root, quota_paused=bool(paused(Path(a.base_dir))))
            if out["phase"] == "R0" and not out["wake"]:
                out["next_command"] = f"python3 -m agent.debate.tournament seal --root {root}"
    except TournamentError as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps(out, indent=1, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
