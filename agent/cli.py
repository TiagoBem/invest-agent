"""python -m agent {analyze,verify,show}

analyze: fetch public data (unless --offline), build the analysis bundle,
render the report, lint citations, and optionally register the analysis
(and an honest forecast record) in the hash-chained registry."""
import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from . import METHODOLOGY_VERSION, citations, pipeline, report as RP
from .common import config, hashchain
from .common.timeutil import iso_lisbon, lisbon_date, now_utc
from .registry import Registry, git_state
from .snapshots import SnapshotStore


def cmd_research(a) -> int:
    from .agents import orchestrator as O, providers as PR, report as AR
    base = a.base_dir.resolve()
    st = SnapshotStore(base)
    ids = {}
    if a.analysis_record:
        rec = [e for e in Registry(base / "registry/registry.jsonl").entries() if e.get("record_id") == a.analysis_record]
        if not rec:
            print(f"unknown analysis record {a.analysis_record}")
            return 2
        ids = {s_["name"]: s_["snapshot_id"] for s_ in rec[0]["data_snapshot_hashes"] if s_["name"] in ("companyfacts", "submissions", "price")}
    if a.rates_snapshot:
        ids["rates"] = a.rates_snapshot
    else:
        e = st.latest_ok(f"us_treasury_par_yield:{a.as_of[:4]}")
        if e:
            ids["rates"] = e["snapshot_id"]
    bundle = pipeline.analyze(base, a.ticker, a.cik, a.as_of, Path(a.assumptions), ids)
    cfg = json.loads((base / a.provider_config).read_text())
    if a.provider:
        cfg["provider"] = a.provider
    if a.fixture_dir:
        cfg["fixture_dir"] = a.fixture_dir
    if cfg.get("queue_dir"):
        cfg["queue_dir"] = str(base / cfg["queue_dir"])
    prov = PR.from_config(cfg)
    overrides = dict(x.split("=", 1) for x in a.allow_ai_use)
    proposal = json.loads(Path(a.forecast_proposal).read_text()) if a.forecast_proposal else None
    from datetime import datetime as _dt, time as _t
    from zoneinfo import ZoneInfo
    cutoff = _dt.combine(date.fromisoformat(a.as_of), _t(23, 59, 59), ZoneInfo("Europe/Lisbon")).isoformat()
    run_dir = base / a.run_dir
    from .learning.log import LearningLog
    from .learning.memory import as_evidence, recall
    llog = LearningLog(a.base_dir / "learning" / "learning.jsonl")
    memories = recall(llog, cutoff, a.ticker) if not getattr(a, "no_memory", False) else []
    res = O.run(bundle, a.question, cutoff, prov, run_dir, proposal, overrides, extra_evidence=as_evidence(memories))
    print(json.dumps({"status": res["status"], "pending_request_id": res["pending_request_id"],
                      "outputs": [(o["role"], o["status"], o.get("abstention_reason")) for o in res["outputs"]]}))
    if res["status"] != "complete":
        print(f"queue: {cfg.get('queue_dir')}/requests/{res['pending_request_id']}.json")
        return 10
    md, refs = AR.render(res, bundle)
    probs = AR.check(md, refs)
    (run_dir / "report.md").write_text(md)
    (run_dir / "refs.json").write_text(json.dumps(refs, indent=2, sort_keys=True))
    core = {"outputs": [{k: v for k, v in o.items() if k != "provenance"} for o in res["outputs"]],
            "forecast_gate": res["forecast_gate"], "dependencies": res["dependencies"],
            "bundle_core_sha256": pipeline.bundle_core_hash(bundle)}
    core_sha = hashchain.sha256_hex(hashchain.canonical_json(core))
    (run_dir / "core.json").write_text(json.dumps(core, indent=2, sort_keys=True))
    print(json.dumps({"lint_problems": probs, "research_core_sha256": core_sha, "report": str(run_dir / "report.md")}))
    if probs:
        return 2
    if a.register:
        gs = git_state(base)
        if gs["code_dirty"]:
            print("refusing to register: agent/ or config/ has uncommitted changes")
            return 3
        reg = Registry(base / "registry/registry.jsonl")
        fam = f"RES:{a.ticker}:agent_research"
        prev = reg.latest(fam)
        e = reg.register_analysis(fam, {
            "asset": a.ticker, "as_of": a.as_of, "question": a.question, "report_path": str((run_dir / "report.md").relative_to(base)),
            "report_sha256": hashchain.sha256_hex((run_dir / "report.md").read_bytes()), "research_core_sha256": core_sha,
            "bundle_core_sha256": core["bundle_core_sha256"], "provider": res["provider"],
            "agent_specs": {s_["role"]: [s_["spec_version"], s_["prompt_version"]] for s_ in res["steps"]},
            "abstentions": res["abstentions"], "conflicts": res["conflicts"], "ai_use_overrides": overrides,
            "data_snapshot_hashes": [{"name": k, "snapshot_id": v["snapshot_id"], "sha256": v["sha256"]}
                                     for k, v in bundle["snapshots"].items() if v],
            **gs}, supersedes=prev["record_id"] if prev else None)
        print("REGISTERED " + e["record_id"])
        g = res["forecast_gate"]
        if g["decision"] == "register":
            print("forecast gate says register, but automatic forecast registration is not implemented in M1; recording nothing")
        else:
            fe = reg.register_forecast_abstention(f"FCA:{a.ticker}:agent_research", {
                "asset": a.ticker, "question": (proposal or {}).get("question"), "proposal": proposal,
                "information_cutoff": cutoff, "gate": g, "reasons": g["reasons"], "research_run_sha256": core_sha,
                "research_record_id": e["record_id"], **gs})
            print("REGISTERED " + fe["record_id"])
            from .learning.memory import remember
            m = remember(llog, a.ticker, "past_abstention", "forecast considered and not registered: " + "; ".join(g["reasons"]),
                         [fe["record_id"], e["record_id"]])
            print("REMEMBERED " + m["memory_id"])
    return 0


