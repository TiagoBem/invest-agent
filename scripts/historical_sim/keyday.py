"""D-152 key-day DAC debates inside the lived Westworld pass (Tiago, 9 Nov 2026).

The scripted host answers ordinary days. On a selected key day (FOMC decision, crisis anchor, budgeted) the drain
does NOT answer: ``gate`` parks the runner's request (``host_queue/requests/<id>.hold``; the runner must run with
``--host-hold-max``) and writes a debate request (full packet, backtest_so_far, rule draft, scripted-host shadow and a
point-in-time INJECT block of earlier key-day scores) for the ORQ to relay to the six DAC bots. ``answer`` validates
the assembled debate JSON with ``host_answer.check(require_roles=True)`` and writes the response the runner waits
for; the real debate decides the day. If no debate arrives within ``timeout_hours`` the gate releases the hold and the
scripted host answers (COMPLETE, recorded as ``fallback``), so a key day never times out into rule DEGRADED.

Never rewrites: ``answer`` refuses a day that is already checkpointed, already answered or already released to the
scripted host. INJECT text only uses outcomes settled by the current lived ``last_day`` (no look-ahead for the sim).
Key days are chosen with hindsight (crisis anchors); that is a selection choice, the packets stay PIT.

D-154 (protocol ``blind_r0_reveal_r1``): bot-facing text never carries the hindsight selection label (only a neutral
PIT label such as "scheduled FOMC decision"); hindsight labels stay in ``selected.json`` / ``ledger.jsonl`` (ORQ only).
Round 0 (``requests/<day>_<id>.md|.json``) is blind: packet + bt aggregate verdicts, no scripted-host shadow p and no
rule_draft p. The round-1 reveal (shadow, rule draft, BASE) is kept in ``private/`` and copied to
``requests/<day>_<id>.reveal.md|.json`` by ``reveal`` only once QNT and MAC have committed ``answers/<id>/QNT.r0.json``
and ``MAC.r0.json`` (sha256 logged). Requests held before D-154 keep the legacy single-file protocol.

  python3 -m scripts.historical_sim.keyday calendar [--write]     full calendar + budgeted selection for the rest
  python3 -m scripts.historical_sim.keyday gate <request_id>      rc 10 = held for debate, rc 11 = deferred until
                                                                  quota reset (drain stops runner; never scripted),
                                                                  rc 1 = scripted host
  python3 -m scripts.historical_sim.keyday reveal <request_id> [--force REASON]   round 1 after QNT/MAC round-0 commit
  python3 -m scripts.historical_sim.keyday answer <request_id> <debate.json>
  python3 -m scripts.historical_sim.keyday inject [--out FILE]    PIT INJECT text from scored key days
  python3 -m scripts.historical_sim.keyday status
"""
from __future__ import annotations

import argparse
import json
import hashlib
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LIVED = Path(os.environ.get("HIST_SIM_LIVED", str(ROOT / "studies/historical_sim/advanced_lived")))
CACHE = ROOT / "data-cache/historical_sim/agg"
LISBON = ZoneInfo("Europe/Lisbon")
END = date(2026, 10, 27)
DEFAULT_CONFIG = {"enabled": True, "max_debates": 22, "timeout_hours": 3.0, "cost_pct_per_debate": 2.5,
                  "budget_pct": 59.0, "note": "max_debates ~= budget_pct / cost_pct_per_debate (conservative)"}
HELD, RELEASE, DEFER = 10, 1, 11
GATE_CRASH = 70  # D-155: distinct from RELEASE so the drain retries instead of answering a key day by script
# D-157: DEFER = quota reserve paused; hold has defer_until_reset (no timeout); clim_loop stops the runner

# Crisis windows (inclusive). Hindsight selection; every packet inside stays point-in-time.
CRISIS_WINDOWS = [
    ("2014-10-13", "2014-10-17", "Oct 2014 Treasury flash rally"),
    ("2015-01-15", "2015-01-22", "SNB drops EURCHF floor / ECB QE"),
    ("2015-08-20", "2015-09-01", "China devaluation, 24 Aug flash crash"),
    ("2016-06-23", "2016-07-08", "Brexit referendum"),
    ("2016-11-08", "2016-11-18", "US election repricing"),
    ("2018-02-02", "2018-02-09", "Volmageddon"),
    ("2018-12-17", "2018-12-31", "Q4 2018 selloff"),
    ("2020-02-24", "2020-04-09", "COVID crash and Fed emergency response"),
    ("2022-01-03", "2022-12-30", "2022 rate shock"),
    ("2023-03-08", "2023-03-24", "SVB / regional banks"),
    ("2024-08-01", "2024-08-09", "Yen carry unwind"),
    ("2025-04-02", "2025-04-17", "Tariff shock"),
]
# Tier-1 anchors: regime turning points and crisis days (the budgeted debate list draws from these first).
ANCHORS = {
    "2014-10-15": "Treasury flash rally", "2015-01-15": "SNB floor removal", "2015-08-24": "China flash crash",
    "2015-12-16": "FOMC liftoff (first hike since 2006)", "2016-06-24": "Brexit result", "2016-11-09": "US election",
    "2018-02-05": "Volmageddon", "2018-12-19": "FOMC hike into Q4 selloff", "2019-07-31": "FOMC first cut",
    "2020-03-09": "COVID oil/rates crash", "2020-03-16": "Fed to zero (Sunday 15 Mar)", "2020-03-23": "Fed open-ended QE",
    "2022-03-16": "FOMC first hike of 2022", "2022-06-13": "Hot CPI aftermath / 75bp repricing",
    "2022-06-15": "FOMC 75bp", "2022-11-02": "FOMC 4th 75bp", "2023-03-13": "SVB weekend",
    "2023-07-26": "FOMC last hike", "2024-08-05": "Yen carry unwind", "2024-09-18": "FOMC first cut (50bp)",
    "2025-04-03": "Tariff shock day 1", "2025-04-09": "Tariff pause",
}


