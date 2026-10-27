"""Accelerated weekly runner. Force-advances the as-of clock. Does not sleep on wall time."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from agent.agents.providers import NullProvider

from . import __version__
from .clock import (FULL_MODE_FROM, LISBON_DEADLINE, RULES_VERSION, START, STUDIES, TARGET,
                     as_of_dt, iter_weeks, week_count)
from .corpus import coverage_matrix
from .cycle import fresh_book, run_week
from .debate import DebateScheduler, attempt as debate_attempt
from .ledger import Ledger


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _write_progress(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc["updated_utc"] = _now()
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _base_progress(corpus, weeks_total: int) -> dict:
    return {
        "schema": "historical_sim_progress/1",
        "rules_version": RULES_VERSION,
        "code_version": __version__,
        "start_date": START.isoformat(),
        "target_date": TARGET.isoformat(),
        "why_start": (
            "Locked 27 Oct 2026: 1979-01-02 is the first US trading day after GDELT 1.0's nominal "
            "start (1979-01-01 was a US holiday). Prices and macro exist earlier (JKP US market from "
            "1926) but the brief requires news and geopolitics as well. GDELT rows are not treated as "
            "known on their SQL event date: publication is the calendar day after DATEADDED."
        ),
        "full_mode_from": FULL_MODE_FROM.isoformat(),
        "weeks_total": weeks_total,
        "weeks_completed": 0,
        "weeks_with_gdelt_visible": 0,
        "market_decisions": 0,
        "market_holds": 0,
        "market_abstain": 0,
        "market_scored": 0,
        "months_llm_completed": 0,
        "months_llm_attempted": 0,
        "llm_cadence": "monthly",
        "llm_switches": [],
        "mode": "reduced",
        "mode_switches": [],
        "checkpoint_2000_as_of": None,
        "shock_weeks": 0,
        "phase": "batch",
        "wall_started_utc": _now(),
        "eta_seconds": None,
        "on_track_weekly_path": None,
        "reachable_by_0730_lisbon_28_oct": None,
        "coverage_by_decade": coverage_matrix(corpus),
        "last_as_of": None,
        "nav": 1.0,
    }


def _reachability(progress: dict, started: float) -> dict:
    done = progress["weeks_completed"]
    total = progress["weeks_total"]
    elapsed = max(time.monotonic() - started, 1e-6)
    remaining = max(total - done, 0)
    eta = 0.0 if remaining == 0 else elapsed / max(done, 1) * remaining
    finish = datetime.now(timezone.utc).timestamp() + eta
    deadline = LISBON_DEADLINE.timestamp()
    weekly_ok = finish <= deadline or remaining == 0
    return {
        "eta_seconds_weekly_path": round(eta, 3),
        "weekly_deterministic_reaches_2026_10_27": bool(weekly_ok or remaining == 0),
        "full_gdelt_corpus_loaded": False,
        "llm_all_months": progress["months_llm_completed"] > 0 and progress["llm_cadence"] != "blocked_no_provider"
        and False,  # not claimed: a full monthly LLM pass is not this run unless a provider finishes it
        "llm_note": progress.get("llm_cadence"),
        "deadline_utc": LISBON_DEADLINE.isoformat().replace("+00:00", "Z"),
    }


def run_batch(corpus, ledger_path: Path, progress_path: Path | None = None, provider=None,
              max_weeks: int | None = None) -> dict:
    progress_path = Path(progress_path or (STUDIES / "progress.json"))
    ledger = Ledger(ledger_path)
    weeks = list(iter_weeks())
    if max_weeks:
        weeks = weeks[:max_weeks]
    existing = ledger.weeks()
    done_asof = {e["as_of"][:10] for e in existing}
    book = fresh_book()
    experience: list[dict] = []
    if existing:
        last = existing[-1]
        book["nav"] = last["nav"]
        book["peak"] = last["peak"]
        book["weight"] = last["market"].get("weight") or 0.0
        book["earns"] = last["market"].get("earns")
        book["p_up"] = last["market"].get("p_up")
        book["geo_pending"] = last.get("geo") if last.get("geo", {}).get("status") == "call" else None
        book["as_of"] = datetime.fromisoformat(last["as_of"].replace("Z", "+00:00"))
        for e in existing:
            experience.extend(e.get("settled") or [])
    if not any(e.get("record_type") == "run_open" for e in ledger.entries()):
        ledger.append({
            "record_type": "run_open",
            "rules_version": RULES_VERSION,
            "start": START.isoformat(),
            "target": TARGET.isoformat(),
            "full_mode_from": FULL_MODE_FROM.isoformat(),
            "market_rule": "M0: sign of trailing 12 published JKP US market excess months; exploratory half-Kelly cap 3%; "
                           "weight set when a new month prints and held until the next print; geo overlay halves weight "
                           "only if a published >=20-event week is above the trailing median",
            "gdelt_rule": "visible only when as-of >= DATEADDED + 1 calendar day 00:00 UTC; SQLDATE is not publication",
            "llm_rule": "monthly blind-p / one challenger / judge / M0, 60s budget; switch to quarterly + shock weeks "
                        "if the first 12 attempts have median latency > 60s; no provider => fail closed, no fabricated transcript",
            "not": "weight training",
        })
    progress = _base_progress(corpus, len(list(iter_weeks())))
    progress["weeks_completed"] = len(done_asof)
    scheduler = DebateScheduler()
    provider = provider if provider is not None else NullProvider()
    started = time.monotonic()
    prev_date = None
    prev_dt = book["as_of"]
    mode_prev = None
    n_this = 0
    for d in weeks:
        if d.isoformat() in done_asof:
            prev_date = d
            prev_dt = as_of_dt(d)
            continue
        as_of = as_of_dt(d)
        rec = run_week(corpus, as_of, book, experience, prev_dt)
        book["as_of"] = as_of
        kind = scheduler.due(d, prev_date, rec["shock"])
        if kind:
            debated = debate_attempt(rec, provider, budget_s=60.0)
            # The debate sees the week record's public fields, which were built from data <= as_of.
            scheduler.observe(debated["seconds"], debated["status"] == "ok")
            rec["llm"] = {k: debated[k] for k in ("status", "reason", "seconds", "parametric_leakage_risk", "over_budget")
                          if k in debated}
            rec["llm"]["slot"] = kind
            progress["months_llm_attempted"] += 1
            if debated["status"] == "ok":
                progress["months_llm_completed"] += 1
        elif scheduler.blocked:
            rec["llm"] = {"status": "skipped_blocked", "cadence": scheduler.cadence}
        rec["llm_cadence"] = scheduler.cadence
        ledger.append(rec)
        prev_dt = as_of
        prev_date = d
        n_this += 1
        progress["weeks_completed"] = len(done_asof) + n_this
        progress["last_as_of"] = rec["as_of"]
        progress["nav"] = rec["nav"]
        progress["mode"] = rec["mode"]
        if rec["gdelt_rows_visible"]:
            progress["weeks_with_gdelt_visible"] += 0  # recomputed at the end
        if rec["market"]["action"] == "set":
            progress["market_decisions"] += 1
        elif rec["market"]["action"] == "hold":
            progress["market_holds"] += 1
        else:
            progress["market_abstain"] += 1
        progress["market_scored"] += sum(1 for s in rec["settled"] if s.get("kind") == "market" and s.get("brier") is not None)
        if rec["shock"]:
            progress["shock_weeks"] += 1
        if mode_prev is None:
            mode_prev = rec["mode"]
        elif rec["mode"] != mode_prev:
            progress["mode_switches"].append({"as_of": rec["as_of"], "from": mode_prev, "to": rec["mode"]})
            mode_prev = rec["mode"]
        if progress["checkpoint_2000_as_of"] is None and d >= datetime(2000, 1, 1).date():
            progress["checkpoint_2000_as_of"] = d.isoformat()
        if n_this % 200 == 0 or d == weeks[-1]:
            reach = _reachability(progress, started)
            progress["eta_seconds"] = reach["eta_seconds_weekly_path"]
            progress["on_track_weekly_path"] = reach["weekly_deterministic_reaches_2026_10_27"]
            progress["reachable_by_0730_lisbon_28_oct"] = reach
            progress["llm_cadence"] = scheduler.cadence
            progress["llm_switches"] = scheduler.switches
            _write_progress(progress_path, progress)
    # final tallies from the ledger weeks of this run are already in progress, but gdelt count
    # was not accumulated across resumes cleanly; recompute cheaply from the in-memory pass via ledger
    weeks_done = ledger.weeks()
    progress["weeks_completed"] = len({e["as_of"][:10] for e in weeks_done})
    progress["weeks_with_gdelt_visible"] = sum(1 for e in weeks_done if e.get("gdelt_rows_visible"))
    progress["market_decisions"] = sum(1 for e in weeks_done if e.get("market", {}).get("action") == "set")
    progress["market_holds"] = sum(1 for e in weeks_done if e.get("market", {}).get("action") == "hold")
    progress["market_abstain"] = sum(1 for e in weeks_done if e.get("market", {}).get("action") == "abstain")
    progress["market_scored"] = sum(1 for e in weeks_done for s in e.get("settled") or []
                                    if s.get("kind") == "market" and s.get("brier") is not None)
    progress["shock_weeks"] = sum(1 for e in weeks_done if e.get("shock"))
    progress["checkpoint_2000_as_of"] = next((e["as_of"][:10] for e in weeks_done if e["as_of"][:10] >= "2000-01-01"), None)
    switches = []
    prev_m = None
    for e in weeks_done:
        if prev_m is None:
            prev_m = e["mode"]
        elif e["mode"] != prev_m:
            switches.append({"as_of": e["as_of"], "from": prev_m, "to": e["mode"]})
            prev_m = e["mode"]
    progress["mode_switches"] = switches
    progress["phase"] = "done" if progress["weeks_completed"] >= week_count() else "partial"
    progress["llm_cadence"] = scheduler.cadence
    progress["llm_switches"] = scheduler.switches
    progress["months_llm_completed"] = scheduler.completed
    reach = _reachability(progress, started)
    progress["eta_seconds"] = reach["eta_seconds_weekly_path"]
    progress["on_track_weekly_path"] = True if progress["phase"] == "done" else reach["weekly_deterministic_reaches_2026_10_27"]
    progress["reachable_by_0730_lisbon_28_oct"] = {
        "weekly_deterministic": progress["phase"] == "done" or reach["weekly_deterministic_reaches_2026_10_27"],
        "full_gdelt_corpus": False,
        "llm_monthly_debates": scheduler.completed > 0 and not scheduler.blocked,
        "reason_if_not": None if not scheduler.blocked else "no LLM provider on this box; debates fail closed (no fabricated transcript). "
                         "GDELT corpus this run is the local 1979 sample only; later years are a gap, not a filled series.",
        "deadline_utc": LISBON_DEADLINE.isoformat().replace("+00:00", "Z"),
    }
    progress["wall_seconds"] = round(time.monotonic() - started, 3)
    if weeks_done:
        progress["last_as_of"] = weeks_done[-1]["as_of"]
        progress["nav"] = weeks_done[-1]["nav"]
        progress["mode"] = weeks_done[-1]["mode"]
    _write_progress(progress_path, progress)
    v = ledger.verify()
    if not v.ok:
        raise RuntimeError(f"ledger failed verification: {v.reason}")
    return progress
