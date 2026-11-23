"""Live model-only questions for the DAC (D-148): forecast, register before the label exists, settle, score.

The offline Brier levers (D-146 / D-148, `scripts/historical_sim/brier_levers.py`) showed resolution on event and
volatility questions (Fed hike / cut within 20 observations, 5-day realized variance) and none on 5d / 20d
direction. This module carries those questions into the live day so that their Brier is actually earned:

1. `live_block(as_of)` rebuilds the online learners on the free PIT corpus (`data-cache/historical_sim/agg`) and
   returns, per live question, the forecast made on the newest observation (label not yet known), its PIT
   climatology, `p_use` (= p_model only where the running verdict vs climatology is `better`, else the
   climatology), and the BSS so far. Packet key `model_questions`, evidence ids `mq:<question>:<made>`.
2. `register(base, block)` appends each forecast once to `debate/model_questions/ledger.jsonl` (append-only,
   sha256 over the canonical body), and only when the forecast's made-day is the newest observation of its source
   series in the corpus used, so the label cannot be known at registration.
3. `settle(base)` recomputes labels from the refreshed corpus and appends one settle row per matured forecast.
4. `scoreboard(base)` writes `debate/model_questions/scoreboard.json`: one BSS per question, and a portfolio BSS
   = 1 - sum_q Brier_q / sum_q Brier_ref_q (each question weighted once, never by its row count). The raw pooled
   Brier is shown beside it and labelled as not a skill measure: adding lopsided Fed questions (base rate ~5-10%)
   lowers a pooled Brier mechanically without any skill.

Never pooled with the DAC direction theses scored by JUI; those keep their own Brier and BSS vs the base rate.
Stdlib only; reads the git-ignored cache; writes only under `<base>/debate/model_questions/` (and the day's
`debate/<as_of>/23_model_questions.json` copy).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

VERSION = "mq-live-1"
SCHEMA = "dac_model_questions/1"
# question -> (source series in the corpus, horizon in observations, family)
LIVE_QUESTIONS = {
    "fed_cut_20d_pool": ("fed_target_hi", 20, "event"),
    "fed_hike_20d_pool": ("fed_target_hi", 20, "event"),
    "ust10y_vol_5d": ("ust10y", 5, "vol"),
    "eurusd_vol_5d": ("eurusd", 5, "vol"),
    "ust10y_dir_5d": ("ust10y", 5, "direction"),
    "eurusd_dir_5d": ("eurusd", 5, "direction"),
}
# D-153: further live questions on licence-checked free PIT data (scripts/historical_sim/d153_questions.py). Chosen
# from the offline full-corpus scores (each `better` vs climatology there, HAC |t| >= 2, n >= 30), plus the CPI
# surprise-sign question kept to measure its null. Live p_use still needs the running verdict `better`. Their gaps go
# to `gaps_d153` so a missing optional channel never downgrades the D-148 status.
D153_QUESTIONS = {
    "effr_move_5d": ("effr", 5, "event"),
    "cpi_mm_accel_cle": ("cle_days", 1, "event"),
    "cpicore_mm_accel_cle": ("cle_days", 1, "event"),
    "cpi_mm_above_nowcast": ("cle_days", 1, "event"),
    "ust2y_vol_5d": ("ust2y", 5, "vol"),
    "us2s10s_vol_5d": ("ust2y", 5, "vol"),
    "usdjpy_vol_5d": ("usdjpy", 5, "vol"),
}
# D-181 (plan D181-VOL20D-LIVE-2026-11-23, reports/D181_VOL20D_2026-11-23.md): 20-day realised-vol questions that
# passed every pre-registered gate on the dev window (RECENT 2020-01..2024-09 decisive: BSS vs clim > 0, block HAC
# t >= 2, Holm over all logged trials, verifier; FULL 2014-09.. BSS > 0) and the portfolio gate. Forecasts from
# agent.evaluation.vol20d_questions (production vol learner at H = 20); same Treasury / ECB sources and labels as
# vol_5d. ust10y / usdjpy / us2s10s_vol_20d failed (not added). Same p_use rule; gaps go to `gaps_d181`.
D181_QUESTIONS = {
    "eurusd_vol_20d": ("eurusd", 20, "vol"),
    "ust2y_vol_20d": ("ust2y", 20, "vol"),
}
# monthly questions: the forecast is re-issued on each nowcast day; staleness allows a long weekend + holiday
D153_MAX_STALE = {"cle_days": 7}
# fallback when the FOMC calendar is not on disk (the _pool variants need it)
FALLBACK = {"fed_cut_20d_pool": "fed_cut_20d", "fed_hike_20d_pool": "fed_hike_20d"}
MAX_STALE_DAYS = 7


def _cache() -> Path:
    env = os.environ.get("INVEST_AGENT_HIST_CACHE")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "data-cache" / "historical_sim"


def _bl():
    from scripts.historical_sim import brier_levers  # lazy: scripts/ is not imported by agent/ at load time
    return brier_levers


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _vol20d_series() -> tuple[str, ...]:
    from .vol20d_questions import question, SERIES
    return tuple(s for s in SERIES if question(s) in D181_QUESTIONS)


def question_forecasts(corpus: dict, open_tail: bool = False) -> dict:
    """brier_levers forecasts plus the D-181 vol_20d questions (a failure there never removes the others)."""
    qf = _bl().question_forecasts(corpus, open_tail=open_tail)
    try:
        from .vol20d_questions import forecasts
        qf.update(forecasts(corpus, open_tail=open_tail, series=_vol20d_series()))
    except Exception:  # noqa: BLE001 - optional block
        pass
    return qf


def _doc(name: str) -> str:
    if name in D181_QUESTIONS:
        from .vol20d_questions import DOC
        return DOC
    return _bl()._qdoc(name)


def live_block(as_of: str, cache: Path | None = None, corpus: dict | None = None) -> dict:
    """Forecasts for the live questions. Always returns a dict; `status` is ok, partial or unavailable."""
    bl = _bl()
    try:
        corpus = corpus if corpus is not None else bl.load_corpus(Path(cache or _cache()))
    except (OSError, ValueError, KeyError) as e:
        return {"id": "mq:live", "status": "unavailable", "reason": f"corpus: {type(e).__name__}: {e}"[:200],
                "as_of": as_of, "questions": {}}
    qf = question_forecasts(corpus, open_tail=True)
    hi = bl.prev_day(as_of)
    out, gaps, gaps153, gaps181 = {}, [], [], []
    for q, (series, h, fam) in (list(LIVE_QUESTIONS.items()) + list(D153_QUESTIONS.items())
                                + list(D181_QUESTIONS.items())):
        g = gaps if q in LIVE_QUESTIONS else (gaps153 if q in D153_QUESTIONS else gaps181)
        name = q if qf.get(q) else FALLBACK.get(q)
        fc = qf.get(name) if name else None
        if not fc or not corpus.get(series):
            g.append(f"{q}: no rows")
            continue
        if q == "us2s10s_vol_5d":  # spread needs both legs on the newest day
            last_obs = min(corpus["ust2y"][-1][0], corpus["ust10y"][-1][0])
        else:
            last_obs = corpus[series][-1][0]
        open_rows = [r for r in fc if r["y"] is None and r["made"] < as_of]
        if not open_rows:
            g.append(f"{q}: no open forecast before {as_of}")
            continue
        r = open_rows[-1]
        if r["made"] != last_obs:
            g.append(f"{q}: newest open row {r['made']} is not the newest {series} observation {last_obs}")
            continue
        if (date.fromisoformat(as_of) - date.fromisoformat(r["made"])).days > D153_MAX_STALE.get(series, MAX_STALE_DAYS):
            g.append(f"{q}: corpus stale (made {r['made']}, as_of {as_of}); refresh the cache")
            continue
        s = bl.score_rows(fc, bl.EVAL_FROM, hi)
        # promotion gate: running HAC verdict `better` (|t| >= 2, n >= 30) and BSS > 0; else PIT climatology
        use = s.get("verdict") == "better" and (s.get("bss") or 0) > 0 and s.get("n", 0) >= bl.MIN_N
        out[q] = {"evidence_id": f"mq:{q}:{r['made']}", "learner": name, "family": fam, "source_series": series,
                  "horizon_obs": h, "made": r["made"], "p_model": round(r["p"], 4),
                  "pit_climatology": round(r["clim"], 4), "p_use": round(r["p"] if use else r["clim"], 4),
                  "verdict_vs_climatology": s.get("verdict"), "bss_so_far": s.get("bss"), "t_hac": s.get("t_hac"),
                  "n_scored": s.get("n", 0), "doc": _doc(name)}
    channels = None
    from .ml_channels import enabled_backends, live_channels
    enabled = enabled_backends(context="live")
    pre = precomputed_channels(as_of, out)
    if pre is not None:
        channels = pre  # D-155: trained overnight by scripts/ml_nightly.py; same made-days as today's questions
        enabled = []
    if enabled:
        try:
            channels = live_channels(corpus, as_of, enabled, context="live", use_walk_cache=True)
        except Exception as e:  # optional models must never remove the existing six questions
            channels = {"questions": {}, "gaps": [f"{type(e).__name__}: {e}"[:200]]}
    return {"id": "mq:live", "schema": SCHEMA, "version": VERSION, "learner_version": bl.BL_VERSION,
            "status": "ok" if out and not gaps else ("partial" if out else "unavailable"), "as_of": as_of,
            "questions": out, "gaps": gaps, "gaps_d153": gaps153, "gaps_d181": gaps181, "channels": channels,
            "rule": "Model-only probabilities on free PIT data (no host tokens). p_use = p_model only where the "
                    "running verdict vs PIT climatology is `better`; direction questions stay at climatology while "
                    "their verdict is not `better`. Cite mq:<question>:<made>. Each question is scored by its own "
                    "BSS; never pooled with the DAC direction theses."}


def _ledger(base: Path) -> Path:
    return Path(base) / "debate" / "model_questions" / "ledger.jsonl"


def read_ledger(base: Path) -> list[dict]:
    p = _ledger(base)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _append(base: Path, rows: list[dict]) -> None:
    if not rows:
        return
    p = _ledger(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")


def precomputed_dir() -> Path:
    env = os.environ.get("INVEST_AGENT_ML_PRECOMPUTED")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "data-cache" / "ml_channels"


def precomputed_channels(as_of: str, questions: dict) -> dict | None:
    """D-155: the 07:30 run took 50 min on 9 Nov, ~9.5 min per RF/XGB pass (measured 9 Nov 10:29-10:38 Lisbon).
    The nightly job writes data-cache/ml_channels/<as_of>.json; it is used only when every candidate's `made`
    equals the made-day of the same question in today's block (no stale or newer-than-cutoff forecast slips in)."""
    p = precomputed_dir() / f"{as_of}.json"
    if not p.exists():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    ch = doc.get("channels") or {}
    for q, cands in (ch.get("questions") or {}).items():
        made = (questions.get(q) or {}).get("made")
        for c in (cands or {}).values():
            cm = c.get("made") or str(c.get("evidence_id", "")).rsplit(":", 1)[-1]
            if made is None or cm != made:
                return None
    ch = dict(ch)
    ch["precomputed"] = {"file": str(p), "generated_utc": doc.get("generated_utc")}
    return ch


