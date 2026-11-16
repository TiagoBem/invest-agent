"""Daily run orchestration with a run manifest and recovery.

Exit codes: 0 complete, 10 awaiting host-session responses (re-run the same command after answering the queue;
inputs and cutoff are pinned, so request ids are identical), 2 failed (report lint or exception), 11 another run for
the same date holds the lock (nothing done)."""
import json
import os
import resource
import time
import traceback
from pathlib import Path

from ..agents import orchestrator as O, specs as SP
from ..citations import lint
from ..common.config import REPO_ROOT
from ..common.hashchain import canonical_json, sha256_hex
from ..common.timeutil import iso_lisbon, now_utc
from ..learning.log import LearningLog
from ..learning.maturity import evaluate_due
from ..learning.memory import as_evidence, recall, remember
from ..registry import Registry, git_state
from ..debate.day_packet import write_day_packet
from . import bundle as B, forecasts as FC, health as H, inputs as I, outcomes as OC, report as R

QUESTION = ("Daily intelligence: describe today's official macro data and the SEC-based fundamental screen; state explicitly "
            "what cannot be concluded without validated prices, news and holdings.")


def _cpu():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


def _stage(m, name, status, **kw):
    t, c = time.perf_counter(), _cpu()
    t0, c0 = m.get("_mark", (t, c))
    m["_mark"] = (t, c)
    m["stages"].append({"stage": name, "status": status, "at_lisbon": iso_lisbon(now_utc()),
                        "wall_s": round(t - t0, 3), "cpu_s": round(c - c0, 3), **kw})


def _llm_counts(res) -> dict:
    out = {"requests_written": 0, "accepted": 0, "rejected": 0, "pending": 0, "provider_error": 0, "system_abstentions": 0,
           "answered_by": {}}
    for st in res.get("steps", []):
        if not st["attempts"]:
            out["system_abstentions"] += 1
        for a in st["attempts"]:
            out["requests_written"] += 1
            out[a["result"]] = out.get(a["result"], 0) + 1
            if a["result"] == "accepted":
                pv = a.get("provenance") or {}
                who = pv.get("produced_by") or pv.get("replayed_by") or pv.get("provider") or "unknown"
                out["answered_by"][who] = out["answered_by"].get(who, 0) + 1
    return out