PROTOCOL = "blind_r0_reveal_r1"
# D-154: the only kinds a bot may see; anchor / crisis_window / fomc_unscheduled / tier reveal the hindsight selection.
PIT_KIND_LABELS = {
    "fomc_decision": "scheduled FOMC decision (statement ~14:00 ET, before the 21:00 UTC cutoff)",
    "cpi_visible": "CPI release (month+2 visibility rule)",
    "nfp_proxy": "first-Friday payrolls proxy (no payroll data in packet)",
}
NEUTRAL_LABEL = "selected key day"


def pit_label(entry: dict | None) -> str:
    """Neutral, outcome-free label for a selected key day (no hindsight crisis names)."""
    kinds = (entry or {}).get("kinds") or []
    labels = [PIT_KIND_LABELS[k] for k in ("fomc_decision", "cpi_visible", "nfp_proxy") if k in kinds]
    return "; ".join(labels) if labels else NEUTRAL_LABEL


def pit_key_day(entry: dict | None, day: str) -> dict:
    kinds = [k for k in (entry or {}).get("kinds") or [] if k in PIT_KIND_LABELS]
    return {"day": day, "label": pit_label(entry), "kinds_pit": kinds,
            "selection_note": "selected for a real debate under a fixed budget; the selection carries no information "
                              "about the outcome — forecast from the packet only"}


_ISO = re.compile(r"(?<![\d-])((?:19|20)\d\d)-(\d\d)-(\d\d)(?![\d])")
_YEAR = re.compile(r"(?<![\w-])((?:19|20)\d\d)(?![\w-])")


def scrub(text: str, as_of_day: str) -> str:
    """Redact ISO dates after ``as_of_day`` and bare years after its year from bot-facing prose (not the packet)."""
    if not text or not as_of_day:
        return text or ""
    day, year = as_of_day[:10], int(as_of_day[:4])
    out = _ISO.sub(lambda m: m.group(0) if m.group(0) <= day else "[post-as-of date]", text)
    return _YEAR.sub(lambda m: m.group(0) if int(m.group(1)) <= year else "[post-as-of year]", out)