def provenance_urls(bundle: dict, base: Path) -> set:
    urls = {e["url"] for e in SnapshotStore(base).entries()}
    co = bundle.get("company") or {}
    if co.get("latest_10k"):
        urls.add(co["latest_10k"]["url"])     # derived from the submissions snapshot
    return urls


def cmd_analyze(a) -> int:
    base = a.base_dir.resolve()
    config.load_local_env(base)
    as_of = a.as_of or lisbon_date(now_utc()).isoformat()
    snap_ids = None
    if not a.offline:
        snap_ids = pipeline.fetch_inputs(base, a.ticker, a.cik, as_of)
        print("FETCH " + json.dumps(snap_ids))
    bundle = pipeline.analyze(base, a.ticker, a.cik, as_of, a.assumptions, snap_ids)
    reg = Registry(base / "registry" / "registry.jsonl")
    family = f"ANL:{a.ticker}:fundamental"
    rid = reg.next_record_id(family)
    gen = iso_lisbon(now_utc())
    md, refs = RP.render(bundle, rid, gen)
    problems = citations.lint(md, refs)
    missing_urls = sorted(citations.urls_in(md) - provenance_urls(bundle, base))
    out = base / "analyses" / a.ticker / rid.replace(":", "_")
    out.mkdir(parents=True, exist_ok=True)
    (out / "bundle.json").write_text(json.dumps(bundle, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    (out / "refs.json").write_text(json.dumps(refs, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    (out / "report.md").write_text(md)
    print(f"REPORT {out / 'report.md'}  citation_violations={len(problems)} urls_without_provenance={len(missing_urls)}")
    for pr in problems[:20]:
        print("  CITE", pr)
    for u in missing_urls:
        print("  URL ", u)
    if problems or missing_urls:
        print("NOT REGISTERED: report failed citation/provenance lint")
        return 2
    if not a.register:
        return 0
    gs = git_state(base)
    if gs["code_dirty"] and not a.allow_dirty:
        print("NOT REGISTERED: code has uncommitted changes (use --allow-dirty only for experiments)")
        return 3
    snaps = [{"name": k, "snapshot_id": s["snapshot_id"], "url": s["url"], "sha256": s["sha256"]} for k, s in bundle["snapshots"].items()]
    v = bundle["valuation"]
    rec = reg.register_analysis(family, {
        "asset": {"ticker": a.ticker, "cik": bundle["cik"], "name": (bundle["company"] or {}).get("name")},
        "as_of": as_of, "report_path": str((out / "report.md").relative_to(base)),
        "report_sha256": hashchain.sha256_hex(md.encode()), "bundle_path": str((out / "bundle.json").relative_to(base)),
        "bundle_core_sha256": pipeline.bundle_core_hash(bundle),
        "assumption_set_id": v["inputs"]["assumption_set_id"], "assumptions_sha256": v["inputs"]["assumptions_sha256"],
        "data_snapshot_hashes": snaps, "quality_summary": bundle["quality_summary"],
        "price": {k: bundle["price"][k] for k in ("price", "price_date", "source", "unvalidated_source", "cross_check_status", "snapshot_id")} if bundle["price"] else None,
        "valuation_per_share": {k: s_["per_share"] for k, s_ in v["scenarios"].items()},
        "reverse_dcf_implied_growth": (v["reverse_dcf"] or {}).get("implied_growth_stage1"),
        "confidence": "low", "methodology_version": METHODOLOGY_VERSION, **gs,
    })
    if rec["record_id"] != rid:
        print(f"WARNING: registered id {rec['record_id']} != rendered id {rid}")
    print("REGISTERED " + rec["record_id"] + " " + rec["entry_hash"])
    if a.forecast_placeholder:
        p = bundle["price"]
        start = p["price_date"] if p else as_of
        ev = (date.fromisoformat(start) + timedelta(days=365)).isoformat()
        fam = f"FC:{a.ticker}:12m_total_return_vs_SPY:{start}"
        f = reg.register_forecast(fam, {
            "asset": {"ticker": a.ticker, "cik": bundle["cik"]},
            "reference_price": {"price": p["price"] if p else None, "price_date": start, "source": p["source"] if p else None,
                                "unvalidated_source": True, "snapshot_id": p["snapshot_id"] if p else None},
            "benchmark": {"ticker": "SPY", "reference_price": None,
                          "reference_price_null_reason": "benchmark not fetched; take the close on the same price date from a validated source at evaluation time"},
            "horizon": "12 months", "evaluation_date": ev,
            "question": f"Will {a.ticker} total return (price + dividends) from {start} to {ev} exceed SPY total return over the same period?",
            "expected_outcome": None,
            "expected_outcome_null_reason": "no validated method links this analysis to 12-month relative returns; a DCF gap is not a return forecast",
            "probability": None,
            "probability_null_reason": "no calibrated model and no forecast track record; any number would be invented",
            "price_interval": None,
            "price_interval_null_reason": "no validated volatility/return model; price source itself unvalidated",
            "assumptions": ["record exists only to fix the question, reference date and evaluation rule before the outcome is known"],
            "sources": [{"analysis_record": rec["record_id"], "report_sha256": rec["report_sha256"]}] + snaps,
            "linked_analysis": rec["record_id"],
            "methodology_version": METHODOLOGY_VERSION, "code_git_commit": gs["code_git_commit"],
            "data_snapshot_hashes": [s_["sha256"] for s_ in snaps], "supersedes": None,
            "evaluation_rule": "at evaluation_date: compute both total returns from validated prices and dividends; record outcome as a new 'evaluation' record; no score is possible because no probability was given",
        })
        print("REGISTERED " + f["record_id"] + " " + f["entry_hash"])
    return 0


def maybe_load_box_env() -> str:
    """Opt-in (INVEST_AGENT_DAILY_BOX_ENV=1): export SEC_CONTACT_EMAIL from the box env file into this process when the
    process env lacks it (process env wins; 0600 enforced by settings). Returns the origin label only, never the value.

    The file is /home/box/.config/invest-agent/env when that path exists, unless INVEST_AGENT_ENV_FILE is set.
    """
    import os
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") != "1":
        return "not_loaded"
    from .common import settings
    candidate = settings.automation_env_path()
    if candidate is None:
        return "unset"
    bls_file = candidate.parent / "bls.env"           # r3 BLS prints: v2 key, same 0600 rule, value never returned
    if bls_file.exists():
        try:
            settings.load(("BLS_API_KEY",), bls_file)
        except settings.InsecureSettingsFile:
            pass
    try:
        return settings.load(("SEC_CONTACT_EMAIL",), candidate)["SEC_CONTACT_EMAIL"]
    except settings.InsecureSettingsFile:
        return "refused_insecure_file"


def cmd_daily(a) -> int:
    from .agents import providers as PR
    from .daily.pipeline import run_daily
    from zoneinfo import ZoneInfo
    from datetime import datetime as _dt
    base = a.base_dir.resolve()
    config.load_local_env(base)
    print("SEC_CONTACT_EMAIL origin: " + maybe_load_box_env(), file=sys.stderr)
    as_of = a.as_of or _dt.now(ZoneInfo("Europe/Lisbon")).date().isoformat()
    cfg = json.loads((base / a.provider_config).read_text())
    if a.provider:
        cfg["provider"] = a.provider
    if a.fixture_dir:
        cfg["fixture_dir"] = a.fixture_dir
    cfg["queue_dir"] = str(base / "daily" / "queue")
    prov = PR.from_config(cfg)
    code, m = run_daily(base, as_of, prov, queue_dir=cfg["queue_dir"] if cfg["provider"] == "host_session" else None,
                        n_universe=a.universe, refresh=a.refresh, parallel=not a.sequential)
    print(json.dumps({"status": m.get("status"), "health": m.get("health"), "analysis_record": m.get("analysis_record"),
                      "pending": next((s.get("pending") for s in m["stages"] if s["stage"] == "agents"), None)}))
    return code


def cmd_learning(a) -> int:
    """Learning loop on the REAL registry: declare pre-registered experiments, show status, evaluate when ready."""
    from .learning import real as RL
    from .learning.log import LearningLog
    from .registry import Registry
    base = a.base_dir.resolve()
    reg, log = Registry(base / "registry" / "registry.jsonl"), LearningLog(base / "learning" / "learning.jsonl")
    out = {"declare": RL.declare_preregistered, "evaluate-ready": RL.evaluate_ready}.get(a.action)
    res = out(log) if a.action == "declare" else (out(reg, log) if out else RL.status(reg, log))
    print(json.dumps(res, indent=2, default=str))
    return 0


def cmd_news_metadata(a) -> int:
    """Fetch GDELT article-list METADATA for named queries (>= 5 s apart) into pinned snapshots; print coverage."""
    from .adapters import gdelt as G
    from .snapshots import SnapshotStore
    from .common.timeutil import now_utc
    base = a.base_dir.resolve()
    st, gate, out = SnapshotStore(base), G.RateGate(), []
    for spec in a.query:
        qid, q = spec.split("=", 1)
        gate.wait()
        day = now_utc().strftime("%Y-%m-%d")
        e = st.fetch_and_store(f"gdelt_doc:{qid}:{a.timespan}:{day}", G.artlist_url(q, a.timespan, a.max_records), "json",
                               attempts=1)
        row = {"query_id": qid, "query": q, "status": e["status"], "snapshot_id": e.get("snapshot_id"), "error": e.get("error")}
        if e["status"] == "ok":
            try:
                rows = G.parse_artlist(st.load_bytes(e))
                row["coverage"] = G.coverage(rows)
            except Exception as ex:  # recorded, not hidden
                row.update(status="parse_error", error=str(ex)[:200])
        out.append(row)
    print(json.dumps(out, indent=2, default=str))
    return 0 if all(r["status"] == "ok" for r in out) else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="agent")
    p.add_argument("--base-dir", type=Path, default=config.REPO_ROOT)
    sub = p.add_subparsers(dest="cmd", required=True)
    an = sub.add_parser("analyze")
    an.add_argument("--ticker", required=True)
    an.add_argument("--cik", required=True)
    an.add_argument("--as-of", help="YYYY-MM-DD (default: today, Lisbon)")
    an.add_argument("--assumptions", type=Path, required=True)
    an.add_argument("--offline", action="store_true", help="use latest stored snapshots, no network")
    an.add_argument("--register", action="store_true")
    an.add_argument("--forecast-placeholder", action="store_true")
    an.add_argument("--allow-dirty", action="store_true")
    sub.add_parser("verify")
    lr = sub.add_parser("learning", help="learning loop on the real registry (status | declare | evaluate-ready)")
    lr.add_argument("action", choices=["status", "declare", "evaluate-ready"])
    nm = sub.add_parser("news-metadata", help="GDELT article-list metadata (no article text) into pinned snapshots")
    nm.add_argument("--query", action="append", required=True, help="ID=QUERY, repeatable")
    nm.add_argument("--timespan", default="1d")
    nm.add_argument("--max-records", type=int, default=75)
    rs = sub.add_parser("research", help="multi-agent research run over pinned snapshots (M1)")
    rs.add_argument("--ticker", required=True)
    rs.add_argument("--cik", required=True)
    rs.add_argument("--assumptions", required=True)
    rs.add_argument("--as-of", required=True)
    rs.add_argument("--question", required=True)
    rs.add_argument("--analysis-record", help="registry analysis record whose SEC/price snapshots to pin")
    rs.add_argument("--rates-snapshot", help="snapshot id for the risk-free rate (default: latest Treasury for the as-of year)")
    rs.add_argument("--provider-config", default="config/llm_provider.json")
    rs.add_argument("--provider", choices=["null", "replay", "host_session"], help="override provider kind")
    rs.add_argument("--fixture-dir", help="replay fixtures dir (provider=replay)")
    rs.add_argument("--run-dir", required=True)
    rs.add_argument("--forecast-proposal", help="JSON file with the proposed forecast definition")
    rs.add_argument("--allow-ai-use", action="append", default=[], metavar="SOURCE=REASON",
                    help="explicit override for a source whose AI-use terms are unverified (recorded)")
    rs.add_argument("--register", action="store_true")
    rs.add_argument("--no-memory", action="store_true", help="do not add PIT-filtered memory evidence to packets")
    dl = sub.add_parser("daily", help="daily intelligence report (deterministic pipeline + host-session queue); idempotent per as-of")
    dl.add_argument("--as-of", help="YYYY-MM-DD (default: today, Lisbon)")
    dl.add_argument("--universe", type=int, default=25)
    dl.add_argument("--provider-config", default="config/llm_provider.json")
    dl.add_argument("--provider", choices=["null", "replay", "host_session"])
    dl.add_argument("--fixture-dir")
    dl.add_argument("--refresh", action="store_true", help="re-fetch inputs instead of reusing the pinned ones (new cutoff)")
    dl.add_argument("--sequential", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "learning":
        return cmd_learning(a)
    if a.cmd == "news-metadata":
        return cmd_news_metadata(a)
    if a.cmd == "daily":
        return cmd_daily(a)
    if a.cmd == "analyze":
        return cmd_analyze(a)
    if a.cmd == "research":
        return cmd_research(a)
    if a.cmd == "verify":
        base = a.base_dir.resolve()
        r1 = Registry(base / "registry/registry.jsonl").verify()
        r2 = SnapshotStore(base).verify()
        print("REGISTRY " + json.dumps(r1.as_dict()))
        print("MANIFEST " + json.dumps(r2.as_dict()))
        from .backtest.experiments import ExperimentRegistry
        r3 = ExperimentRegistry(base / "experiments/experiments.jsonl").verify()
        print("EXPERIMENTS " + json.dumps(r3.as_dict()))
        from .common import hashchain
        r4 = hashchain.verify(base / "learning/learning.jsonl")
        print("LEARNING " + json.dumps(r4.as_dict()))
        return 0 if r1.ok and r2.ok and r3.ok and r4.ok else 3
    return 4


if __name__ == "__main__":
    sys.exit(main())