def run_daily(base: Path, as_of: str, provider, queue_dir=None, n_universe=25, fetcher=None, refresh=False, parallel=True,
              cutoff=None, invocation_label: str | None = None, free_evidence: dict | None = None) -> tuple[int, dict]:
    """Locked, resumable wrapper. Every invocation is appended to manifest["invocations"] with wall/CPU time per step,
    peak RSS, network and LLM request counts; the top-level manifest describes the latest invocation."""
    import fcntl
    base = Path(base)
    rd = I.run_dir(base, as_of)
    rd.mkdir(parents=True, exist_ok=True)
    lock = open(rd / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return 11, {"status": "locked", "as_of": as_of, "stages": []}
    mp = rd / "manifest.json"
    history = json.loads(mp.read_text()).get("invocations", []) if mp.exists() else []
    t0, c0 = time.perf_counter(), _cpu()
    started = iso_lisbon(now_utc())
    # Shared with _run so an exception after bundle/packet still keeps cutoff, stages and free_evidence
    # (D-165). `code, m = _run(...)` does not assign when _run raises, which used to replace `m` with {}.
    m = {"schema": "daily_manifest/2", "run_id": f"daily-{as_of}", "as_of": as_of, "stages": [], "errors": []}
    try:
        code, m = _run(base, as_of, provider, queue_dir, n_universe, fetcher, refresh, parallel, cutoff, free_evidence,
                       progress=m)
        err = None
    except Exception as e:                       # record, never hide
        fr = traceback.extract_tb(e.__traceback__)[-1]
        code, err = 2, [f"{type(e).__name__}: {e}", f"at {Path(fr.filename).name}:{fr.lineno} in {fr.name}"]
        m.update(status="failed", errors=err)
    m.pop("_mark", None)
    inv = {"n": len(history) + 1, "label": invocation_label or os.environ.get("INVEST_AGENT_INVOCATION_LABEL"),
           "started_at_lisbon": started, "finished_at_lisbon": iso_lisbon(now_utc()), "exit_code": code,
           "status": m.get("status"), "wall_s": round(time.perf_counter() - t0, 3), "cpu_s": round(_cpu() - c0, 3),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
           "stages": m.get("stages", []), "llm": m.get("llm"), "network": m.get("network_this_invocation"),
           "errors": m.get("errors", [])}
    m["schema"] = "daily_manifest/2"
    m["invocations"] = history + [inv]
    m["resource_note"] = ("wall/CPU/peak RSS are measured by this process; token usage is NOT measurable from the box; "
                          "Grok Bot Usage % is readable only by Tiago in his account")
    mp.write_text(json.dumps(m, indent=2, sort_keys=True, default=str))
    # D-161: always leave report.md when the run did not finish the full render (exit 10 = waiting
    # on host answers; exit 2 = failed). A later complete run overwrites report.md.
    if code != 0:
        try:
            from .report_pending import write_if_missing
            write_if_missing(base, as_of)
        except Exception as e:  # pragma: no cover - last-resort stub so the file exists
            stub = rd / "report.md"
            if not stub.exists():
                stub.write_text(
                    f"# Relatório diário {as_of} (publicado com secções pendentes)\n\n"
                    f"Estado do pipeline: {m.get('status', 'desconhecido')}. "
                    f"O relatório completo não foi gerado ({type(e).__name__}). "
                    f"Nenhuma secção de papel foi inventada.\n",
                    encoding="utf-8",
                )
    lock.close()
    return code, m


def _sources(inputs) -> list:
    from ..core import contracts as C
    out = {}
    for s in inputs["snapshots"].values():
        sid = C.source_id_for_key(s["source_key"])
        e = out.setdefault(sid, {"source_id": sid, "snapshots_ok": 0, "pinned_fallback": 0, "unavailable": 0})
        if s.get("pinned_fallback"):
            e["pinned_fallback"] += 1
        elif s.get("status") == "ok":
            e["snapshots_ok"] += 1
        else:
            e["unavailable"] += 1
        c = C.view(sid, inputs["information_cutoff"])
        e.update(storage=c.allowed_storage, ai_use=c.allowed_ai_use, redistribution=c.allowed_redistribution,
                 terms_status=c.terms_status)
    return sorted(out.values(), key=lambda x: x["source_id"])


def _model_questions(base, as_of):
    """D-148: live model-only questions (Fed hike/cut 20d, 5d vol, 5d direction at climatology) registered before
    the debate and settled when their labels exist. Box runs only (INVEST_AGENT_DAILY_BOX_ENV=1); opt out with
    INVEST_AGENT_MODEL_QUESTIONS=0. Never fails the day."""
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") != "1" or os.environ.get("INVEST_AGENT_MODEL_QUESTIONS") == "0":
        return None
    try:
        from ..evaluation.model_questions import run_day
        return run_day(Path(base), as_of)
    except Exception as e:  # pragma: no cover - defensive
        return {"block": {"id": "mq:live", "status": "unavailable", "as_of": as_of, "questions": {},
                          "reason": f"{type(e).__name__}: {e}"[:200]}}


def _run(base, as_of, provider, queue_dir, n_universe, fetcher, refresh, parallel, cutoff, free_evidence=None,
         progress=None) -> tuple[int, dict]:
    rd = I.run_dir(base, as_of)
    m = progress if progress is not None else {}
    m.update({"schema": "daily_manifest/2", "run_id": f"daily-{as_of}", "as_of": as_of, "provider": provider.name,
              "started_at_lisbon": iso_lisbon(now_utc()), "stages": [], "errors": [], **git_state(REPO_ROOT),
              "_mark": (time.perf_counter(), _cpu())})
    kw = {"fetcher": fetcher} if fetcher else {}
    inputs = I.fetch_inputs(base, as_of, n_universe, refresh=refresh, cutoff=cutoff, free_evidence=free_evidence, **kw)
    cutoff = inputs["information_cutoff"]
    m["information_cutoff"] = cutoff
    m["sec_status"] = inputs.get("sec_status")
    m["network_this_invocation"] = {"requests": 0, "note": "inputs reused (pinned)"} if inputs["reused"] else inputs.get("network")
    m["sources"] = _sources(inputs)
    m["errors"] += [f"fetch {f.get('source_key')}: {f.get('status')} {f.get('error')}" for f in inputs["fetch_failures"]]
    _stage(m, "inputs", "ok" if not inputs["fetch_failures"] else "degraded", reused=inputs["reused"],
           failures=[f["source_key"] for f in inputs["fetch_failures"]], pinned_fallbacks=len(inputs.get("pinned_fallbacks", [])))
    bundle, aux = B.build(base, inputs)
    (rd / "bundle.json").write_text(json.dumps(bundle, indent=2, sort_keys=True))
    m["bundle_sha256"] = sha256_hex(canonical_json(bundle))
    mq = _model_questions(base, as_of)
    if mq is not None:
        inputs["free_evidence"] = {**(inputs.get("free_evidence") or {}), "model_questions": mq["block"]}
        m["model_questions"] = {"status": mq["block"].get("status"), "register": mq.get("register"),
                                "settle": mq.get("settle"), "portfolio": mq.get("portfolio"),
                                "gaps": mq["block"].get("gaps")}
    write_day_packet(base, inputs, bundle, m["bundle_sha256"])
    fe = inputs.get("free_evidence") or {}
    m["dac_packet"] = f"debate/{as_of}/00_pacote.json"
    m["free_evidence"] = {"prices": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith("T:price:validated:iex:")
                                        and not str(o["output_id"]).endswith(":rel_diff")),
                          "price_series": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith("T:price:series:iex:")),
                          "rates_ust": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith("T:rates:ust:")),
                          "fx_ecb": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith("T:fx:ecb:")),
                          "fed": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith(("T:rates:fed_h15:", "T:fx:fed_h10:"))),
                          "policy_odds": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith("T:odds:polymarket:")),
                          "positioning": sum(1 for o in bundle["tool_outputs"] if str(o["output_id"]).startswith("T:positioning:cftc_tff:")),
                          "news": sum(1 for e in bundle["evidence"] if str(e.get("evidence_id", "")).startswith("E:news:")),
                          "holdings": any(e.get("evidence_id") == "E:portfolio:holdings" for e in bundle["evidence"]),
                          "gaps": list(fe.get("gaps") or [])}
    _stage(m, "bundle", "ok", tool_outputs=len(bundle["tool_outputs"]), evidence=len(bundle["evidence"]),
           dac_packet=m["dac_packet"])
    llog = LearningLog(base / "learning" / "learning.jsonl")
    mem = recall(llog, cutoff, "DAILY")
    props, skipped = FC.proposals(aux, as_of, cutoff)
    res = O.run(bundle, QUESTION, cutoff, provider, rd / "agents", forecast_proposal=props, roles=SP.DAILY, deps=SP.DAILY_DEPS,
                extra_evidence=as_evidence(mem), parallel=parallel)
    m["llm"] = _llm_counts(res)
    _stage(m, "agents", res["status"], pending=res.get("pending_request_ids"), layers=res["dag"]["layers"],
           memories=[x["memory_id"] for x in mem])
    m["modules"] = {"rates_outputs": sum(1 for o in bundle["tool_outputs"] if o["tool"] == "rates"),
                    "fx_outputs": sum(1 for o in bundle["tool_outputs"] if o["tool"] == "fx"),
                    "ranked": len(aux["ranking"]["ranked"]), "excluded": len(aux["ranking"]["excluded"]),
                    "forecast_proposals": len(props), "forecast_proposals_skipped": skipped,
                    "roles": {o["role"]: o["status"] for o in res["outputs"]}}
    if res["status"] != "complete":
        m["status"] = "awaiting_host_response"
        m["queue_dir"] = str(queue_dir) if queue_dir else None
        h = H.check(base, inputs, res["status"], res.get("pending_request_ids", []), queue_dir, [], {})
        m["health"] = h["status"]
        H.write(rd / "health.json", h)
        return 10, m
    reg = Registry(base / "registry" / "registry.jsonl")
    gate = res["forecast_gate"]
    aud = next((o for o in res["outputs"] if o["role"] == "forecast_auditor"), {})
    aud_items = {i.get("key"): i for i in ((aud.get("forecast_decision") or {}).get("items") or [])}
    gs = git_state(REPO_ROOT)
    used = [{"snapshot_id": s["snapshot_id"], "sha256": s["sha256"], "retrieved_at_utc": s["retrieved_at_utc"]}
            for n, s in inputs["snapshots"].items() if n in ("treasury", "ecb") and s.get("snapshot_id")]
    run_sha = sha256_hex(canonical_json({k: res[k] for k in ("outputs", "forecast_gate")}))
    fres = []
    for p, gi in zip(props, gate.get("items", [])):
        fam = FC.family_id(p, as_of)
        existing = reg.latest(fam)
        ai = aud_items.get(p["key"])
        if existing:
            fres.append({"proposal": p, "status": "already registered", "record_id": existing["record_id"]})
            continue
        if gi["decision"] != "register":
            e = reg.register_forecast_abstention(f"FCA:DAILY:{p['key']}:{as_of}", {
                "asset": p["reference"]["series"], "question": p["question"], "information_cutoff": cutoff, "gate": gi,
                "reasons": gi["reasons"], "research_run_sha256": run_sha, **gs})
            fres.append({"proposal": p, "status": "abstained (gate)", "record_id": None, "reason": "; ".join(gi["reasons"])})
            continue
        if ai and ai.get("decision") == "abstain":
            e = reg.register_forecast_abstention(f"FCA:DAILY:{p['key']}:{as_of}", {
                "asset": p["reference"]["series"], "question": p["question"], "information_cutoff": cutoff, "gate": gi,
                "reasons": ["forecast auditor abstained: " + "; ".join(ai.get("reasons") or ["no reason"])],
                "research_run_sha256": run_sha, **gs})
            fres.append({"proposal": p, "status": "abstained (auditor)", "record_id": None, "reason": "; ".join(ai.get("reasons") or [])})
            continue
        body = FC.registry_body(p, inputs, cutoff, gs, used)
        body["auditor_review"] = ai or {"decision": None, "note": f"forecast auditor status {aud.get('status')}; deterministic gate is authoritative"}
        e = reg.register_forecast(fam, body)
        fres.append({"proposal": p, "status": "registered", "record_id": e["record_id"]})
    _stage(m, "forecasts", "ok", results=[(f["proposal"]["key"], f["status"], f.get("record_id")) for f in fres], skipped=skipped)
    fn = OC.resolver({"us_treasury": aux["rates_obs"], "ecb_eurofxref": aux["fx_obs"]}, cutoff)
    actions = evaluate_due(reg, as_of, fn, log=llog)
    _stage(m, "evaluation", "ok", actions=actions)
    latest = {"treasury": max((o.observation_time[:10] for o in aux["rates_obs"] if o.value is not None), default=None),
              "ecb": max((o.observation_time[:10] for o in aux["fx_obs"]), default=None)}
    md, refs = R.render(inputs, bundle, aux, res, fres, actions, "see health.json", f"daily/{as_of}/manifest.json")
    probs = lint(md, refs)
    h = H.check(base, inputs, res["status"], [], queue_dir, probs, latest)
    md = md.replace("health `see health.json`", f"health `{h['status']}`")
    (rd / "report.md").write_text(md)
    (rd / "refs.json").write_text(json.dumps(refs, indent=2, sort_keys=True))
    H.write(rd / "health.json", h)
    rsha = sha256_hex(md.encode())
    fam = f"DAILY:{as_of}"
    prev = reg.latest(fam)
    if prev is None or prev.get("report_sha256") != rsha:
        a = reg.register_analysis(fam, {"asset": "DAILY", "report_path": f"daily/{as_of}/report.md", "report_sha256": rsha,
                                        "data_snapshot_hashes": [{"snapshot_id": s["snapshot_id"], "sha256": s["sha256"]}
                                                                 for s in inputs["snapshots"].values() if s.get("snapshot_id")],
                                        "information_cutoff": cutoff, "research_run_sha256": run_sha, **gs},
                                  supersedes=prev["record_id"] if prev else None)
        m["analysis_record"] = a["record_id"]
        abst = [o["role"] for o in res["outputs"] if o["status"] == "abstain"]
        if abst:
            mm = remember(llog, "DAILY", "past_abstention", f"daily {as_of}: roles abstained: {', '.join(abst)}", [a["record_id"]])
            m["memory"] = mm["memory_id"]
    else:
        m["analysis_record"] = prev["record_id"]
    _stage(m, "report", "ok" if not probs else "failed", lint_problems=probs)
    m.update(status="complete", health=h["status"], finished_at_lisbon=iso_lisbon(now_utc()))
    if probs:
        m["errors"] += [f"report lint: {x}" for x in probs[:5]]
    return (0 if not probs else 2), m
