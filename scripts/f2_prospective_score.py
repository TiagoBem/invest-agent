#!/usr/bin/env python3
"""Score open prospective F2 forecasts against a NEWER quarterly facts vintage (built with sec_quarterly.build from a later
companyfacts.zip). Appends score/void records only for forecasts not yet scored or voided; prints the aggregate.
Can be run manually or by a future routine. Usage: scripts/f2_prospective_score.py --facts <newer facts.jsonl.gz> [--report out.md]"""
import argparse, gzip, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.common import hashchain
from agent.studies import f2_prospective as P, fundamental_quarterly as FQ


def main():
    a = argparse.ArgumentParser(); a.add_argument("--facts", required=True); a.add_argument("--registry", default=str(P.REGISTRY))
    a.add_argument("--report"); x = a.parse_args()
    reg = Path(x.registry)
    E = hashchain.read_entries(reg)
    regdate = {e["batch_id"]: e["registration_date_utc"] for e in E if e["record_type"] == "batch"}
    done = {e["forecast_id"] for e in E if e["record_type"] in ("score", "void")}
    open_ = {}
    batch = None
    for e in E:
        if e["record_type"] == "batch":
            batch = e["batch_id"]
        elif e["record_type"] == "forecast" and e["forecast_id"] not in done:
            open_.setdefault(e["cik"], []).append((e, regdate[batch]))
    new = []
    with gzip.open(x.facts, "rt") as fh:
        for line in fh:
            rec = json.loads(line)
            if rec["cik"] not in open_:
                continue
            rows = {r["end"]: r for r in FQ.rows_for(FQ.QFirm(rec), keep_unresolved=True)}
            for fc, rd in open_[rec["cik"]]:
                s = P.score_one(fc, rows, rd)
                if s:
                    s["facts_sha256"] = P.sha256_file(x.facts) if not new else new[0]["facts_sha256"]
                    new.append(s)
    if new:
        P.append_many(reg, new)
    agg = P.evaluate(hashchain.read_entries(reg))
    agg["appended_now"] = len(new)
    print(json.dumps(agg, indent=1))
    if x.report:
        Path(x.report).write_text("# F2 prospective — interim score\n\n```\n" + json.dumps(agg, indent=1) + "\n```\n")


if __name__ == "__main__":
    main()