def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def _weekday_on_or_after(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _first_friday(y: int, m: int) -> date:
    d = date(y, m, 1)
    return d + timedelta(days=(4 - d.weekday()) % 7)


def build_calendar(lo: date, hi: date = END, cache: Path = CACHE) -> list[dict]:
    """Every candidate key day in [lo, hi] (weekdays, as the runner iterates them) with its kinds and tier."""
    days: dict[str, dict] = {}

    def add(d: date, kind: str, label: str, tier: int):
        d = _weekday_on_or_after(d)
        if not lo <= d <= hi:
            return
        e = days.setdefault(d.isoformat(), {"day": d.isoformat(), "kinds": [], "labels": [], "tier": 9})
        if kind not in e["kinds"]:
            e["kinds"].append(kind)
            e["labels"].append(label)
        e["tier"] = min(e["tier"], tier)

    fomc = json.loads((cache / "fomc_calendar.json").read_text())
    for r in fomc.get("scheduled") or []:
        add(_d(r["decision"]), "fomc_decision", r.get("label", "FOMC"), 2)
    for r in fomc.get("unscheduled") or []:
        if "unscheduled" in (r.get("label") or ""):
            add(_d(r["decision"]), "fomc_unscheduled", r["label"], 2)
    for r in json.loads((cache / "cpi_nsa.json").read_text()):
        add(_d(r["pub"]), "cpi_visible", f"CPI {r['obs'][:7]} visible in packet (month+2 rule, not the real release)", 3)
    y, m = lo.year, lo.month
    while date(y, m, 1) <= hi:
        add(_first_friday(y, m), "nfp_proxy", "NFP first-Friday proxy (BLS calendar not in corpus; no payroll data)", 3)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    for a, b, label in CRISIS_WINDOWS:
        d = _d(a)
        while d <= _d(b):
            if d.weekday() < 5:
                add(d, "crisis_window", label, 3)
            d += timedelta(days=1)
    for k, label in ANCHORS.items():
        add(_d(k), "anchor", label, 1)
    for e in days.values():  # an FOMC / CPI day inside a crisis window is tier 2
        if e["tier"] == 3 and "crisis_window" in e["kinds"] and len(e["kinds"]) > 1:
            e["tier"] = 2
    return sorted(days.values(), key=lambda e: e["day"])


def select(cal: list[dict], after: str, max_debates: int) -> list[dict]:
    """Budgeted list: tier-1 anchors after ``after`` first, then tier-2 days spread evenly, chronological."""
    rest = [e for e in cal if e["day"] > after]
    t1 = [e for e in rest if e["tier"] == 1][:max_debates]
    t2 = [e for e in rest if e["tier"] == 2 and e not in t1]
    need = max_debates - len(t1)
    if need > 0 and t2:
        step = len(t2) / need
        t1 += [t2[int(i * step)] for i in range(min(need, len(t2)))]
    return sorted(t1, key=lambda e: e["day"])


# ---------------------------------------------------------------- files

def kd_dir(lived: Path | None = None) -> Path:
    p = (lived or LIVED) / "keyday"
    (p / "requests").mkdir(parents=True, exist_ok=True)
    return p


def load_config(lived: Path | None = None) -> dict:
    f = kd_dir(lived) / "config.json"
    cfg = dict(DEFAULT_CONFIG)
    if f.exists():
        cfg.update(json.loads(f.read_text()))
    return cfg


def _state(lived: Path) -> dict:
    try:
        return json.loads((lived / "state.json").read_text())
    except (OSError, ValueError):
        return {}


def ledger(lived: Path) -> list[dict]:
    f = kd_dir(lived) / "ledger.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []


def _log(lived: Path, rec: dict) -> None:
    rec = dict(rec, at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               at_lisbon=datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z"))
    with (kd_dir(lived) / "ledger.jsonl").open("a") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")


def _atomic(path: Path, text: str) -> None:
    tmp = path.with_name("." + path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def selected(lived: Path) -> dict:
    """Frozen selection (keyday/selected.json); built from the current last_day the first time."""
    f = kd_dir(lived) / "selected.json"
    if f.exists():
        return json.loads(f.read_text())
    cfg = load_config(lived)
    after = _state(lived).get("last_day") or "2000-01-01"
    cal = build_calendar(_d(after) + timedelta(days=1))
    sel = select(cal, after, int(cfg["max_debates"]))
    doc = {"built_after": after, "max_debates": cfg["max_debates"], "days": {e["day"]: e for e in sel},
           "calendar_count": len(cal), "calendar_by_kind": _by_kind(cal)}
    _atomic(f, json.dumps(doc, indent=1))
    return doc


def _by_kind(cal: list[dict]) -> dict:
    out: dict[str, int] = {}
    for e in cal:
        for k in e["kinds"]:
            out[k] = out.get(k, 0) + 1
    return out


# ---------------------------------------------------------------- scripted shadow (same policy as the drain)

def scripted_policy(req: dict, st: dict) -> dict:
    """The scripted host's choice for this request (BASE_M0_RECAL -> QNT -> climatology); shadow for scoring."""
    from scripts.historical_sim.backtest import recal_p
    targets = (req.get("rule_draft") or {}).get("targets") or {}
    pk = req.get("packet") or {}
    day = str(pk.get("day") or "")[:10]
    va = (pk.get("backtest_so_far") or {}).get("vs_actual") or {}
    rr, qn = va.get("BASE_M0_RECAL") or {}, va.get("ROLE_host_QNT") or {}
    use_recal = rr.get("brier") == "better" and rr.get("pnl") != "worse"
    use_qnt = qn.get("pnl") == "better" and qn.get("brier") != "worse"
    maps = ((st.get("agg") or {}).get("recal") or {}) if use_recal else {}
    out = {}
    for name, t in targets.items():
        roles = t.get("roles") or {}
        pre = float(t.get("m0_before") or (roles.get("BASE") or {}).get("p") or 0.5)
        if use_recal:
            p, _ = recal_p(maps.get(name), "BASE_M0", pre, day)
            out[name] = {"p": float(p), "w": 0.0, "policy": "BASE_M0_RECAL"}
        elif use_qnt and "QNT" in roles:
            out[name] = {"p": float(roles["QNT"]["p"]), "w": float(t.get("weight") or 0.0), "policy": "ROLE_host_QNT"}
        else:
            out[name] = {"p": float((roles.get("BASE") or {}).get("p") or pre), "w": 0.0, "policy": "climatology"}
    return out


# ---------------------------------------------------------------- scoring / INJECT (PIT: settled by last_day only)

def scores(lived: Path) -> list[dict]:
    st = _state(lived)
    try:
        sel_days = selected(lived)["days"]
    except (OSError, ValueError, KeyError):
        sel_days = {}
    last = st.get("last_day") or ""
    answered = {r["day"]: r for r in ledger(lived) if r.get("event") == "answered"}
    if not answered:
        return []
    rows = []
    lp = lived / "lessons.jsonl"
    if lp.exists():
        for line in lp.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("record_type") != "day" or r.get("day", "") > last:
                continue
            for s in r.get("settled") or []:
                a = answered.get(s.get("made_day"))
                if not a or s.get("status") != "scored":
                    continue
                y = 1.0 if s.get("up") else 0.0
                sh = ((a.get("shadow") or {}).get(s["series"]) or {}).get("p")
                rows.append({"day": s["made_day"], "series": s["series"], "up": bool(s.get("up")),
                             "p_debate": (a.get("p") or {}).get(s["series"]), "brier_debate": s.get("brier_post"),
                             "brier_base": s.get("brier_pre"),
                             "p_scripted": sh, "brier_scripted": None if sh is None else (sh - y) ** 2,
                             "pnl_frac": s.get("pnl_frac"),
                             "label": pit_label(sel_days.get(s["made_day"]))})  # D-154: never the hindsight label
    return rows


def inject_text(lived: Path, as_of_day: str | None = None) -> str:
    """PIT INJECT for the bots; prose scrubbed of dates after ``as_of_day`` (default: the lived tip)."""
    st = _state(lived)
    rows = scores(lived)
    led = ledger(lived)
    ans = [r for r in led if r.get("event") == "answered"]
    fb = [r for r in led if r.get("event") == "fallback"]
    lines = [f"INJECT — WESTWORLD key-day debates | lived through {st.get('last_day')} (PIT: only outcomes settled by then)",
             f"Key-day debates answered: {len(ans)}; released to scripted host after timeout: {len(fb)}."]
    if rows:
        def mean(k):
            v = [r[k] for r in rows if r.get(k) is not None]
            return (sum(v) / len(v), len(v)) if v else (None, 0)
        bd, n = mean("brier_debate")
        bs, _ = mean("brier_scripted")
        bb, _ = mean("brier_base")
        lines.append(f"Scored key-day targets n={n}: Brier debate {bd:.4f} | scripted shadow "
                     f"{'n/a' if bs is None else f'{bs:.4f}'} | BASE {bb:.4f} (0.25 = coin; lower is better). "
                     + ("n<30: not a verdict, do not change policy on this alone." if n < 30 else ""))
        for r in rows[-8:]:
            lines.append(f"- {r['day']} {r['series']} ({r['label']}): p_debate={r['p_debate']} p_scripted="
                         f"{None if r['p_scripted'] is None else round(r['p_scripted'], 4)} outcome="
                         f"{'up' if r['up'] else 'down'} Brier {r['brier_debate']:.4f} vs scripted "
                         f"{'n/a' if r['brier_scripted'] is None else f'{r['brier_scripted']:.4f}'}")
    else:
        lines.append("No key-day outcome scored yet.")
    for a in ans[-3:]:
        if a.get("lesson"):
            lines.append(f"Lesson {a['day']}: {scrub(a['lesson'][:300], a['day'])}")
    bt = None
    lp = kd_dir(lived) / "last_bt.json"
    if lp.exists():
        bt = json.loads(lp.read_text())
    if bt:
        act = bt.get("actual") or {}
        dem = [f"{k} brier {v['brier']} (t={v['t_brier']}) pnl {v['pnl']}" for k, v in sorted((bt.get("vs_actual") or {}).items())
               if "better" in (v.get("brier"), v.get("pnl")) or "worse" in (v.get("brier"), v.get("pnl"))]
        lines.append(f"BT through {bt.get('through')}: ACTUAL n={act.get('n')} Brier {act.get('brier')} "
                     f"pnl {act.get('pnl_sum')}. Demonstrated: " + ("; ".join(dem) or "none"))
    lines += ["Standing: PIT packet only, no memory of later dates (parametric_leakage_risk stays flagged).",
              "Direction 5d/1d has no demonstrated edge: keep |w| small (0 without a promoted channel); recalibrated "
              "BASE/M0 is the default p while its Brier is better. Where a model question shows edge, it is printed in "
              "the packet's model_questions verdicts (PIT, settled by this as-of); nothing else counts.",
              "Always bet a direction (p != 0.5 unless climatology is the honest base rate); ADV attacks from fresh "
              "context; RSK |w|<=0.03; EXE does not size. Lessons are priors, not evidence for the next packet.",
              "Round 0 is blind (QNT/MAC commit p before seeing the scripted shadow or rule draft); revise only in round 1."]
    return scrub("\n".join(lines), as_of_day or str(st.get("last_day") or ""))


# ---------------------------------------------------------------- gate / answer

def _req(lived: Path, rid: str) -> dict:
    return json.loads((lived / "host_queue" / "requests" / f"{rid}.json").read_text())


ANSWER_SCHEMA = {
    "targets": {"<series>": {"m0_after": "p in (0,1)", "weight": "|w|<=0.03", "roles": {"QNT": {"p": 0.5, "why": "..."},
                "MAC": {"p": 0.5, "why": "..."}}, "adv_attack": "...", "evidence": ["ids printed in packet.evidence_ids"]}},
    "roles": {"QNT": {"p": 0.5, "why": "..."}, "MAC": {"p": 0.5, "why": "..."},
              "ADV": {"fresh_context": True, "objection": "...", "lenses": {
                  "correct": {"material": False, "note": "..."}, "current": {"material": False, "note": "..."},
                  "source_real": {"material": False, "note": "..."}}},
              "JUI": {"scoreable": True}, "RSK": {"veto": False}, "EXE": {"chooses_size": False}},
    "lesson": "one sentence, no date after as_of"}


def _private(lived: Path) -> Path:
    p = kd_dir(lived) / "private"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _held(led: list[dict], rid: str) -> dict:
    return next((r for r in reversed(led) if r.get("request_id") == rid and r.get("event") == "held"), {})


def keyday_packet(pk: dict, day: str) -> tuple[dict, list[str]]:
    """Bot-facing packet copy: adds the PIT scheduled-FOMC event when the runner packet predates D-154.
    Returns (packet, ids added here). The runner's own request is never modified."""
    from scripts.historical_sim.pit_context import fomc_scheduled_event
    pk = json.loads(json.dumps(pk, default=str))
    try:
        as_of = datetime.fromisoformat(str(pk.get("as_of")).replace("Z", "+00:00"))
    except ValueError:
        as_of = datetime.fromisoformat(day + "T21:00:00+00:00")
    added = []
    ev = fomc_scheduled_event(day, as_of)
    have = {e.get("id") for e in pk.get("events_today") or [] if isinstance(e, dict)}
    if ev is not None and ev["id"] not in have:
        pk["events_today"] = list(pk.get("events_today") or []) + [dict(ev, added_by="keyday D-154")]
        pk["evidence_ids"] = list(pk.get("evidence_ids") or []) + [ev["id"]]
        added.append(ev["id"])
    return pk, added


def _blind_draft(draft: dict) -> dict:
    """Targets and scoreability only: no m0_before/m0_after, no role p, no rule weights."""
    out = {}
    for name, t in ((draft or {}).get("targets") or {}).items():
        out[name] = {"scoreable": t.get("scoreable"), "jui": t.get("jui")}
    return out


def _bt_verdicts(bt: dict | None) -> dict | None:
    """backtest_so_far aggregate verdicts (allowed in round 0): verdict words, n and t only, per kind."""
    if not bt:
        return bt
    va = {k: {f: v.get(f) for f in ("n", "brier", "pnl", "t_brier", "t_pnl")} for k, v in (bt.get("vs_actual") or {}).items()}
    return {"id": bt.get("id"), "through": bt.get("through"), "actual": bt.get("actual"), "vs_actual": va}



def _write_defer_marker(lived: Path, day: str, rid: str, reason: str) -> None:
    """ORQ + clim_loop read this; drain stops the runner so --host-hold-max never expires into DEGRADED."""
    doc = {"schema": "keyday_defer_until_reset/1", "decision": "D-157",
           "day": day, "request_id": rid, "reason": reason,
           "reset_lisbon": "Sunday 16:40 Europe/Lisbon (next Grok Bot weekly reset)",
           "resume": "see keyday/README.md § defer_until_reset / D-157"}
    _atomic(kd_dir(lived) / "DEFER_UNTIL_RESET.json", json.dumps(doc, indent=1))
        # Only signal the live drain when operating on the real lived tree (never from unit tests).
    if lived.resolve() == LIVED.resolve():
        try:
            Path("/workspace/hs/STOP_DRAIN").write_text(f"D-157 defer {day} {rid}\n")
        except OSError:
            pass


def _defer(lived: Path, rid: str, day: str, why: str, now: datetime) -> int:
    """Park the key day with no timeout and signal the drain to stop the runner cleanly (D-157)."""
    hold = lived / "host_queue" / "requests" / f"{rid}.hold"
    meta = {"held_at_utc": now.isoformat(timespec="seconds"), "day": day, "defer_until_reset": True, "reason": why}
    _atomic(hold, json.dumps(meta))
    _write_defer_marker(lived, day, rid, why)
    if not any(r.get("day") == day and r.get("event") == "deferred" for r in ledger(lived)):
        _log(lived, {"event": "deferred", "day": day, "request_id": rid, "reason": why,
                     "protocol": "defer_until_reset"})
    return DEFER


def gate(rid: str, lived: Path | None = None, now: datetime | None = None) -> int:
    lived = lived or LIVED
    cfg = load_config(lived)
    if not cfg.get("enabled"):
        return RELEASE
    req = _req(lived, rid)
    pk = req.get("packet") or {}
    day = str(pk.get("day") or "")[:10]
    sel = selected(lived)["days"]
    if day not in sel or not (req.get("rule_draft") or {}).get("targets"):
        return RELEASE
    led = ledger(lived)
    if any(r.get("day") == day and r.get("event") in ("fallback", "answered") for r in led):
        return RELEASE
    hold = lived / "host_queue" / "requests" / f"{rid}.hold"
    now = now or datetime.now(timezone.utc)
    if hold.exists():
        meta = json.loads(hold.read_text())
        # D-157: defer_until_reset holds never time out into the scripted host (quota pause / owner stop).
        if meta.get("defer_until_reset"):
            _write_defer_marker(lived, day, rid, meta.get("reason") or "defer_until_reset")
            return DEFER
        since = datetime.fromisoformat(meta["held_at_utc"])
        if now - since > timedelta(hours=float(cfg["timeout_hours"])):
            hold.unlink(missing_ok=True)
            _log(lived, {"event": "fallback", "day": day, "request_id": rid, "reason": "debate timeout"})
            return RELEASE
        return HELD
    held_days = {r["day"] for r in led if r.get("event") in ("held", "deferred")}
    if len(held_days) >= int(cfg["max_debates"]):
        return RELEASE
    # D-157 (was D-155 release-to-scripted): when the live-routine quota reserve is breached, DEFER the key day
    # (hold with no timeout + drain stops the runner) so it is never answered by the scripted host. An already-held
    # day above is unaffected. Owner t290u 9 Nov: remaining selected key days must wait for the Sunday reset.
    # Unit tests use a temporary lived tree; only the real LIVED tree consults QUOTA_RESERVE_PAUSE.
    if lived.resolve() == LIVED.resolve():
        try:
            from agent.ops.quota_reserve import keyday_policy
            policy, why = keyday_policy(ROOT)
        except Exception as exc:  # pragma: no cover
            policy, why = "allow", f"quota guard unavailable: {type(exc).__name__}"
        if policy == "defer":
            return _defer(lived, rid, day, why, now)
    st = _state(lived)
    if st.get("last_day") and day <= st["last_day"]:
        return RELEASE  # stale request; never reopen a checkpointed day
    e = sel[day]
    if pk.get("backtest_so_far"):
        _atomic(kd_dir(lived) / "last_bt.json", json.dumps(pk["backtest_so_far"]))
    shadow = scripted_policy(req, st)
    try:
        rules = (lived / "host_queue" / "STANDING_RULES.md").read_text()
    except OSError:
        rules = ""
    bpk, added = keyday_packet(pk, day)
    deadline = now + timedelta(hours=float(cfg["timeout_hours"]))
    common = {"request_id": rid, "day": day, "as_of": pk.get("as_of"), "protocol": PROTOCOL,
              "key_day": pit_key_day(e, day), "deadline_utc": deadline.isoformat(timespec="seconds"),
              "deadline_lisbon": deadline.astimezone(LISBON).strftime("%Y-%m-%d %H:%M %Z"),
              "prompt": scrub(req.get("prompt") or "", day), "prompt_version": req.get("prompt_version"),
              "standing_rules": scrub(rules, day), "inject_before_debate": inject_text(lived, as_of_day=day)}
    r0 = dict(common, schema="hist_sim_keyday_round0/1", round=0, packet=bpk,
              targets=_blind_draft(req.get("rule_draft")), backtest_verdicts=_bt_verdicts(pk.get("backtest_so_far")),
              keyday_evidence_ids=added, round0_answer=ROUND0_SCHEMA,
              how_to_commit=f"QNT and MAC write keyday/answers/{rid}/QNT.r0.json and MAC.r0.json, then ORQ runs "
                            f"`python3 -m scripts.historical_sim.keyday reveal {rid}`")
    r1 = {"schema": "hist_sim_keyday_reveal/1", "round": 1, "request_id": rid, "day": day, "protocol": PROTOCOL,
          "key_day": pit_key_day(e, day), "rule_draft": req.get("rule_draft"), "scripted_host_shadow": shadow,
          "base": {n: (t.get("roles") or {}).get("BASE") for n, t in ((req.get("rule_draft") or {}).get("targets") or {}).items()},
          "backtest_so_far": pk.get("backtest_so_far"), "answer_schema": ANSWER_SCHEMA,
          "how_to_answer": f"python3 -m scripts.historical_sim.keyday answer {rid} <debate.json>"}
    base = kd_dir(lived) / "requests" / f"{day}_{rid}"
    priv = _private(lived) / f"{day}_{rid}"
    _atomic(base.with_suffix(".json"), json.dumps(r0, indent=1, default=str))
    _atomic(base.with_suffix(".md"), render_round0_md(r0))
    _atomic(priv.with_name(priv.name + ".reveal.json"), json.dumps(r1, indent=1, default=str))
    _atomic(priv.with_name(priv.name + ".reveal.md"), render_reveal_md(r1))
    _atomic(hold, json.dumps({"held_at_utc": now.isoformat(timespec="seconds"), "day": day}))
    _log(lived, {"event": "held", "day": day, "request_id": rid, "label": "; ".join(e["labels"]),
                 "label_pit": pit_label(e), "protocol": PROTOCOL, "keyday_evidence_ids": added,
                 "request_file": str(base.with_suffix(".md")),
                 "reveal_private": str(priv.with_name(priv.name + ".reveal.md")), "shadow": shadow})
    return HELD


ROUND0_SCHEMA = {"role": "QNT|MAC", "round": 0, "targets": {"<series>": {"p": "p(up) in (0,1)", "why": "...",
                 "evidence": ["ids printed in packet.evidence_ids"]}},
                 "note": "commit before the reveal; no scripted shadow, rule draft or BASE p is shown in round 0"}


def _header(doc: dict, title: str) -> list[str]:
    return [f"# Westworld KEY-DAY DAC debate — {title} — as-of {doc['day']} ({doc['key_day']['label']})",
            f"request_id `{doc['request_id']}` | relay deadline (wall clock) {doc['deadline_lisbon']}, else the scripted "
            "host decides the day.", "", doc["key_day"]["selection_note"], ""]


def render_round0_md(doc: dict) -> str:
    pk = doc["packet"]
    out = _header(doc, "ROUND 0 (blind)") + [
        "## Protocol", "Round 0: QNT and MAC each commit p(up) per target from the packet alone, independently "
        "(no shadow, no rule draft, no BASE p in this file; do not open host_queue/ or keyday/private/). "
        "Round 1 (reveal) follows after both commits; ADV/JUI/RSK/EXE work from round 0 + reveal.", "",
        "## INJECT (read first; PIT through the lived tip)", doc["inject_before_debate"], "",
        "## Task", doc["prompt"], "",
        "Targets to forecast (direction of the next print): " + ", ".join(doc["targets"]), "",
        "## events_today", json.dumps(pk.get("events_today"), indent=1), "",
        "## backtest_so_far — aggregate verdicts only", json.dumps(doc["backtest_verdicts"], indent=1), "",
        "## Packet (PIT)", "```json", json.dumps(pk, indent=1, default=str), "```", "",
        "## Round-0 commit schema (QNT.r0.json / MAC.r0.json)", "```json", json.dumps(doc["round0_answer"], indent=1),
        "```", "", doc["how_to_commit"], "", "## Standing rules", doc["standing_rules"]]
    return "\n".join(out)


def render_reveal_md(doc: dict) -> str:
    out = [f"# Westworld KEY-DAY DAC debate — ROUND 1 reveal — as-of {doc['day']} ({doc['key_day']['label']})",
           f"request_id `{doc['request_id']}`", "",
           "For ADV/JUI/RSK/EXE, and for QNT/MAC revision of their committed round-0 p (state what changed and why; "
           "a move toward the shadow needs a packet reason, not conformity).", "",
           "## Scripted host shadow (what the day gets without the debate; attack or overrule it)",
           json.dumps(doc["scripted_host_shadow"], indent=1), "", "## BASE (rule draft)", json.dumps(doc["base"], indent=1),
           "", "## backtest_so_far (bt:cumulative, full)", json.dumps(doc["backtest_so_far"], indent=1), "",
           "## rule_draft", json.dumps(doc["rule_draft"], indent=1), "",
           "## Answer schema (ORQ assembles from the six roles)", "```json", json.dumps(doc["answer_schema"], indent=1),
           "```", "", f"Submit: `{doc['how_to_answer']}`"]
    return "\n".join(out)


def render_md(doc: dict) -> str:
    """Legacy (pre-D-154) single-file request; kept for requests held before the blind protocol."""
    pk = doc["packet"]
    tg = doc["rule_draft"]["targets"]
    out = [f"# Westworld KEY-DAY DAC debate — as-of {doc['day']} ({pit_label(doc.get('key_day'))})",
           f"request_id `{doc['request_id']}` | answer by {doc['deadline_lisbon']} or the scripted host decides the day.",
           "", "## INJECT (read first; PIT through the lived tip)", doc["inject_before_debate"], "",
           "## Task", doc["prompt"] or "", "",
           "Targets to forecast (direction of the next print): " + ", ".join(tg), "",
           "## Scripted host shadow (what the day gets without the debate; attack or overrule it)",
           json.dumps(doc["scripted_host_shadow"], indent=1), "", "## backtest_so_far (bt:cumulative)",
           json.dumps(pk.get("backtest_so_far"), indent=1), "", "## rule_draft", json.dumps(doc["rule_draft"], indent=1),
           "", "## Packet (full, PIT)", "```json", json.dumps(pk, indent=1, default=str), "```", "",
           "## Answer schema (ORQ assembles from the six roles)", "```json", json.dumps(doc["answer_schema"], indent=1),
           "```", "", f"Submit: `{doc['how_to_answer']}`", "", "## Standing rules", doc["standing_rules"]]
    return "\n".join(out)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _r0_p(p: Path) -> dict | None:
    try:
        d = json.loads(p.read_text())
        return {s: float(t["p"]) for s, t in (d.get("targets") or {}).items() if isinstance(t, dict) and "p" in t}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def reveal(rid: str, lived: Path | None = None, force: str | None = None) -> str:
    """Round 1: copy the private reveal into requests/ once QNT and MAC round-0 commits exist (sha256 logged)."""
    lived = lived or LIVED
    led = ledger(lived)
    held = _held(led, rid)
    if not held or held.get("protocol") != PROTOCOL:
        raise SystemExit(f"REFUSED {rid}: not a held {PROTOCOL} key-day request")
    if not (lived / "host_queue" / "requests" / f"{rid}.hold").exists():
        raise SystemExit(f"REFUSED {rid} is no longer held")
    day = held["day"]
    ans = kd_dir(lived) / "answers" / rid
    commits = {}
    for role in ("QNT", "MAC"):
        f = ans / f"{role}.r0.json"
        if f.exists():
            commits[role] = {"file": str(f), "sha256": _sha(f), "p": _r0_p(f),
                             "mtime_utc": datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")}
    missing = [r for r in ("QNT", "MAC") if r not in commits]
    if missing and not force:
        raise SystemExit(f"REFUSED reveal {rid}: round-0 commit missing for {missing} (use --force REASON)")
    src = _private(lived) / f"{day}_{rid}"
    dst = kd_dir(lived) / "requests" / f"{day}_{rid}"
    for suf in (".reveal.json", ".reveal.md"):
        _atomic(dst.with_name(dst.name + suf), src.with_name(src.name + suf).read_text())
    _log(lived, {"event": "revealed", "day": day, "request_id": rid, "round0": commits,
                 "forced": force if missing else None, "reveal_file": str(dst.with_name(dst.name + ".reveal.md"))})
    return f"OK reveal {day} round0={sorted(commits)}" + (f" FORCED({force}) missing={missing}" if missing else "")


def answer(rid: str, path: str, lived: Path | None = None) -> str:
    lived = lived or LIVED
    from scripts.historical_sim.host_answer import check
    q = lived / "host_queue"
    req = _req(lived, rid)
    day = str(req["packet"]["day"])[:10]
    st = _state(lived)
    if st.get("last_day") and day <= st["last_day"]:
        raise SystemExit(f"REFUSED {day} already lived (never rewrite)")
    if (q / "responses" / f"{rid}.json").exists():
        raise SystemExit(f"REFUSED {rid} already answered")
    led = ledger(lived)
    if any(r.get("day") == day and r.get("event") == "fallback" for r in led):
        raise SystemExit(f"REFUSED {day} was released to the scripted host")
    if not (q / "requests" / f"{rid}.hold").exists():
        raise SystemExit(f"REFUSED {rid} is not held for a key-day debate")
    held = next((r for r in reversed(led) if r.get("day") == day and r.get("event") == "held"), {})
    blind = held.get("protocol") == PROTOCOL
    rev = next((r for r in reversed(led) if r.get("request_id") == rid and r.get("event") == "revealed"), None)
    if blind and rev is None:
        raise SystemExit(f"REFUSED {rid}: round-0 blind protocol — run `keyday reveal {rid}` after the QNT/MAC commits")
    d = json.loads(Path(path).read_text())
    d["id"] = rid
    extra = [x for x in held.get("keyday_evidence_ids") or [] if x not in set(req["packet"].get("evidence_ids") or [])]
    if extra:  # D-154: ids printed only in the key-day copy are valid for the debate but unknown to the runner
        creq = json.loads(json.dumps(req))
        creq["packet"]["evidence_ids"] = list(creq["packet"].get("evidence_ids") or []) + extra
        out = check(d, creq, require_roles=True)
        for t in out["targets"].values():
            if isinstance(t.get("evidence"), list):
                t["keyday_evidence"] = [x for x in t["evidence"] if x in extra]
                t["evidence"] = [x for x in t["evidence"] if x not in extra]
    else:
        out = check(d, req, require_roles=True)
    doc = {"output": out, "provenance": {
        "provider": "dac-bots-keyday-debate", "model": "DAC six-role debate (QNT, MAC, ADV, JUI, RSK, EXE) relayed by ORQ",
        "note": "packet-only; parametric_leakage_risk true; D-152 key day", "day": req["packet"]["day"],
        "prompt_version": req.get("prompt_version"), "key_day": held.get("label_pit") or pit_label(selected(lived)["days"].get(day)),
        "protocol": held.get("protocol") or "legacy_single_file",
        "round0": (rev or {}).get("round0"), "round0_forced": (rev or {}).get("forced")}}
    _atomic(q / "responses" / f"{rid}.json", json.dumps(doc, indent=1))
    (q / "requests" / f"{rid}.hold").unlink(missing_ok=True)
    _log(lived, {"event": "answered", "day": day, "request_id": rid, "label": held.get("label"),
                 "label_pit": held.get("label_pit") or pit_label(selected(lived)["days"].get(day)),
                 "protocol": held.get("protocol") or "legacy_single_file",
                 "p": {s: t["m0_after"] for s, t in out["targets"].items()},
                 "w": {s: t["weight"] for s, t in out["targets"].items()},
                 "shadow": held.get("shadow"), "lesson": out.get("lesson")})
    return f"OK {day} key-day debate written"


def status(lived: Path | None = None) -> dict:
    lived = lived or LIVED
    sel = selected(lived)
    led = ledger(lived)
    last = _state(lived).get("last_day")
    ev = {}
    for r in led:
        ev[r["day"]] = r["event"]
    holds = sorted(p.name for p in (lived / "host_queue" / "requests").glob("*.hold"))
    nxt = [d for d in sorted(sel["days"]) if not last or d > last]
    defer = None
    dp = kd_dir(lived) / "DEFER_UNTIL_RESET.json"
    if dp.exists():
        try:
            defer = json.loads(dp.read_text())
        except (OSError, json.JSONDecodeError):
            defer = {"present": True}
    return {"last_day": last, "selected": len(sel["days"]), "events": ev, "holds": holds,
            "next_key_days": nxt[:5], "remaining_key_days": len(nxt), "defer_until_reset": defer,
            "config": load_config(lived)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="keyday")
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("calendar")
    c.add_argument("--from", dest="lo", default=None)
    c.add_argument("--write", action="store_true")
    g = sp.add_parser("gate")
    g.add_argument("rid")
    rv = sp.add_parser("reveal")
    rv.add_argument("rid")
    rv.add_argument("--force", default=None, help="reason; reveal although a round-0 commit is missing (logged)")
    a = sp.add_parser("answer")
    a.add_argument("rid")
    a.add_argument("file")
    i = sp.add_parser("inject")
    i.add_argument("--out", default=None)
    sp.add_parser("status")
    x = ap.parse_args(argv)
    if x.cmd == "calendar":
        last = _state(LIVED).get("last_day") or "2000-01-01"
        lo = _d(x.lo) if x.lo else _d(last) + timedelta(days=1)
        cal = build_calendar(lo)
        cfg = load_config()
        sel = select(cal, (lo - timedelta(days=1)).isoformat(), int(cfg["max_debates"]))
        doc = {"from": lo.isoformat(), "to": END.isoformat(), "count": len(cal), "by_kind": _by_kind(cal),
               "by_tier": {t: sum(1 for e in cal if e["tier"] == t) for t in (1, 2, 3)},
               "selected_count": len(sel), "selected": [(e["day"], "; ".join(e["labels"])) for e in sel],
               "est_usage_pct": round(len(sel) * float(cfg["cost_pct_per_debate"]), 1)}
        if x.write:
            _atomic(kd_dir() / "calendar_full.json", json.dumps({"summary": doc, "days": cal}, indent=1))
        print(json.dumps(doc, indent=1))
    elif x.cmd == "gate":
        try:
            rc = gate(x.rid)
        except Exception as exc:  # D-155: a crash must not look like RELEASE (exit 1) to the drain loop
            print(f"keyday gate crashed: {type(exc).__name__}: {exc}", file=sys.stderr)
            sys.exit(GATE_CRASH)
        print("DEFER" if rc == DEFER else ("HELD" if rc == HELD else "SCRIPTED"))
        sys.exit(rc)
    elif x.cmd == "reveal":
        print(reveal(x.rid, force=x.force))
    elif x.cmd == "answer":
        print(answer(x.rid, x.file))
    elif x.cmd == "inject":
        t = inject_text(LIVED)
        if x.out:
            Path(x.out).write_text(t)
        print(t)
    else:
        print(json.dumps(status(), indent=1))


if __name__ == "__main__":
    main()
