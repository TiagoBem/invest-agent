"""Per-bot forecast ledger, automatic settlement and scoreboard (JUI, D-155; owner t287u).

Why: the profile promised a per-bot placar that never existed; the only resolved live bet (UUP 2 Nov) was never
scored; the key-day answers are not scored at all. Without this nothing about a bot can be promoted or weighted.

Ledger  debate/placar/ledger.jsonl  append-only, hash-chained (prev_hash -> entry_hash), idempotent on `fid`.
Board   debate/placar.json          per context x bot x family: n, Brier, reference Brier, BSS, log loss, ECE,
                                    paired HAC t vs the reference, verdict, promotion eligibility.

Contexts are never mixed:
  live              the daily DAC (theses pre/post, role-owned model questions, ADV objections, RSK stop forecasts)
  westworld_keyday  Westworld key days. Chosen WITH HINDSIGHT (crises), so the sample is biased: scored and shown,
                    never used to promote or weight anything (`promotion_eligible` is always false).

Families are never pooled: thesis_pre, thesis_post, team_post, mq:<question>, adv_objection, rsk_stop_hit,
thesis_levels (D-160 target-before-invalidation; pre-registered, promotion only with BSS>0 HAC better n>=30),
keyday:<series>. Promotion of a bot on a family needs context live, BSS > 0 vs its reference, HAC verdict `better`
(t <= -2) and n >= 30 (standing rule). Unscored or unpromoted voices stay at climatology / model p.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dac_bot_board/1"
LEDGER = Path("debate") / "placar" / "ledger.jsonl"
BOARD = Path("debate") / "placar.json"
MIN_N = 30
T_SIG = 2.0
ROLES = ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE")
HERD_EPS = 0.005
THESIS_FAMS = ("thesis_pre", "thesis_post", "team_post", "thesis_r0_blind", "thesis_revised", "winner_post")  # |p_QNT - p_auto| and |p_MAC - p_auto| below this = no independent signal that day
LEVELS_FAM = "thesis_levels"  # D-160: y=1 iff target hit before invalidation within horizon; not promoted until BSS>0 HAC better n>=30


# ------------------------------------------------------------------ ledger
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_ledger(base: Path) -> list[dict]:
    p = Path(base) / LEDGER
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:  # a partial trailing line is skipped, never rewritten
                continue
    return out


def verify_chain(rows: list[dict]) -> dict:
    prev = None
    for i, r in enumerate(rows):
        body = {k: v for k, v in r.items() if k not in ("entry_hash",)}
        if r.get("prev_hash") != prev or _sha(body) != r.get("entry_hash"):
            return {"ok": False, "first_broken_index": i}
        prev = r["entry_hash"]
    return {"ok": True, "entries": len(rows), "head": prev}


def append(base: Path, bodies: list[dict]) -> int:
    """Append new rows (skip fids already present for the same kind). Returns the number written."""
    rows = read_ledger(base)
    have = {(r.get("kind"), r.get("fid")) for r in rows}
    prev = rows[-1]["entry_hash"] if rows else None
    p = Path(base) / LEDGER
    p.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with p.open("a", encoding="utf-8") as fh:
        for b in bodies:
            key = (b.get("kind"), b.get("fid"))
            if key in have:
                continue
            body = dict(b)
            body.setdefault("at_utc", _now())
            body["prev_hash"] = prev
            body["entry_hash"] = _sha(body)
            fh.write(json.dumps(body, sort_keys=True) + "\n")
            prev = body["entry_hash"]
            have.add(key)
            n += 1
    return n


def _load(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _p_ok(p) -> bool:
    try:
        return 0.0 <= float(p) <= 1.0
    except (TypeError, ValueError):
        return False


# ------------------------------------------------------------------ ingestion: live DAC
def _thesis_files(day: Path) -> list[Path]:
    return sorted(day.glob("10_tese_QNT*.json")) + sorted(day.glob("10_tese_MAC*.json"))


def ingest_live_day(day: Path) -> list[dict]:
    """Forecast rows for one debate/<date>/ folder: every thesis version (pre), the JUI post, the team sleeve."""
    out = []
    date = day.name
    jui = {}
    for f in sorted(day.glob("22_pontuavel_JUI_*.json")):
        d = _load(f)
        if isinstance(d, dict) and d.get("thesis_id"):
            jui[d["thesis_id"]] = d
    seen = set()
    for f in _thesis_files(day):
        t = _load(f)
        if not isinstance(t, dict) or t.get("abstain") or not t.get("thesis_id") or t["thesis_id"] in seen:
            continue
        seen.add(t["thesis_id"])
        role = t.get("role")
        if role not in ("QNT", "MAC") or not _p_ok(t.get("pre_debate_p")):
            continue
        common = {"kind": "forecast", "context": "live", "bot": role, "date": date, "thesis_id": t["thesis_id"],
                  "symbol": t.get("symbol"), "direction": t.get("direction"), "source": f"{day.name}/{f.name}",
                  "source_sha256": _sha(t), "ref_kind": "baseline",
                  "ref_p": float(t["baseline"]) if _p_ok(t.get("baseline")) else 0.5,
                  "blind": f.name.endswith("_r0.json") or "_r0" not in f.name and "r0" in t["thesis_id"]}
        tgt = t.get("target") if isinstance(t.get("target"), dict) else None
        if tgt and isinstance(t.get("invalidation"), (int, float)):
            try:
                common["target_price"] = float(tgt["price"])
                common["invalidation"] = float(t["invalidation"])
                common["target_horizon"] = str(tgt.get("horizon") or t.get("horizon") or "")
            except (TypeError, ValueError, KeyError):
                pass
        out.append({**common, "fid": f"live:{t['thesis_id']}:pre", "family": "thesis_pre",
                    "p": float(t["pre_debate_p"])})
        if "target_price" in common and "invalidation" in common:
            # D-160 pre-registered levels question; p = thesis p (same conviction); ref = 0.5 until n builds.
            out.append({**common, "fid": f"live:{t['thesis_id']}:levels", "family": LEVELS_FAM,
                        "p": float(t["pre_debate_p"]), "ref_kind": "half", "ref_p": 0.5})
        j = jui.get(t["thesis_id"])
        if j and _p_ok(j.get("post_debate_p")):
            out.append({**common, "fid": f"live:{t['thesis_id']}:post", "family": "thesis_post",
                        "p": float(j["post_debate_p"]), "source": f"{day.name}/22_pontuavel_JUI_{t['thesis_id']}.json"})
    oi = _load(day / "orders_intent.json")
    for o in (oi or {}).get("orders") or []:
        if _p_ok(o.get("post_debate_p")) and o.get("thesis_id"):
            out.append({"kind": "forecast", "context": "live", "bot": "TEAM", "date": date, "thesis_id": o["thesis_id"],
                        "symbol": o.get("symbol"), "direction": "long" if o.get("side") == "buy" else "short",
                        "fid": f"live:{o['thesis_id']}:team", "family": "team_post", "p": float(o["post_debate_p"]),
                        "ref_kind": "pre_debate", "ref_p": float(o.get("pre_debate_p") or 0.5),
                        "source": f"{day.name}/orders_intent.json"})
    out.extend(ingest_tournament(day))
    # role-owned model questions (D-155): 12_mq_<ROLE>.json
    for f in sorted(day.glob("12_mq_*.json")):
        d = _load(f)
        if not isinstance(d, dict):
            continue
        for row in d.get("forecasts") or []:
            if not _p_ok(row.get("p")) or not row.get("question") or not row.get("made"):
                continue
            out.append({"kind": "forecast", "context": "live", "bot": d.get("role"), "date": date,
                        "fid": f"live:mq:{d.get('role')}:{row['question']}:{row['made']}",
                        "family": f"mq:{row['question']}", "p": float(row["p"]), "ref_kind": "model_p_use",
                        "ref_p": float(row["model_p_use"]), "clim_p": row.get("p_clim"),
                        "mq_fid": f"{row['question']}:{row['made']}", "source": f"{day.name}/{f.name}"})
    # ADV objections (critique/2): scored_objections
    for f in sorted(day.glob("20_critica_ADV_*.json")):
        d = _load(f)
        if not isinstance(d, dict):
            continue
        for k, ob in enumerate(d.get("scored_objections") or []):
            if not _p_ok(ob.get("p_materializes")):
                continue
            oid = ob.get("objection_id") or f"{d.get('thesis_id')}:{f.stem}:{k}"
            out.append({"kind": "forecast", "context": "live", "bot": "ADV", "date": date, "fid": f"live:obj:{oid}",
                        "family": "adv_objection", "p": float(ob["p_materializes"]), "ref_kind": "half",
                        "ref_p": 0.5, "thesis_id": d.get("thesis_id"), "resolution": ob.get("resolution"),
                        "changes_decision": ob.get("changes_decision"), "source": f"{day.name}/{f.name}"})
    # RSK own forecast (rsk_size/2): p_stop_hit
    for f in sorted(day.glob("21_risco_RSK*.json")):
        d = _load(f)
        if isinstance(d, dict) and _p_ok(d.get("p_stop_hit")):
            out.append({"kind": "forecast", "context": "live", "bot": "RSK", "date": date,
                        "fid": f"live:rsk:{d.get('thesis_id')}:{f.stem}", "family": "rsk_stop_hit",
                        "p": float(d["p_stop_hit"]), "ref_kind": "stop_base_rate",
                        "ref_p": float(d.get("p_stop_hit_base") or 0.5), "thesis_id": d.get("thesis_id"),
                        "symbol": (d.get("symbol") or ""), "stop_price": d.get("stop_price"),
                        "source": f"{day.name}/{f.name}"})
    return out


def ingest_tournament(day: Path) -> list[dict]:
    """D-156 tournament files: every blind R0 thesis (any proposer), every revision, every material attack."""
    root = day / "rounds"
    out = []
    if not root.is_dir():
        return out
    date = day.name

    def th_row(role, t, fam, src):
        row = {"kind": "forecast", "context": "live", "bot": role, "date": date, "thesis_id": t["thesis_id"],
               "symbol": t.get("symbol"), "direction": t.get("direction"), "fid": f"live:t:{t['thesis_id']}:{fam}",
               "family": fam, "p": float(t["p"]), "ref_kind": "baseline", "ref_p": float(t["baseline"]),
               "ref_price": t.get("ref_price"), "source": src}
        tgt = t.get("target") if isinstance(t.get("target"), dict) else None
        if tgt and isinstance(t.get("invalidation"), (int, float)):
            try:
                row["target_price"] = float(tgt["price"])
                row["invalidation"] = float(t["invalidation"])
                row["target_horizon"] = str(tgt.get("horizon") or t.get("horizon") or "")
            except (TypeError, ValueError, KeyError):
                pass
        return row
    for f in sorted((root / "R0").glob("*.json")):
        d = _load(f)
        for t in (d or {}).get("theses") or []:
            if _p_ok(t.get("p")) and _p_ok(t.get("baseline")) and t.get("thesis_id"):
                row = th_row(d.get("role"), t, "thesis_r0_blind", f"{date}/rounds/R0/{f.name}")
                out.append(row)
                if "target_price" in row and "invalidation" in row:
                    lv = dict(row)
                    lv["fid"] = f"live:t:{t['thesis_id']}:levels"
                    lv["family"] = LEVELS_FAM
                    lv["ref_kind"] = "half"
                    lv["ref_p"] = 0.5
                    out.append(lv)
    # winner: pair its final p with the blind R0 p of its root thesis (H-DAC-1 unit in the tournament format)
    led = []
    lp = root / "ledger.jsonl"
    if lp.exists():
        led = [json.loads(x) for x in lp.read_text(encoding="utf-8").splitlines() if x.strip()]
    win = next((r for r in led if r.get("event") == "winner"), None)
    if win:
        parent = {r["thesis_id"]: r.get("new") for r in led if r.get("event") == "revised"}
        child_to_parent = {v: k for k, v in parent.items() if v}
        rootid = win["key"]
        while rootid in child_to_parent:
            rootid = child_to_parent[rootid]
        vdoc = None
        for rdir in sorted(root.glob("R*")):
            for f in rdir.glob("*.json"):
                d = _load(f) or {}
                for t in (d.get("theses") or []) + [rv.get("thesis") or {} for rv in d.get("revisions") or []]:
                    if t.get("thesis_id") == win["key"]:
                        vdoc = (d.get("role"), t)
        if vdoc and _p_ok(vdoc[1].get("p")):
            row = th_row("TEAM", vdoc[1], "winner_post", f"{date}/rounds/ledger.jsonl")
            row["root_thesis_id"] = rootid
            out.append(row)
    for rdir in sorted(p for p in root.glob("R*") if p.is_dir() and p.name[1:].isdigit() and p.name != "R0"):
        for f in sorted(rdir.glob("*.json")):
            if f.name.endswith("_ruling.json"):
                continue
            d = _load(f) or {}
            for rv in d.get("revisions") or []:
                t = rv.get("thesis") or {}
                if _p_ok(t.get("p")) and _p_ok(t.get("baseline")) and t.get("thesis_id"):
                    out.append(th_row(d.get("role"), t, "thesis_revised", f"{date}/rounds/{rdir.name}/{f.name}"))
            for a in d.get("attacks") or []:
                if a.get("material") and _p_ok(a.get("p_materializes")):
                    out.append({"kind": "forecast", "context": "live", "bot": d.get("role"), "date": date,
                                "fid": f"live:attack:{date}:{a['attack_id']}", "family": "attack",
                                "p": float(a["p_materializes"]), "ref_kind": "half", "ref_p": 0.5,
                                "thesis_id": a.get("target_thesis_id"), "lens": a.get("lens"),
                                "resolution": {"kind": a.get("resolution_kind", "manual"), "text": a.get("resolution")},
                                "source": f"{date}/rounds/{rdir.name}/{f.name}"})
    return out


# ------------------------------------------------------------------ ingestion: Westworld key days
def ingest_keyday(kd_root: Path) -> list[dict]:
    """Role answers on key days (read-only). Hindsight-selected: separate context, never promotes."""
    out = []
    led = []
    lp = kd_root / "ledger.jsonl"
    if lp.exists():
        for line in lp.read_text(encoding="utf-8").splitlines():
            try:
                led.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    held = {r["request_id"]: r for r in led if r.get("event") == "held" and r.get("request_id")}
    for rid, h in held.items():
        adir = kd_root / "answers" / rid
        if not adir.is_dir():
            continue
        shadow = h.get("shadow") or {}
        for f in sorted(adir.glob("*.json")):
            d = _load(f)
            if not isinstance(d, dict):
                continue
            role = d.get("role") or f.name.split(".")[0]
            rnd = "r0" if ".r0." in f.name else "final"
            for s, t in (d.get("targets") or {}).items():
                if not isinstance(t, dict) or not _p_ok(t.get("p")):
                    continue
                sh = (shadow.get(s) or {}).get("p")
                out.append({"kind": "forecast", "context": "westworld_keyday", "hindsight_selected": True,
                            "bot": role, "date": h["day"], "fid": f"kd:{rid}:{role}:{rnd}:{s}",
                            "family": f"keyday:{s}" + (":r0" if rnd == "r0" else ""), "series": s,
                            "p": float(t["p"]), "ref_kind": "scripted_host_shadow",
                            "ref_p": float(sh) if _p_ok(sh) else 0.5, "source": f"keyday/answers/{rid}/{f.name}"})
    return out



def levels_outcome(entry: float, high: float, low: float, close: float, direction: str,
                   target: float, invalidation: float, stop_filled: bool | None = None) -> dict:
    """Did price hit target before invalidation within the (day) horizon?

    Without intraday order tape: stop fill => invalidation first; else if both levels
    print on the same bar, treat invalidation as first (conservative); else target if
    high/low reaches it; else neither (open through close).
    """
    long = direction != "short"
    hit_inv = (low <= invalidation) if long else (high >= invalidation)
    hit_tgt = (high >= target) if long else (low <= target)
    if stop_filled:
        return {"y": 0, "result": "invalidation_first", "reason": "broker stop fill"}
    if hit_inv and hit_tgt:
        return {"y": 0, "result": "invalidation_first", "reason": "both printed same bar; conservative"}
    if hit_inv:
        return {"y": 0, "result": "invalidation_first", "reason": "bar touched invalidation"}
    if hit_tgt:
        return {"y": 1, "result": "target_first", "reason": "bar touched target"}
    return {"y": None, "result": "neither", "reason": f"close {close} between levels"}


# ------------------------------------------------------------------ settlement
def _broker_rows(base: Path) -> list[dict]:
    p = Path(base) / "studies" / "paper" / "broker_ALPACA-PAPER-001.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def trade_outcome(broker: list[dict], date: str, symbol: str) -> dict | None:
    """Entry (first buy fill) and exit (last sell fill) of a tactical day trade on `date` (Lisbon created date)."""
    cids_tactical = {r.get("cid") for r in broker if r.get("record_type") == "intent" and r.get("symbol") == symbol
                     and str(r.get("created_at_lisbon", ""))[:10] == date
                     and (r.get("pre_debate_p") is not None or r.get("day_trade") or r.get("thesis_id")
                          or r.get("phase") in ("midday", "close"))}
    fills = [r for r in broker if r.get("record_type") == "fill" and r.get("symbol") == symbol
             and r.get("cid") in cids_tactical and str(r.get("created_at_lisbon", ""))[:10] == date]
    buys = [r for r in fills if r.get("side") == "buy"]
    sells = [r for r in fills if r.get("side") == "sell"]
    if not buys:
        return None
    if not sells:
        return {"status": "open", "entry": float(buys[0]["price"])}
    entry = sum(float(r["price"]) * float(r["qty"]) for r in buys) / sum(float(r["qty"]) for r in buys)
    exitp = sum(float(r["price"]) * float(r["qty"]) for r in sells) / sum(float(r["qty"]) for r in sells)
    return {"status": "closed", "entry": round(entry, 6), "exit": round(exitp, 6),
            "stop_filled": any("stop" in str(r.get("cid", "")) for r in sells),
            "fills": [r.get("entry_hash") for r in buys + sells]}


def iex_bar(date: str, symbol: str, *, fetch: bool = False) -> dict | None:
    """IEX HIST day bar (licence-clean, D-095/D-102 cache) for a thesis that was not traded.

    `fetch=True` builds the day from the IEX HIST index when the pcap has been published (T+1).
    Alpaca IEX bars are not written to disk (D-102) and are not used as a persisted settlement
    source; same-session theses wait for the HIST file.
    """
    try:
        from agent.prices.iex_hist import ensure_day, load_day
        bars = load_day(date)
        if not bars and fetch:
            ensure_day(date, fetch=True)
            bars = load_day(date)
        return bars.get(symbol)
    except Exception:
        return None


def _mq_settles(base: Path) -> dict:
    p = Path(base) / "debate" / "model_questions" / "ledger.jsonl"
    out = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("kind") == "settle" and not r.get("channel"):
                out[r["fid"]] = r
    return out


def _lessons(base: Path) -> dict:
    p = Path(base) / "studies" / "historical_sim" / "advanced_lived" / "lessons.jsonl"
    out = {}
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        for o in (r.get("settled") or []) if isinstance(r, dict) else []:
            if isinstance(o, dict) and o.get("status") == "scored" and o.get("made_day") and o.get("series"):
                out[(o["made_day"], o["series"])] = {"up": bool(o.get("up")), "obs": o.get("obs")}
    return out


def settle(base: Path, manual: dict | None = None, fallback=None) -> list[dict]:
    """Settle every open forecast whose outcome is now on disk. Returns new settle rows (not yet appended).

    `fallback` (D-175): optional `settlement.TwoFeedSettler` used only when no IEX HIST bar exists; its labels carry
    `settle_quality` and are derived-only (no Alpaca price is persisted)."""
    rows = read_ledger(base)
    done = {r["fid"] for r in rows if r.get("kind") == "settle"}
    fc = [r for r in rows if r.get("kind") == "forecast" and r["fid"] not in done]
    fids = {r["fid"]: r for r in rows if r.get("kind") == "forecast"}
    broker = _broker_rows(base)
    mq = _mq_settles(base)
    lessons = None
    thesis_y = {}
    for r in rows:
        if r.get("kind") == "settle" and r.get("family") in THESIS_FAMS:
            thesis_y[fids.get(r["fid"], {}).get("thesis_id")] = r.get("y_thesis_up_side")
    out = []
    for f in fc:
        y, src, quality = None, None, None
        fam = f["family"]
        if manual and f["fid"] in manual:
            y, src = int(manual[f["fid"]]["y"]), manual[f["fid"]]["source"]
        elif fam in THESIS_FAMS:
            t = trade_outcome(broker, f["date"], f.get("symbol") or "")
            if t and t["status"] == "closed":
                up = t["exit"] > t["entry"]
                src = f"broker ledger: entry {t['entry']} exit {t['exit']} (realized day trade, resolution = close vs entry fill)"
            else:
                bar = iex_bar(f["date"], f.get("symbol") or "", fetch=True)
                up = None
                if bar and (t is None or t["status"] != "open"):
                    ref = float(f.get("ref_price") or bar["open"])
                    up = bar["close"] > ref
                    src = f"IEX day bar {f['date']}: close {bar['close']} vs {'ref_price' if f.get('ref_price') else 'open'} {ref} (not traded)"
                elif fallback is not None and not bar and (t is None or t["status"] != "open"):
                    fb = fallback.thesis(f)
                    if fb:
                        up, src, quality = fb["up"], fb["source"], fb
            if up is not None:
                y = int(up if f.get("direction") != "short" else not up)
                thesis_y[f.get("thesis_id")] = y
        elif fam.startswith("mq:"):
            s = mq.get(f.get("mq_fid"))
            if s:
                y, src = int(s["y"]), f"model_questions ledger settle {s.get('settle_obs')}"
        elif fam in ("adv_objection", "attack"):
            res = f.get("resolution") or {}
            if res.get("kind") == "thesis_fails":
                ty = thesis_y.get(f.get("thesis_id"))
                if ty is None:
                    tf = next((x for x in fids.values() if x.get("thesis_id") == f.get("thesis_id")
                               and x["family"] in THESIS_FAMS), None)
                    if tf:
                        s2 = next((r for r in rows + out if r.get("kind") == "settle" and r["fid"] == tf["fid"]), None)
                        ty = None if s2 is None else s2.get("y_thesis_up_side")
                if ty is None:
                    t = trade_outcome(broker, f["date"], (res.get("symbol") or ""))
                    if t and t["status"] == "closed":
                        ty = int(t["exit"] > t["entry"]) if res.get("direction", "long") != "short" else int(t["exit"] < t["entry"])
                if ty is not None:
                    y, src = int(1 - ty), "thesis outcome (objection = thesis fails)"
        elif fam == LEVELS_FAM:
            tgt, inv = f.get("target_price"), f.get("invalidation")
            if isinstance(tgt, (int, float)) and isinstance(inv, (int, float)):
                tr = trade_outcome(broker, f["date"], f.get("symbol") or "")
                bar = iex_bar(f["date"], f.get("symbol") or "", fetch=True)
                if tr and tr["status"] == "closed":
                    # approximate high/low from entry/exit when no bar
                    hi = max(tr["entry"], tr["exit"])
                    lo = min(tr["entry"], tr["exit"])
                    if bar:
                        hi, lo = float(bar.get("high", hi)), float(bar.get("low", lo))
                    lo_out = levels_outcome(tr["entry"], hi, lo, tr["exit"], f.get("direction") or "long",
                                            float(tgt), float(inv), tr.get("stop_filled"))
                elif bar and (tr is None or tr.get("status") != "open"):
                    ref = float(f.get("ref_price") or bar["open"])
                    lo_out = levels_outcome(ref, float(bar["high"]), float(bar["low"]), float(bar["close"]),
                                            f.get("direction") or "long", float(tgt), float(inv), None)
                elif fallback is not None and not bar and (tr is None or tr.get("status") != "open"):
                    lo_out = fallback.levels(f, levels_outcome)
                    quality = lo_out
                else:
                    lo_out = None
                if lo_out and lo_out["y"] is not None:
                    y, src = int(lo_out["y"]), f"levels:{lo_out['result']} ({lo_out['reason']})"
        elif fam == "rsk_stop_hit":
            t = trade_outcome(broker, f["date"], f.get("symbol") or "")
            if t and t["status"] == "closed":
                y, src = int(bool(t.get("stop_filled"))), "broker ledger stop fill"
        elif fam.startswith("keyday:"):
            if lessons is None:
                lessons = _lessons(base)
            o = lessons.get((f["date"], f.get("series")))
            if o:
                y, src = int(o["up"]), f"Westworld lessons made_day {f['date']} obs {o.get('obs')}"
        if y is None:
            continue
        p, ref = float(f["p"]), float(f["ref_p"])
        row = {"kind": "settle", "fid": f["fid"], "context": f["context"], "bot": f["bot"], "family": fam,
               "y": y, "y_thesis_up_side": y if fam in THESIS_FAMS else None,
               "brier": round((p - y) ** 2, 6), "brier_ref": round((ref - y) ** 2, 6),
               "brier_half": round((0.5 - y) ** 2, 6), "source": src}
        if quality:
            row["settle_quality"] = quality.get("quality")
            row["derived"] = {k: quality[k] for k in ("ret_bps_sip", "ret_bps_iex", "feed_gap_bps", "ref")
                              if k in quality}
        if fam in THESIS_FAMS or fam == LEVELS_FAM:
            tgt, inv = f.get("target_price"), f.get("invalidation")
            if isinstance(tgt, (int, float)) and isinstance(inv, (int, float)):
                row["target_price"] = float(tgt)
                row["invalidation"] = float(inv)
                if fam == LEVELS_FAM:
                    row["target_hit_before_invalidation"] = bool(y)
                elif "levels:" in str(src):
                    row["target_hit_before_invalidation"] = bool(y)
        out.append(row)
    return out


# ------------------------------------------------------------------ scoring
def hac_t(d: list[float]) -> float | None:
    """Newey-West t of the mean of d (lag floor(4 (n/100)^(2/9)))."""
    n = len(d)
    if n < 3:
        return None
    m = sum(d) / n
    e = [x - m for x in d]
    lag = int(4 * (n / 100.0) ** (2.0 / 9.0))
    s = sum(x * x for x in e) / n
    for k in range(1, lag + 1):
        w = 1 - k / (lag + 1)
        s += 2 * w * sum(e[i] * e[i - k] for i in range(k, n)) / n
    if s <= 1e-30:
        return 0.0 if abs(m) < 1e-15 else math.copysign(99.0, m)
    return m / math.sqrt(s / n)


def _cell(pairs: list[tuple[float, float, int]], context: str) -> dict:
    n = len(pairs)
    b = [(p - y) ** 2 for p, _, y in pairs]
    br = [(r - y) ** 2 for _, r, y in pairs]
    mb, mr = sum(b) / n, sum(br) / n
    ll = sum(-math.log(min(max(p if y else 1 - p, 1e-12), 1.0)) for p, _, y in pairs) / n
    bins = {}
    for p, _, y in pairs:
        bins.setdefault(min(int(p * 10), 9), []).append((p, y))
    ece = sum(len(v) / n * abs(sum(p for p, _ in v) / len(v) - sum(y for _, y in v) / len(v)) for v in bins.values())
    t = hac_t([x - z for x, z in zip(b, br)])
    bss = (1 - mb / mr) if mr > 0 else None
    if t is None or n < MIN_N or abs(t) < T_SIG:
        verdict = "not_demonstrated"
    else:
        verdict = "better" if t < 0 else "worse"
    elig = context == "live" and verdict == "better" and (bss or 0) > 0 and n >= MIN_N
    return {"n": n, "brier": round(mb, 5), "brier_ref": round(mr, 5), "bss_vs_ref": None if bss is None else round(bss, 4),
            "brier_half": round(sum((0.5 - y) ** 2 for *_, y in pairs) / n, 5), "log_loss": round(ll, 5),
            "ece": round(ece, 4), "t_hac_vs_ref": None if t is None else round(t, 2), "verdict": verdict,
            "promotion_eligible": elig}


def board(base: Path) -> dict:
    rows = read_ledger(base)
    fc = {r["fid"]: r for r in rows if r.get("kind") == "forecast"}
    from agent.evaluation.settlement import disputed
    bad = disputed(rows)  # D-175: a settle the second source disputes is excluded (never rewritten)
    st = {r["fid"]: r for r in rows if r.get("kind") == "settle" and r["fid"] not in bad}
    cells: dict[tuple, list] = {}
    open_n: dict[tuple, int] = {}
    for fid, f in fc.items():
        key = (f["context"], f["bot"], f["family"])
        s = st.get(fid)
        if s is None:
            open_n[key] = open_n.get(key, 0) + 1
            continue
        cells.setdefault(key, []).append((float(f["p"]), float(f["ref_p"]), int(s["y"])))
    out: dict = {}
    for key in sorted(set(cells) | set(open_n)):
        ctx, bot, fam = key
        c = _cell(cells[key], ctx) if key in cells else {"n": 0, "verdict": "not_demonstrated",
                                                         "promotion_eligible": False}
        c["open"] = open_n.get(key, 0)
        c["ref_kind"] = next((f["ref_kind"] for f in fc.values()
                              if (f["context"], f["bot"], f["family"]) == key), None)
        out.setdefault(ctx, {}).setdefault(bot, {})[fam] = c
    return {"schema": SCHEMA, "generated_utc": _now(), "chain": verify_chain(rows),
            "contexts": out,
            "rules": ["Families are never pooled; each cell is one question family for one bot in one context.",
                      "Promotion / weight needs context live, BSS > 0 vs the reference, HAC verdict better, n >= 30.",
                      "westworld_keyday days were chosen with hindsight: scored for learning, never for promotion.",
                      "ref_kind: thesis = printed baseline; mq = model p_use; ADV = 0.5; keyday = scripted-host shadow."]}


def pool_weights(brd: dict, family: str, bots: list[str]) -> list[float]:
    """Weights for the geometric mean of odds (no extremizing): live BSS per bot on this family, equal until
    every voice has n >= 30 (standing rule D-151)."""
    from .odds_pool import track_record_weights
    live = (brd.get("contexts") or {}).get("live") or {}
    bss, ns = [], []
    for b in bots:
        c = (live.get(b) or {}).get(family) or {}
        bss.append(c.get("bss_vs_ref"))
        ns.append(c.get("n", 0))
    return track_record_weights(bss, ns, min_n=MIN_N)


def pooled_p(brd: dict, family: str, ps: dict[str, float]) -> dict:
    from .odds_pool import geometric_mean_odds
    bots = sorted(ps)
    w = pool_weights(brd, family, bots)
    return {"p": geometric_mean_odds([ps[b] for b in bots], w), "weights": dict(zip(bots, w)),
            "rule": "geometric mean of odds, BSS weights only when every voice has n >= 30, never extremized"}


# ------------------------------------------------------------------ herding and H-DAC-1
def herding(day: Path, p_auto: float | None = None) -> dict:
    """Flag a day with no independent signal: QNT and MAC round-0 p both within HERD_EPS of the automatic answer
    (baseline / shadow), or identical to each other to 4 decimals."""
    ps = {}
    for role in ("QNT", "MAC"):
        for f in sorted(day.glob(f"10_tese_{role}*.json")):
            t = _load(f)
            if isinstance(t, dict) and _p_ok(t.get("pre_debate_p")):
                ps.setdefault(role, (float(t["pre_debate_p"]), t.get("baseline"), t.get("symbol"), t.get("direction")))
    if len(ps) < 2:
        return {"status": "insufficient", "roles": sorted(ps)}
    q, m = ps["QNT"], ps["MAC"]
    auto = p_auto if p_auto is not None else (q[1] if _p_ok(q[1]) else 0.5)
    near = all(abs(v[0] - float(auto)) < HERD_EPS for v in (q, m))
    same = round(q[0], 4) == round(m[0], 4) and q[2] == m[2] and q[3] == m[3]
    return {"status": "sem_sinal_independente" if (near or same) else "ok", "p": {"QNT": q[0], "MAC": m[0]},
            "auto": auto, "near_auto": near, "identical": same,
            "same_vehicle_and_direction": q[2] == m[2] and q[3] == m[3]}


def h_dac_1(base: Path, n_boot: int = 10000, seed: int = 19) -> dict:
    """Evaluate the pre-registered H-DAC-1 (docs/protocols/H_DAC_1_PREREGISTRATION.md) on live settled pairs."""
    reg = _load(Path(base) / "docs" / "protocols" / "H_DAC_1_PREREGISTRATION.json") or {}
    n_req = int(reg.get("n_required", 60))
    rows = read_ledger(base)
    fc = {r["fid"]: r for r in rows if r.get("kind") == "forecast" and r.get("context") == "live"}
    st = {r["fid"]: r for r in rows if r.get("kind") == "settle"}
    pairs = []
    for fid, f in fc.items():
        if f["family"] == "winner_post":
            pre = fc.get(f"live:t:{f.get('root_thesis_id')}:thesis_r0_blind")
            s = st.get(fid)
            if pre and s and (pre.get("at_utc") or "") >= reg.get("registered_utc", ""):
                y = int(s["y"])
                pairs.append((float(pre["p"]) - y) ** 2 - (float(f["p"]) - y) ** 2)
            continue
        if f["family"] != "thesis_pre":
            continue
        post = fc.get(fid[:-4] + ":post")
        s = st.get(fid)
        if post and s and (f.get("at_utc") or "") >= reg.get("registered_utc", ""):
            y = int(s["y"])
            pairs.append(((float(f["p"]) - y) ** 2 - (float(post["p"]) - y) ** 2))
    n = len(pairs)
    res = {"hypothesis": "H-DAC-1", "n": n, "n_required": n_req, "registered": bool(reg)}
    if n < 2:
        res.update(status="insufficient_data")
        return res
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(pairs) for _ in range(n)) / n for _ in range(n_boot))
    lo, hi = means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]
    mean = sum(pairs) / n
    status = ("pass" if lo > 0 else "fail") if n >= n_req else "accumulating"
    res.update(mean_brier_gain=round(mean, 6), ci95=[round(lo, 6), round(hi, 6)], status=status)
    return res


# ------------------------------------------------------------------ CLI
def refresh(base: Path, kd_root: Path | None = None, fallback=None, crosscheck: bool = False) -> dict:
    base = Path(base)
    new = []
    dd = base / "debate"
    for day in sorted(p for p in dd.iterdir() if p.is_dir() and p.name[:2] == "20") if dd.exists() else []:
        new.extend(ingest_live_day(day))
    kd = kd_root or base / "studies" / "historical_sim" / "advanced_lived" / "keyday"
    if kd.exists():
        new.extend(ingest_keyday(kd))
    nf = append(base, new)
    ns = append(base, settle(base, fallback=fallback))
    nx = 0
    if crosscheck:
        from agent.evaluation.settlement import crosscheck_ftd
        try:
            nx = append(base, crosscheck_ftd(base))
        except Exception:  # noqa: BLE001 - FTD cache missing: try again next run
            nx = 0
    brd = board(base)
    brd["h_dac_1"] = h_dac_1(base)
    brd["herding_live"] = {p.name: herding(p) for p in sorted(dd.iterdir())
                           if p.is_dir() and p.name[:2] == "20" and list(p.glob("10_tese_*.json"))} if dd.exists() else {}
    out = base / BOARD
    out.write_text(json.dumps(brd, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    fb = None
    try:
        from agent.evaluation.feedback import write_feedback
        fb = str(write_feedback(base, brd))
    except Exception as e:  # noqa: BLE001 - feedback is best-effort, the board is the record
        fb = f"feedback not written: {type(e).__name__}: {e}"
    return {"forecasts_new": nf, "settles_new": ns, "crosschecks_new": nx, "board": str(out), "chain": brd["chain"],
            "feedback": fb, "fallback_open_reasons": (fallback.log[-20:] if fallback is not None else None)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Per-bot ledger, settlement and scoreboard (D-155)")
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--refresh", action="store_true", help="ingest, settle and rewrite debate/placar.json")
    ap.add_argument("--alpaca-fallback", action="store_true",
                    help="D-175: settle via two Alpaca feeds in memory when no IEX HIST bar exists; cross-check SEC FTD")
    ap.add_argument("--settle-manual", nargs=3, metavar=("FID", "Y", "SOURCE"),
                    help="settle one forecast by hand with a cited source (append-only)")
    a = ap.parse_args(argv)
    base = Path(a.base_dir)
    if a.settle_manual:
        fid, y, src = a.settle_manual
        rows = settle(base, manual={fid: {"y": int(y), "source": src}})
        print(json.dumps({"settled": append(base, [r for r in rows if r["fid"] == fid])}))
        return 0
    fb = None
    if a.alpaca_fallback:
        from agent.evaluation.settlement import TwoFeedSettler
        fb = TwoFeedSettler()
    print(json.dumps(refresh(base, fallback=fb, crosscheck=a.alpaca_fallback), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
