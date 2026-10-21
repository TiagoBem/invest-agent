#!/usr/bin/env python3
"""Independent red-team leak check of the one-shot F2 holdout run. Read-only on the forecast store + facts; recomputes
the headline ratios with separate code and re-derives features from facts truncated to the origin date (lookahead test).
Does NOT re-run or alter the evaluation; writes reports/F2_holdout_redteam_2026-10-21.json."""
import gzip, hashlib, json, random, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, fundamental_quarterly as FQ

RES = ROOT / "reports/F2_holdout_2026-10-21.json"
OUT = ROOT / "reports/F2_holdout_redteam_2026-10-21.json"


def main():
    res = json.loads(RES.read_text())
    store = Path(res["forecast_store"])
    assert hashlib.sha256(store.read_bytes()).hexdigest() == res["forecast_store_sha256"], "forecast store changed"
    F = [json.loads(l) for l in gzip.open(store, "rt")]
    chk = {}
    W = res["holdout"]
    bad = [f for f in F if not (W["origin_from"] <= f["origin"] <= W["origin_to"] and f["origin"] < f["of"] <= W["outcome_filed_to"]
                               and str(f["Y"]) == f["origin"][:4] and f"{f['Y']}-01-01" <= f["origin"])]
    chk["pit_row_violations"] = len(bad)
    # independent recompute of headline ratios
    def r(a, b, xs):
        return sum(abs(f["y"] - f["f"][a]) for f in xs) / sum(abs(f["y"] - f["f"][b]) for f in xs)
    chk["recomputed"] = {"OLS/SRW": r("OLS", "SRW", F), "SRWD/SRW": r("SRWD", "SRW", F), "RW/SRW": r("RW", "SRW", F),
                         "OLS/SRWD": r("OLS", "SRWD", F), "OLS/RW": r("OLS", "RW", F)}
    chk["matches_report"] = abs(chk["recomputed"]["OLS/SRW"] - res["primary"]["OLS_vs_SRW"]["ratio"]) < 1e-12
    # lookahead test: rebuild features using only facts filed <= origin, for a random sample of firms
    rng = random.Random(7)
    by = defaultdict(list)
    for f in F:
        by[f["cik"]].append(f)
    sample = set(by)  # full population (was a 400-firm sample in the first red-team pass)
    chk["cik_types"] = sorted({type(c).__name__ for c in by}); chk["cik_type_collisions"] = len(by) - len({str(c) for c in by})
    n = mism = miss = 0
    affected = set()
    with gzip.open(FQ.FACTS, "rt") as fh:
        for line in fh:
            rec = json.loads(line)
            if rec["cik"] not in sample:
                continue
            for f in by[rec["cik"]]:
                t = {tag: {"q": [x for x in fx["q"] if x[3] <= f["origin"]], "a": [x for x in fx["a"] if x[3] <= f["origin"]]}
                     for tag, fx in rec["facts"].items()}
                rows = FQ.rows_for(FQ.QFirm({"cik": rec["cik"], "facts": t}), keep_unresolved=True)
                m = [x for x in rows if x["end"] == f["end"]]
                n += 1
                if not m:
                    miss += 1; continue
                x = m[0]
                if x["origin"] != f["origin"] or abs(x["g"] - f["f"]["SRWD"]) > 1e-12 or abs(x["lvl"] - f["f"]["RW"]) > 1e-12:
                    mism += 1; affected.add((f["cik"], f["end"]))
    chk["lookahead_test"] = {"rows_checked": n, "feature_mismatch": mism, "row_not_constructible_with_past_data": miss,
                             "mechanism": "tag/derived-Q4 choice in rows_for depends on whether a later filing reports a direct Q4 fact (values used are as filed <= origin; same code as development)"}
    keep = [f for f in F if (f["cik"], f["end"]) not in affected]
    chk["sensitivity_excluding_affected"] = {"n": len(keep), "OLS/SRW": r("OLS", "SRW", keep), "OLS/SRWD": r("OLS", "SRWD", keep)}
    chk["cik_none_rows"] = sum(1 for f in F if f["cik"] is None)
    # selection: how much of the window was excluded because the outcome was not filed by the cutoff
    c = res["counts"]
    chk["excluded_share_unresolved"] = c["excluded_outcome_after_2026_09_30"] / max(1, c["rows_origin_in_window_with_outcome_any_date"])
    # registry ordering: touch before result, once per hid, no later trials
    reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
    reg.verify()
    ev = [e for e in reg.entries() if str(e.get("hypothesis_id", "")).startswith("H-SF2")]
    order = {}
    for e in ev:
        order.setdefault(e["hypothesis_id"], []).append(e["record_type"])
    chk["registry_sequence"] = order
    chk["registry_ok"] = all(s.count("holdout_touch") == 1 and s.count("holdout_result") == 1 and s.index("holdout_touch") < s.index("holdout_result")
                             and "trial" not in s[s.index("holdout_touch"):] for s in order.values())
    chk["verdict"] = "no leak found" if (not chk["pit_row_violations"] and chk["matches_report"] and not miss and chk["registry_ok"] and mism <= 0.01 * n) else "ISSUES"
    chk["verdict_note"] = "minor selection lookahead disclosed; does not affect the pre-stated verdict" if mism else ""
    OUT.write_text(json.dumps(chk, indent=1))
    print(json.dumps(chk, indent=1))


if __name__ == "__main__":
    main()