def register(base: Path, block: dict, *, write_day_copy: bool = True) -> dict:
    """Append each forecast once (idempotent on fid). Returns counts."""
    have = {r["fid"] for r in read_ledger(base) if r.get("kind") == "forecast"}
    new = []
    entries = [(q, v, None) for q, v in (block.get("questions") or {}).items()]
    for q, candidates in ((block.get("channels") or {}).get("questions") or {}).items():
        entries.extend((q, v, name) for name, v in candidates.items())
    for q, v, channel in entries:
        fid = f"{q}:{channel + ':' if channel else ''}{v['made']}"
        if fid in have:
            continue
        body = {"kind": "forecast", "fid": fid, "question": q, "learner": v["learner"], "family": v["family"],
                "source_series": v["source_series"], "horizon_obs": v["horizon_obs"], "made": v["made"],
                "p_model": v["p_model"], "p_clim": v["pit_climatology"], "p_use": v["p_use"],
                "verdict_at_registration": v["verdict_vs_climatology"], "bss_so_far": v["bss_so_far"],
                "as_of": block.get("as_of"), "registered_utc": _now(), "version": VERSION,
                "learner_version": block.get("learner_version")}
        if channel:
            body.update(channel=channel, channel_version=v.get("version"),
                        promoted=v.get("promoted", False), p_raw=v.get("p_raw"), provenance=v.get("provenance"),
                        calibration=v.get("calibration"), evaluation=v.get("evaluation"),
                        train_through=v.get("train_through"), cal_through=v.get("cal_through"))
        body["sha256"] = _sha(body)
        new.append(body)
    _append(base, new)
    if write_day_copy and block.get("as_of") and entries:
        d = Path(base) / "debate" / block["as_of"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "23_model_questions.json").write_text(json.dumps(block, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"registered": len(new), "already": len(entries) - len(new)}


def settle(base: Path, cache: Path | None = None, corpus: dict | None = None) -> dict:
    """Append a settle row for each registered forecast whose label is now known."""
    rows = read_ledger(base)
    settled = {r["fid"] for r in rows if r.get("kind") == "settle"}
    todo = [r for r in rows if r.get("kind") == "forecast" and r["fid"] not in settled]
    if not todo:
        return {"settled": 0, "open": 0}
    bl = _bl()
    corpus = corpus if corpus is not None else bl.load_corpus(Path(cache or _cache()))
    qf = question_forecasts(corpus)
    idx = {k: {r["made"]: r for r in fc if r["y"] is not None} for k, fc in qf.items()}
    new = []
    for f in todo:
        lab = idx.get(f["learner"], {}).get(f["made"])
        if lab is None and D153_QUESTIONS.get(f["question"], ("",))[0] == "cle_days":
            # monthly questions are re-issued on each nowcast day; the label is the first release after `made`
            rows = sorted(idx.get(f["learner"], {}).values(), key=lambda r: r["made"])
            lab = next((r for r in rows if r["made"] >= f["made"] and r["settle"] > f["made"]), None)
        if lab is None:
            continue
        y = int(lab["y"])
        body = {"kind": "settle", "fid": f["fid"], "question": f["question"], "family": f["family"], "y": y,
                "settle_obs": lab["settle"], "brier_use": round((f["p_use"] - y) ** 2, 6),
                "brier_model": round((f["p_model"] - y) ** 2, 6), "brier_clim": round((f["p_clim"] - y) ** 2, 6),
                "brier_half": round((0.5 - y) ** 2, 6),
                "pit_ok": f["registered_utc"][:10] <= lab["settle"], "settled_utc": _now(), "version": VERSION}
        if f.get("channel"):
            body["channel"] = f["channel"]
            body["promoted_at_registration"] = f.get("promoted", False)
        body["sha256"] = _sha(body)
        new.append(body)
    _append(base, new)
    return {"settled": len(new), "open": len(todo) - len(new)}


def portfolio(per_q: dict, key: str = "brier", ref: str = "brier_ref") -> dict:
    """per_q: question -> {n, <key>, <ref>} (mean Brier per question). Each question weighs once."""
    qs = [q for q, v in per_q.items() if v.get("n") and v.get(ref)]
    if not qs:
        return {"n_questions": 0}
    sb = sum(per_q[q][key] for q in qs)
    sr = sum(per_q[q][ref] for q in qs)
    bss = [1 - per_q[q][key] / per_q[q][ref] for q in qs]
    return {"n_questions": len(qs), "portfolio_bss": round(1 - sb / sr, 4) if sr else None,
            "mean_bss_equal_weight": round(sum(bss) / len(bss), 4),
            "mean_brier_per_question": round(sb / len(qs), 5), "mean_brier_ref_per_question": round(sr / len(qs), 5),
            "rule": "portfolio BSS = 1 - sum_q Brier_q / sum_q Brier_ref_q, each question once (not row-weighted)"}


def scoreboard(base: Path, write: bool = True) -> dict:
    rows = read_ledger(base)
    fc = {r["fid"]: r for r in rows if r.get("kind") == "forecast"}
    st = [r for r in rows if r.get("kind") == "settle" and r.get("pit_ok", True)]
    per: dict = {}
    for s in st:
        a = per.setdefault((s["question"], s.get("channel")), {"n": 0, "use": 0.0, "model": 0.0, "clim": 0.0, "half": 0.0, "y": 0,
                                           "family": s["family"]})
        a["n"] += 1
        a["use"] += s["brier_use"]
        a["model"] += s["brier_model"]
        a["clim"] += s["brier_clim"]
        a["half"] += s["brier_half"]
        a["y"] += s["y"]
    q_out, channel_out = {}, {}
    for (q, channel), a in per.items():
        n = a["n"]
        result = {"n": n, "family": a["family"], "base_rate": round(a["y"] / n, 4),
                    "brier": round(a["use"] / n, 5), "brier_ref": round(a["clim"] / n, 5),
                    "brier_model": round(a["model"] / n, 5), "brier_half": round(a["half"] / n, 5),
                    "bss": round(1 - a["use"] / a["clim"], 4) if a["clim"] else None,
                    "bss_vs_half": round(1 - a["use"] / a["half"], 4) if a["half"] else None}
        if channel:
            result["bss_model"] = 1 - a["model"] / a["clim"] if a["clim"] else None
            channel_out.setdefault(q, {})[channel] = result
        else:
            q_out[q] = result
    pooled_n = sum(v["n"] for v in q_out.values())
    doc = {"schema": SCHEMA + "/scoreboard", "version": VERSION, "generated_utc": _now(),
           "registered": len(fc), "settled": len(st), "open": len(fc) - len(st), "questions": q_out,
           "channels": channel_out,
           "channels_note": "Per-question/per-channel live scores; excluded from portfolio and never pooled. "
                            "bss scores gated p_use; bss_model scores the calibrated candidate.",
           "portfolio": portfolio(q_out),
           "portfolio_by_family": {f: portfolio({q: v for q, v in q_out.items() if v["family"] == f})
                                   for f in sorted({v["family"] for v in q_out.values()})},
           "pooled_raw_brier": (round(sum(v["brier"] * v["n"] for v in q_out.values()) / pooled_n, 5)
                                if pooled_n else None),
           "pooled_raw_brier_note": "row-weighted mean over unlike questions; NOT a skill measure (a lopsided Fed "
                                    "question lowers it without skill). Read portfolio_bss and the per-question BSS."}
    if write:
        p = Path(base) / "debate" / "model_questions" / "scoreboard.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def refresh_cache(cache: Path | None = None) -> dict:
    """Network: Treasury par curve, ECB EUR/USD history, and the D-141 PIT channels (NY Fed target, curve)."""
    from scripts.historical_sim import prepare as P
    cache = Path(cache or _cache())
    rep = {}
    for name, fn in (("treasury", P.fetch_treasury), ("ecb", lambda c: P.fetch_ecb(c, force=True))):
        try:
            rep[name] = fn(cache)
        except Exception as e:  # report, keep the previous file
            rep[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    rep["pit_ext"] = P.ensure_pit_ext(cache, max_age_hours=6.0)
    try:  # D-153: Cleveland Fed nowcast vintages, GDPNow, SEC Form 4 breadth (best effort)
        from scripts.historical_sim.prepare_d153 import ensure_d153
        rep["d153"] = ensure_d153(cache, max_age_hours=6.0)
    except Exception as e:
        rep["d153"] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    return rep


def run_day(base: Path, as_of: str, cache: Path | None = None) -> dict:
    """Pipeline hook: block -> register -> settle -> scoreboard. Never raises."""
    try:
        bl = _bl()
        corpus = bl.load_corpus(Path(cache or _cache()))
        block = live_block(as_of, corpus=corpus)
        reg = register(base, block)
        stl = settle(base, corpus=corpus)
        sb = scoreboard(base)
        return {"block": block, "register": reg, "settle": stl, "portfolio": sb.get("portfolio")}
    except Exception as e:
        return {"block": {"id": "mq:live", "status": "unavailable", "as_of": as_of, "questions": {},
                          "reason": f"{type(e).__name__}: {e}"[:200]}, "error": True}


def offline_portfolio(levers_doc: dict, members: tuple[str, ...] = tuple(LIVE_QUESTIONS)) -> dict:
    """Estimate of the live portfolio BSS from an offline brier_levers.json: p_use = model where the question's
    verdict is `better`, else climatology (BSS 0)."""
    q = (levers_doc or {}).get("questions") or {}
    per = {}
    for k in members:
        r = q.get(k) or q.get(FALLBACK.get(k, ""))
        if not r or not r.get("n"):
            continue
        b = r["brier"] if r.get("verdict") == "better" else r["brier_ref"]
        per[k] = {"n": r["n"], "brier": b, "brier_ref": r["brier_ref"]}
    return {**portfolio(per), "members": sorted(per)}


def main(argv=None) -> int:
    import argparse
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    ap = argparse.ArgumentParser(description="Live DAC model-only questions (D-148)")
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--refresh", action="store_true", help="refresh the free PIT cache first (network)")
    ap.add_argument("--dry-run", action="store_true", help="print the block only; write nothing")
    a = ap.parse_args(argv)
    as_of = a.as_of or (datetime.now(timezone.utc) + timedelta(hours=0)).date().isoformat()
    rep = {}
    if a.refresh:
        rep["refresh"] = refresh_cache()
    if a.dry_run:
        rep["block"] = live_block(as_of)
    else:
        rep.update(run_day(Path(a.base_dir), as_of))
    print(json.dumps(rep, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
