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
    a = p.parse_args(argv)
    if a.cmd == "analyze":
        return cmd_analyze(a)
    if a.cmd == "verify":
        base = a.base_dir.resolve()
        r1 = Registry(base / "registry/registry.jsonl").verify()
        r2 = SnapshotStore(base).verify()
        print("REGISTRY " + json.dumps(r1.as_dict()))
        print("MANIFEST " + json.dumps(r2.as_dict()))
        from .backtest.experiments import ExperimentRegistry
        r3 = ExperimentRegistry(base / "experiments/experiments.jsonl").verify()
        print("EXPERIMENTS " + json.dumps(r3.as_dict()))
        return 0 if r1.ok and r2.ok and r3.ok else 3
    return 4


if __name__ == "__main__":
    sys.exit(main())
