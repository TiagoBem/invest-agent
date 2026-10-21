#!/usr/bin/env python3
"""Register prospective F2 forecasts ONCE per facts vintage (refuses a second batch for the same vintage).
Usage: scripts/f2_prospective_register.py --facts <quarterly facts jsonl.gz with names> --zip-sha256 <bulk sha> --retrieved-at <UTC>"""
import argparse, gzip, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.common import hashchain
from agent.common.timeutil import now_utc
from agent.studies import f2_prospective as P


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--facts", required=True); a.add_argument("--zip-sha256", required=True); a.add_argument("--retrieved-at", required=True)
    a.add_argument("--registry", default=str(P.REGISTRY)); a.add_argument("--dry-run", action="store_true")
    x = a.parse_args()
    reg = Path(x.registry)
    prior = hashchain.read_entries(reg) if reg.exists() else []
    if any(e["record_type"] == "batch" and e["facts_sha256"] == P.sha256_file(x.facts) for e in prior):
        raise SystemExit("REFUSED: a batch for this facts vintage already exists")
    if P.sha256_file(P.FROZEN_FACTS) != P.FROZEN_FACTS_SHA256:
        raise SystemExit("REFUSED: frozen facts file changed")
    fit = P.frozen_fit()
    stored = json.loads((ROOT / P.FROZEN_MODEL["holdout_report"]).read_text())["betas"]["2026"]
    if any(abs(a_ - b_) > 1e-12 for a_, b_ in zip(fit["beta"], stored)):
        raise SystemExit("REFUSED: re-derived betas differ from the holdout-validated betas")
    reg_date = now_utc().date().isoformat()
    open_ids = {e["forecast_id"] for e in prior if e["record_type"] == "forecast"}
    fcs, maxfiled = [], ""
    with gzip.open(x.facts, "rt") as fh:
        for line in fh:
            rec = json.loads(line)
            for fx in rec["facts"].values():
                for q in fx["q"]:
                    maxfiled = max(maxfiled, q[3])
            s = P.select(rec, reg_date)
            if s:
                fc = P.make_forecast(s[0], s[1], fit, rec.get("name"))
                if fc["forecast_id"] not in open_ids:
                    fcs.append(fc)
    code = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    batch = {"record_type": "batch", "batch_id": f"F2P-{reg_date}", "registration_date_utc": reg_date, "code_commit": code,
             "model": P.FROZEN_MODEL, "beta": fit["beta"], "q10": fit["q10"], "q90": fit["q90"], "n_train": fit["n_train"],
             "frozen_facts_sha256": P.FROZEN_FACTS_SHA256, "facts": x.facts, "facts_sha256": P.sha256_file(x.facts),
             "bulk_zip_sha256": x.zip_sha256, "bulk_retrieved_at_utc": x.retrieved_at, "latest_filed_in_vintage": maxfiled,
             "n_forecasts": len(fcs),
             "evaluation_rule": "H-SF2P-OLS: score each forecast when its target filing appears in a later SEC vintage; outcomes filed on/before "
                                "the registration date are VOID (not prospective). Final verdict on the vintage of 2027-01-15: PASS iff OLS/SRW "
                                "MAE ratio < 1 and firm-bootstrap 95% upper bound < 1; secondary: OLS/SRWD, OLS/RW, coverage80 in [0.70, 0.90]. "
                                "Interim scores are reported, never used to change the model."}
    if x.dry_run:
        print(json.dumps({"n": len(fcs), "latest_filed": maxfiled, "targets": sorted({f["target_quarter_end_approx"][:7] for f in fcs})[:20]})); return
    out = P.append_many(reg, [batch] + fcs)
    print(json.dumps({"batch": out[0]["entry_hash"], "n_forecasts": len(fcs), "latest_filed_in_vintage": maxfiled}))


if __name__ == "__main__":
    main()
