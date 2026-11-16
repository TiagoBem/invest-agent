"""Advanced accelerated hist-sim: DAILY from 2000-01-03, short DAC + M0 every day.

Force-advance clock: the next as-of starts the moment a day is finished; no wall-time
sleeps. Point-in-time gate reuses clock/corpus/load from the weekly path. Outputs live in
studies/historical_sim/advanced/ (the weekly ledger is untouched):

  decisions.jsonl         one line per simulated day (targets, p, weight)
  lessons.jsonl           one line per day + a 'consolidated' line per month
  progress_advanced.json  phase, days_done, ETA, calibration so far
  state.json              resume checkpoint (written after every day)

Usable mid-run: every line is final once written and only uses data published by its
as-of; readers can tail lessons.jsonl at any time (`read_lessons.py --root advanced`).

The lived file-queue pass (`advanced_batch.py`) does not write this directory.
Its ledger and lessons live under `studies/historical_sim/advanced_lived/`.
`read_lessons.py --root auto` prefers a lived lesson for a day and otherwise
uses this file. Do not delete or truncate these outputs to make room for it.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from agent.core.pit import LeakageError

from agent.debate.role_rules import HOST_PROMPT_LINE, ROLES as DAC_ROLES, rules_for

from .advanced_debate_host import ROLES, rule_debate
from . import backtest as _bt
from . import brier_levers as _bl
from .clock import CACHE, STUDIES, TARGET, as_of_dt
from .corpus import visible_points
from .load import load_corpus
from .pit_context import COVERAGE_VERSION, OUT_OF_SCOPE, PACKET_VERSION, build_context

ADV_START = date(2000, 1, 3)  # first US session of 2000 (Mon 3 Jan 2000)
ADV_VERSION = "hist-sim-adv-2026-10-27.1"
OUT = Path(os.environ.get("HIST_SIM_ADV_OUT", str(STUDIES / "advanced")))
DUR = 8.0  # duration proxy for a 10y position, P&L = -dur * dy
# D-141: packet v2 + host prompt v2 apply to NEW days only. Days already in state.json are never re-run, and a
# host answer in the v1 shape (no top-level roles block) is still accepted; the day is then DEGRADED, not lost.
PROMPT_VERSION = "dac-m0-daily-2"
PROMPT_VERSION_V1 = "dac-m0-daily-1"
HOST_PROMPT_V2 = (
    "You are the DAC team for this as-of ONLY. Use only the packet; no knowledge after as_of. "
    "Packet v2 adds context (Treasury curve, ECB FX crosses, NY Fed EFFR and FOMC target, CFTC TFF positioning "
    "once released, GDELT when loaded), events_today and coverage. A channel marked ABSENT, STALE, PARTIAL or OUT "
    "is missing: never fill it from memory. QNT and MAC each give a directional p per target (abstain only with "
    "hold_thesis:<id> or no_capital_under_brakes:<id>); ADV attacks from a fresh context (thesis + packet facts "
    "only) with lenses correct, current, source_real; RSK sizes |weight|<=0.03; JUI judges scoreability; M0 gives "
    "p before/after. Return JSON {targets:{S:{m0_after, weight, roles:{QNT:{p,why},MAC:{p,why}}, adv_attack, "
    "evidence:[ids]}}, roles:{QNT:{p,why}, MAC:{p,why}, ADV:{fresh_context:true, objection, lenses:{correct:"
    "{material,note}, current:{material,note}, source_real:{material,note}}}, JUI:{scoreable}, RSK:{veto}, "
    "EXE:{chooses_size:false}}, lesson}. Evidence ids must be ids printed in this packet (ctx:..., evt:...). "
    "rule_draft is a deterministic draft you may attack or overrule. Without a valid top-level roles block the day "
    "is DEGRADED, not success. Standing rules: see standing_rules_ref (read once per session). " + HOST_PROMPT_LINE
)
STANDING_RULES_NAME = "STANDING_RULES.md"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def weekdays(a: date, b: date):
    d = a
    while d <= b:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def fresh_state() -> dict:
    return {"version": ADV_VERSION, "last_day": None, "nav": 1.0, "peak": 1.0, "pending": {},
            "stats": {}, "loss": {}, "weights": {}, "mkt_last_obs": None,
            "agg": {"scored": {}, "brier_pre": {}, "brier_post": {}, "helped": 0, "hurt": 0,
                    "brain": {}, "leak_flags": 0, "days_done": 0}, "month": None, "month_notes": []}


def _append(path: Path, rec: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")


def _atomic(path: Path, doc: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _truncate_after(path: Path, last_day: str | None) -> None:
    """Resume safety: drop lines written after the last checkpointed day."""
    if not path.exists():
        return
    keep = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if last_day is not None and r.get("day", "") <= last_day:
            keep.append(line)
    path.write_text("".join(l + "\n" for l in keep), encoding="utf-8")


def _yoy_at(cpi, k_back: int):
    pts = cpi[: len(cpi) - k_back] if k_back else cpi
    if len(pts) < 13 or not pts[-13].value:
        return None
    return pts[-1].value / pts[-13].value - 1.0


def build_packet(corpus, as_of: datetime, st: dict, prev_as_of: datetime | None = None) -> dict:
    ust = visible_points(corpus.ust, corpus._ust_pubs, as_of)
    fx = visible_points(corpus.fx, corpus._fx_pubs, as_of)
    mkt = visible_points(corpus.mkt, corpus._mkt_pubs, as_of)
    cpi = visible_points(corpus.cpi, corpus._cpi_pubs, as_of)
    for p in (*ust[-5:], *fx[-5:], *mkt[-2:], *cpi[-2:]):
        if p.pub > as_of:
            raise LeakageError(f"{p.series} {p.pub} > {as_of}")
    day = as_of.date()
    series = {}
    for name, pts in (("ust10y", ust), ("eurusd", fx)):
        if not pts:
            series[name] = {"tail": [], "predict": False, "scoreable": False, "why_unscoreable": "series not published yet"}
            continue
        fresh = (day - datetime.strptime(pts[-1].obs, "%Y-%m-%d").date()).days <= 7
        series[name] = {"tail": [p.value for p in pts[-300:]], "last_obs": pts[-1].obs, "last": pts[-1].value,
                        "predict": name not in st["pending"], "scoreable": fresh,
                        "why_unscoreable": None if fresh else "last print older than 7 days"}
    new_month = bool(mkt) and mkt[-1].obs != st["mkt_last_obs"]
    if mkt:
        lvl, idx = [1.0], 1.0
        for p in mkt[-120:]:
            idx *= 1.0 + p.value
            lvl.append(idx)
        series["us_mkt"] = {"tail": lvl, "last_obs": mkt[-1].obs, "last": lvl[-1],
                            "mom12": sum(p.value for p in mkt[-12:]) if len(mkt) >= 12 else None,
                            "predict": new_month and "us_mkt" not in st["pending"], "scoreable": True,
                            "why_unscoreable": None}
    y0, y3 = _yoy_at(cpi, 0), _yoy_at(cpi, 3)
    v2 = build_context(corpus, as_of, ust10=ust, cpi=cpi, mkt=mkt, fx_eur=fx, prev_as_of=prev_as_of)
    gaps = list(v2["gaps"])
    if day.isoformat() < "2016-12-12":
        gaps.append("no_daily_equity_before_iex")
    return {
        "as_of": _iso(as_of), "day": day.isoformat(), "series": series,
        "packet_version": PACKET_VERSION, "coverage_version": COVERAGE_VERSION,
        "cpi_yoy": y0, "cpi_yoy_delta_3m": None if y0 is None or y3 is None else y0 - y3,
        "ust10y_delta_63": (ust[-1].value - ust[-64].value) if len(ust) > 64 else None,
        "drawdown": st["nav"] / st["peak"] - 1.0,
        "context": v2["context"], "events_today": v2["events_today"], "coverage": v2["coverage"],
        "evidence_ids": v2["evidence_ids"],
        "gaps": gaps,
        "_mkt_last_obs": mkt[-1].obs if mkt else None,
    }


def write_standing_rules(queue_dir: Path) -> Path:
    """One file per host queue with the D-126 standing rules for every role (read once per host session)."""
    queue_dir = Path(queue_dir)
    queue_dir.mkdir(parents=True, exist_ok=True)
    body = ["# Standing rules for the lived hist-sim host (D-126, D-141)", "",
            "Priors, not evidence. Packet facts and printed numbers win over this text.", ""]
    shared = rules_for("QNT").rsplit("\n", 2)[0]
    body.append(shared.strip())
    body.append("")
    for r in DAC_ROLES:
        body.append(f"- {r}: " + rules_for(r).strip().splitlines()[-1])
    body += ["", "Out of scope in the lived window (never fill from memory):"]
    body += [f"- {k}: {v}" for k, v in OUT_OF_SCOPE.items()]
    path = queue_dir / STANDING_RULES_NAME
    text = "\n".join(body) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        tmp = path.with_suffix(".md.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    return path


def fan_in(brain: str, host_configured: bool, roles_status: str | None, bad_evidence: list[str],
           has_targets: bool = True) -> dict:
    """Lived-day fan-in (parity with live D-126/D-138): data gaps are coverage warnings, not failures.

    RULE_ONLY: no host configured (rule baseline tree). NO_TARGETS: nothing was due (e.g. a holiday with no
    fresh print), so no debate was requested. COMPLETE: host answer with a valid D-126 roles block and only
    packet evidence ids. DEGRADED: anything else, with the reasons."""
    if not host_configured:
        return {"status": "RULE_ONLY", "reasons": []}
    if not has_targets:
        return {"status": "NO_TARGETS", "reasons": []}
    reasons = []
    if brain != "host":
        reasons.append("host_unavailable_rule_brain")
    elif roles_status != "ok":
        reasons.append(roles_status or "roles_missing")
    if bad_evidence:
        reasons.append("evidence_not_in_packet:" + ",".join(bad_evidence[:3]))
    return {"status": "DEGRADED" if reasons else "COMPLETE", "reasons": reasons}


def _host_debate(pk: dict, draft: dict, provider) -> dict | None:
    from agent.agents.providers import ProviderError
    slim = json.loads(json.dumps({k: v for k, v in pk.items() if not k.startswith("_")}))
    for s in slim["series"].values():
        s["tail"] = s["tail"][-30:]
    req = {"role": "hist_sim_adv_dac", "spec_version": ADV_VERSION, "prompt_version": PROMPT_VERSION,
           "prompt": HOST_PROMPT_V2, "standing_rules_ref": STANDING_RULES_NAME,
           "packet": slim, "rule_draft": draft, "attempt": 1, "previous_errors": []}
    try:
        out = provider.complete(req)
    except ProviderError:
        return None
    o = out.get("output")
    if isinstance(o, str):
        try:
            o = json.loads(o)
        except ValueError:
            return None
    if not isinstance(o, dict) or not isinstance(o.get("targets"), dict):
        return None
    # D-141: a schema-failing roles block no longer throws the host's targets away (that wasted a paid-for
    # answer and silently relabelled the day as rule brain). The targets stand; the day is DEGRADED with the reason.
    roles_status, host_roles = "roles_missing", None
    if o.get("roles") is not None:
        from agent.debate.contracts import SchemaError, validate_lived_roles
        try:
            host_roles = validate_lived_roles(o["roles"])
            roles_status = "ok"
        except SchemaError as exc:
            roles_status = "roles_schema_failed:" + str(exc)[:160]
    known = set(pk.get("evidence_ids") or [])
    cited, bad = [], []
    res = json.loads(json.dumps(draft))
    for s, t in o["targets"].items():
        if s not in res["targets"] or not isinstance(t, dict):
            continue
        tgt = res["targets"][s]
        try:
            p = float(t["m0_after"])
        except (KeyError, TypeError, ValueError):
            continue
        if not 0.0 < p < 1.0:
            continue
        tgt["m0_after_rule"] = tgt["m0_after"]
        tgt["weight_rule"] = tgt["weight"]  # D-143: the rule draft stays scoreable as a counterfactual
        tgt["m0_after"] = p
        if "weight" in t:
            tgt["weight"] = max(-0.03, min(0.03, float(t["weight"])))
        for r, v in (t.get("roles") or {}).items():
            tgt["roles"][f"host_{r}"] = v
        if t.get("adv_attack"):
            tgt["adv_attack"] = f"{tgt['adv_attack']} | host: {t['adv_attack']}"
        for ev in t.get("evidence") or []:
            if isinstance(ev, str) and ev.strip():
                (cited if ev.strip() in known else bad).append(ev.strip())
    res["brain"] = "host"
    res["parametric_leakage_risk"] = True
    res["host_lesson"] = o.get("lesson")
    res["host_provenance"] = out.get("provenance")
    res["host_roles"] = host_roles
    res["roles_status"] = roles_status
    res["evidence_cited"] = sorted(set(cited))
    res["evidence_unknown"] = sorted(set(bad))
    return res


def _settle(corpus, as_of: datetime, st: dict) -> list[dict]:
    done = []
    lists = {"ust10y": (corpus.ust, corpus._ust_pubs), "eurusd": (corpus.fx, corpus._fx_pubs),
             "us_mkt": (corpus.mkt, corpus._mkt_pubs)}
    for s, pend in list(st["pending"].items()):
        pts = visible_points(*lists[s], as_of)
        nxt = [p for p in pts if p.obs > pend["last_obs"]]
        if not nxt:
            continue
        pt = nxt[0]
        if s == "us_mkt":
            move, ret = pt.value, pt.value
        else:
            move = pt.value - pend["last"]
            # ust10y: weight>0 means "yield up" = short duration, earns +DUR*dy(pp)/100
            ret = DUR * move / 100.0 if s == "ust10y" else pt.value / pend["last"] - 1.0
        del st["pending"][s]
        if move == 0:
            done.append({"series": s, "status": "flat_unscored", "obs": pt.obs, "made_day": pend["day"]})
            continue
        up = 1.0 if move > 0 else 0.0
        pnl = pend["weight"] * ret
        st["nav"] *= 1.0 + pnl
        st["peak"] = max(st["peak"], st["nav"])
        b_pre, b_post = (pend["pre"] - up) ** 2, (pend["post"] - up) ** 2
        a = st["agg"]
        a["scored"][s] = a["scored"].get(s, 0) + 1
        a["brier_pre"][s] = a["brier_pre"].get(s, 0.0) + b_pre
        a["brier_post"][s] = a["brier_post"].get(s, 0.0) + b_post
        worst, worst_err = None, 0.0
        for r, p in pend["roles"].items():
            key = f"{s}:{r}"
            lr = -math.log(p if up else 1.0 - p)
            st["loss"][key] = 0.995 * st["loss"].get(key, 0.0) + lr
            raw = pend.get("raw", {}).get(r, p)  # ADV judges the role's own call, not its shrunk version
            if r != "BASE" and abs(raw - 0.5) > 1e-9:
                hit = (raw > 0.5) == bool(up)
                rec = st["stats"].setdefault(key, {"n": 0, "hits": 0, "recent": []})
                rec["n"] += 1
                rec["hits"] += int(hit)
                rec["recent"] = (rec["recent"] + [int(hit)])[-50:]
                err = abs(raw - up)
                if not hit and err > worst_err:
                    worst, worst_err = r, err
        if b_post > b_pre + 1e-12:
            a["hurt"] += 1
            note = (f"inference broke at {worst or "JUI-weighting"}: post {pend['post']:.3f} vs pre {pend['pre']:.3f}, "
                    f"outcome {'up' if up else 'down'} ({pend['why'].get(worst or 'BASE', '')})")
        else:
            a["helped"] += 1
            note = f"debate beat base: post {pend['post']:.3f} vs pre {pend['pre']:.3f}, outcome {'up' if up else 'down'}"
        rec = {"series": s, "status": "scored", "obs": pt.obs, "made_day": pend["day"], "up": bool(up),
               "move": move, "brier_pre": b_pre, "brier_post": b_post, "pnl_frac": pnl,
               "reveal_at": _iso(pt.pub), "broken_inference_note": note, "brain": pend["brain"]}
        # D-143: counterfactual backtest on the same made-day fields and the same revealed outcome. Additive; a
        # failure here never blocks settlement (the day is still scored, the block is just absent).
        try:
            # D-144: ACTUAL_RECAL / BASE_M0_RECAL use the per-series PIT recalibration maps in agg["recal"]
            bt = _bt.score_pending(pend, bool(up), ret, recal=a.setdefault("recal", {}), series=s,
                                   settle_day=as_of.date().isoformat())
            _bt.accumulate(a.setdefault("backtest", {}), s, bt)
            rec["backtest"] = bt
        except Exception as exc:  # noqa: BLE001
            rec["backtest_error"] = f"{type(exc).__name__}: {exc}"[:160]
        done.append(rec)
    # Hedge weights from decayed log-loss (scored outcomes only)
    for s in ("ust10y", "eurusd", "us_mkt"):
        ls = {r: st["loss"].get(f"{s}:{r}") for r in ROLES}
        known = {r: v for r, v in ls.items() if v is not None}
        if known:
            m = min(known.values())
            for r, v in known.items():
                st["weights"][f"{s}:{r}"] = math.exp(-2.0 * (v - m))
    return done


def _lesson_text(day: str, settled: list[dict], deb: dict) -> str:
    parts = []
    for x in settled:
        if x["status"] == "scored":
            parts.append(f"{x['series']}: {x['broken_inference_note']}")
    for x in settled:
        if x["status"] == "scored" and x.get("backtest"):
            parts.append(_bt.lesson_note(x["series"], x["backtest"]))
    for s, t in deb["targets"].items():
        if t["adv_attack"] != "no attack sustained":
            parts.append(f"ADV on {s}: {t['adv_attack'].split(';')[0]}")
            break
    return f"{day} | " + (" || ".join(parts) if parts else "no outcome revealed today; positions carried")


def _consolidated(st: dict, month: str) -> dict:
    a = st["agg"]
    cal = {}
    for s, n in a["scored"].items():
        cal[s] = {"n": n, "brier_pre": a["brier_pre"][s] / n, "brier_post": a["brier_post"][s] / n}
    roles = {}
    for k, v in st["stats"].items():
        if v["n"]:
            roles[k] = {"n": v["n"], "hit": round(v["hits"] / v["n"], 4),
                        "last50": round(sum(v["recent"]) / len(v["recent"]), 3) if v["recent"] else None,
                        "hedge_w": round(st["weights"].get(k, 1.0), 4)}
    best = sorted(((v["hit"], k) for k, v in roles.items() if v["n"] >= 100), reverse=True)
    txt = []
    for s, c in cal.items():
        d = c["brier_pre"] - c["brier_post"]
        txt.append(f"{s}: debate {'improves' if d > 0 else 'does not improve'} on base by {d:+.5f} Brier (n={c['n']})")
    if best:
        txt.append(f"most reliable role so far {best[0][1]} hit {best[0][0]:.3f}; weakest {best[-1][1]} hit {best[-1][0]:.3f}")
    rec = {"record_type": "consolidated", "day": st["last_day"], "month": month, "calibration": cal,
           "roles": roles, "nav": st["nav"], "lesson": " | ".join(txt) or "too few scored outcomes",
           "parametric_leakage_risk": False, "brain": "orchestrator_stats"}
    if a.get("backtest"):  # D-143: cumulative counterfactual table (outcomes settled since backtest was enabled)
        rec["backtest"] = _bt.summarize(a["backtest"])
        rec["backtest_version"] = _bt.BT_VERSION
    return rec


def _levers_headline(root: Path) -> dict | None:
    """D-146: per-question BSS headline from the offline backtest/brier_levers.json (never one pooled Brier)."""
    try:
        doc = json.loads((root / "backtest" / "brier_levers.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    q = {k: {"bss": v.get("bss"), "verdict": v.get("verdict"), "n": v.get("n")}
         for k, v in (doc.get("questions") or {}).items() if v.get("n")}
    promo = sorted(f"{s}:{k}" for s, c in (doc.get("combiners") or {}).items()
                   for k, v in (c.get("levers") or {}).items() if v.get("promotable"))
    # D-148: portfolio BSS (each question once), never one row-pooled Brier
    return {"through": doc.get("through"), "questions_bss": q, "promotable_combiners": promo,
            "portfolio_bss": doc.get("portfolio")}


def _progress(path: Path, st: dict, phase: str, total: int, t0: float, done0: int, target: date, extra=None):
    a = st["agg"]
    ran = a["days_done"] - done0
    wall = time.monotonic() - t0
    spd = wall / ran if ran else None
    doc = {"schema": "historical_sim_advanced_progress/1", "version": ADV_VERSION, "phase": phase,
           "pid": os.getpid(), "start_date": ADV_START.isoformat(), "target_date": target.isoformat(),
           "cadence": "daily_weekdays_force_advance", "days_total": total, "days_done": a["days_done"],
           "last_day": st["last_day"], "seconds_per_day_this_run": spd,
           "eta_seconds": None if spd is None else spd * max(0, total - a["days_done"]),
           "nav_paper": st["nav"], "drawdown": st["nav"] / st["peak"] - 1.0,
           "scored": a["scored"], "debate_helped": a["helped"], "debate_hurt": a["hurt"],
           "brier_pre_mean": {s: a["brier_pre"][s] / n for s, n in a["scored"].items()},
           "brier_post_mean": {s: a["brier_post"][s] / n for s, n in a["scored"].items()},
           "brain_days": a["brain"], "parametric_leakage_risk_days": a["leak_flags"],
           "data_channels": {"ust10y": "US Treasury par 10y daily from 1990", "eurusd": "ECB ref from 1999",
                             "us_mkt": "JKP US market monthly", "cpi": "BLS CPI-U NSA monthly",
                             "context_v2": "D-141 from the first day after 2005-08-31: Treasury 3m/2y/30y curve, "
                                           "ECB USDJPY/GBPUSD/USDCHF crosses, NY Fed EFFR + FOMC target (2000-07+), "
                                           "CFTC TFF positioning (2006-06+), GDELT when loaded"},
           "packet_version": PACKET_VERSION, "prompt_version": PROMPT_VERSION, "fan_in": a.get("fan_in", {}),
           "backtest": (_bt.summarize(a["backtest"]).get("ALL") if a.get("backtest") else None),
           "brier_levers": _levers_headline(path.parent),
           "gaps": ["GDELT corpus not on disk (news channel ABSENT; wiring present)",
                    "no single-stock/daily equity bars before IEX",
                    "no LLM provider on box: rule_dac_v1 brain unless a host answers the file queue",
                    "OUT in the lived window: " + ", ".join(OUT_OF_SCOPE)],
           "mid_run_usable": True, "updated_utc": _now()}
    if extra:
        doc.update(extra)
    _atomic(path, doc)


def run(target: date, max_days: int = 0, host_queue: str | None = None, host_wait: float = 0.0,
        follow: bool = False, out_dir: str | Path | None = None, host_hold_max: float = 0.0) -> dict:
    global OUT
    if out_dir is not None:
        OUT = Path(out_dir)
    # D-129 / D-134: the local host-queue lived path honours the same pause gate as the PR #3
    # file-queue runner (advanced_batch.run_advanced). The status file is read, never written.
    from .control import assert_resume_allowed, assert_single_writer
    assert_resume_allowed(OUT / "control" / "status.json")
    assert_single_writer(OUT, "host_queue")
    OUT.mkdir(parents=True, exist_ok=True)
    sp, dp, lp, pp = OUT / "state.json", OUT / "decisions.jsonl", OUT / "lessons.jsonl", OUT / "progress_advanced.json"
    st = json.loads(sp.read_text()) if sp.exists() else fresh_state()
    _truncate_after(dp, st["last_day"])
    _truncate_after(lp, st["last_day"])
    if "recal" not in st["agg"] and st["last_day"]:
        # D-144: rebuild the PIT recalibration maps from the scored outcomes already checkpointed (read-only)
        try:
            st["agg"]["recal"] = _bt.recal_seed(OUT, st["last_day"])
        except Exception:  # noqa: BLE001 - maps start empty; the RECAL rows stay identity until n >= 30
            st["agg"]["recal"] = {}
    provider = None
    if host_queue:
        from agent.agents.providers import HostSessionProvider
        provider = HostSessionProvider(Path(host_queue), wait_seconds=host_wait, poll=0.5,
                                       hold_max_seconds=host_hold_max)
        write_standing_rules(Path(host_queue))
    corpus = load_corpus()
    while True:
        days = list(weekdays(ADV_START, target))
        total = len(days)
        t0, done0, ran = time.monotonic(), st["agg"]["days_done"], 0
        prev = as_of_dt(date.fromisoformat(st["last_day"])) if st["last_day"] else None
        for d in days:
            if st["last_day"] and d.isoformat() <= st["last_day"]:
                continue
            if max_days and ran >= max_days:
                break
            as_of = as_of_dt(d)
            if as_of > datetime.now(timezone.utc):
                break
            if prev is not None and as_of <= prev:
                raise LeakageError("clock stalled")
            settled = _settle(corpus, as_of, st)
            pk = build_packet(corpus, as_of, st, prev_as_of=prev)
            deb = rule_debate(pk, st["stats"], st["weights"])
            if provider is not None:
                # D-143: the host sees its own cumulative counterfactual table (outcomes revealed by this as-of only)
                btb = _bt.packet_block(st["agg"].get("backtest") or {}, st["last_day"])
                if btb:
                    pk["backtest_so_far"] = btb
                    pk["evidence_ids"] = list(pk.get("evidence_ids") or []) + [btb["id"]]
                # D-144: PIT base rate per series (standing rule: no second channel -> base rate, not 0.5)
                clb = _bt.climatology_block(st["agg"].get("recal"), st["last_day"])
                if clb:
                    pk["climatology"] = clb
                    pk["evidence_ids"] = list(pk.get("evidence_ids") or []) + [clb["id"]]
                # D-146: model-only question forecasts (vol / band / FOMC / CPI) with their PIT BSS so far
                try:
                    lvb = _bl.packet_block(CACHE, d.isoformat())
                except Exception:  # never block a lived day on the context block
                    lvb = None
                if lvb:
                    pk["model_questions"] = lvb
                    pk["evidence_ids"] = list(pk.get("evidence_ids") or []) + [lvb["id"]]
                # D-150: optional RF/XGB channel evidence on this as-of (pretrained Kronos never attached)
                try:
                    from agent.evaluation import ml_channels as _ml
                    ch = _ml.hist_sim_channel_block(CACHE, d.isoformat())
                    if ch:
                        _ml.attach_to_host_packet(pk, ch)
                except Exception:
                    pass
            if provider is not None and deb["targets"]:
                deb = _host_debate(pk, deb, provider) or deb
            for s, t in deb["targets"].items():
                if not t["scoreable"]:
                    continue
                ser = pk["series"][s]
                st["pending"][s] = {"day": d.isoformat(), "last_obs": ser["last_obs"], "last": ser["last"],
                                    "pre": t["m0_before"], "post": t["m0_after"], "weight": t["weight"],
                                    "roles": {r: v["p_after_adv"] for r, v in t["roles"].items() if r in ROLES},
                                    "raw": {r: v["p"] for r, v in t["roles"].items() if r in ROLES},
                                    "why": {r: v["why"] for r, v in t["roles"].items() if r in ROLES},
                                    "brain": deb["brain"],
                                    # D-143 counterfactual inputs, frozen at the made-day
                                    "dd": pk.get("drawdown", 0.0),
                                    "rule_post": t.get("m0_after_rule", t["m0_after"]),
                                    "rule_weight": t.get("weight_rule", t["weight"]),
                                    "host": {r: v.get("p") for r, v in t["roles"].items()
                                             if r in ("host_QNT", "host_MAC") and isinstance(v, dict)}}
            if pk["_mkt_last_obs"]:
                st["mkt_last_obs"] = pk["_mkt_last_obs"]
            a = st["agg"]
            fi = fan_in(deb["brain"], provider is not None, deb.get("roles_status"), deb.get("evidence_unknown") or [],
                        has_targets=bool(deb["targets"]))
            fic = a.setdefault("fan_in", {})
            fic[fi["status"]] = fic.get(fi["status"], 0) + 1
            a["brain"][deb["brain"]] = a["brain"].get(deb["brain"], 0) + 1
            a["leak_flags"] += int(deb["parametric_leakage_risk"])
            day = d.isoformat()
            _append(dp, {"record_type": "decision", "day": day, "as_of": pk["as_of"], "brain": deb["brain"],
                         "targets": {s: {k: t[k] for k in ("m0_before", "m0_after", "weight", "scoreable")}
                                     for s, t in deb["targets"].items()},
                         "nav": st["nav"], "parametric_leakage_risk": deb["parametric_leakage_risk"],
                         "packet_version": pk.get("packet_version", 1), "fan_in": fi["status"]})
            lesson = _lesson_text(day, settled, deb)
            if deb.get("host_lesson"):
                lesson += f" || host: {deb['host_lesson']}"
            if fi["status"] == "DEGRADED":
                lesson += " || DEGRADED: " + "; ".join(fi["reasons"])
            _append(lp, {"record_type": "day", "day": day, "as_of": pk["as_of"], "brain": deb["brain"],
                         "roles": {s: t["roles"] for s, t in deb["targets"].items()},
                         "jui": {s: t["jui"] for s, t in deb["targets"].items()},
                         "m0_before": {s: t["m0_before"] for s, t in deb["targets"].items()},
                         "m0_after": {s: t["m0_after"] for s, t in deb["targets"].items()},
                         "rsk_weight": {s: t["weight"] for s, t in deb["targets"].items()},
                         "settled": settled, "lesson": lesson, "gaps": pk["gaps"],
                         "parametric_leakage_risk": deb["parametric_leakage_risk"],
                         "packet_version": pk.get("packet_version", 1),
                         "prompt_version": PROMPT_VERSION if provider is not None else None,
                         "fan_in": fi, "coverage": pk.get("coverage"),
                         "events_today": [e["id"] for e in pk.get("events_today") or []],
                         "host_roles": deb.get("host_roles"),
                         "evidence_cited": deb.get("evidence_cited") or [],
                         "evidence_unknown": deb.get("evidence_unknown") or []})
            st["last_day"] = day
            a["days_done"] += 1
            month = day[:7]
            if st["month"] and month != st["month"]:
                _append(lp, _consolidated(st, st["month"]))
            st["month"] = month
            _atomic(sp, st)
            prev, ran = as_of, ran + 1
            if ran % 25 == 0:
                _progress(pp, st, "running", total, t0, done0, target)
        finished = st["last_day"] is not None and st["last_day"] >= days[-1].isoformat()
        if not follow or (max_days and ran >= max_days):
            _progress(pp, st, "done" if finished else "paused", total, t0, done0, target)
            return json.loads(pp.read_text())
        _progress(pp, st, "following_live", total, t0, done0, target,
                  {"follow_note": "history complete; re-preparing free data every 6h and advancing day by day"})
        time.sleep(6 * 3600)
        subprocess.run([sys.executable, "-m", "scripts.historical_sim", "prepare"], cwd=str(Path(__file__).resolve().parents[2]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
        corpus = load_corpus()
        target = datetime.now(timezone.utc).date()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hist-sim-advanced")
    ap.add_argument("--target", default=TARGET.isoformat())
    ap.add_argument("--max-days", type=int, default=0)
    ap.add_argument("--host-queue", default=None, help="HostSessionProvider dir; host answers responses/<id>.json")
    ap.add_argument("--host-wait", type=float, default=0.0)
    ap.add_argument("--host-hold-max", type=float, default=0.0,
                    help="D-152: max seconds to keep waiting while host_queue/requests/<id>.hold exists (key-day debate)")
    ap.add_argument("--follow", action="store_true", help="after history, keep advancing on live free data")
    ap.add_argument("--out-dir", default=None,
                    help="output dir for state/decisions/lessons/progress (default studies/historical_sim/advanced "
                         "or $HIST_SIM_ADV_OUT)")
    a = ap.parse_args(argv)
    print(json.dumps(run(date.fromisoformat(a.target), a.max_days, a.host_queue, a.host_wait, a.follow, a.out_dir,
                     a.host_hold_max),
                     indent=1))


if __name__ == "__main__":
    main()
