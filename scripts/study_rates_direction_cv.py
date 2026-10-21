#!/usr/bin/env python3
"""Study (standalone, not daily): do simple rules forecast the 21-business-day direction of US Treasury par yields
better than a coin? Purged 5-fold CV (embargo 21) on 2016-01..2025-09 + ONE forward hold-out 2025-11..latest.
Data: US Treasury par yield CSVs (CC0) pinned in studies/data/snapshots. Experiments declared in
studies/experiments.jsonl before running. Output: reports/study_rates_direction_cv_<date>.md/.json."""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.adapters import treasury as T  # noqa: E402
from agent.backtest.experiments import ExperimentRegistry  # noqa: E402
from agent.learning import cv_experiments as CV  # noqa: E402
from agent.snapshots import SnapshotStore  # noqa: E402
from agent.studies import STUDIES_BASE  # noqa: E402

H, LOOKBACK, K = 21, 21, 5
IS_END, OOS_START = "2025-09-30", "2025-11-01"
SERIES = ["2Yr", "10Yr"]
TRIALS = [("base_rate", "coin"), ("sign_conditional", "coin")]
RULE = ("accept a model only if (a) purged-CV mean Brier difference vs coin < 0 with the 90% block-bootstrap CI "
        "upper bound < 0 AND (b) the single forward hold-out mean Brier difference < 0. Otherwise: no evidence of skill.")


def load():
    st = SnapshotStore(STUDIES_BASE)
    obs = []
    for y in range(2016, 2027):
        e = st.latest_ok(f"us_treasury_par_yield:{y}")
        if e:
            obs += T.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"])
    return obs


def main():
    reg = ExperimentRegistry(STUDIES_BASE / "experiments.jsonl")
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    obs = load()
    res = {"generated_lisbon": datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds"), "code": code,
           "horizon": H, "lookback": LOOKBACK, "k": K, "rule": RULE, "series": {}}
    for s in SERIES:
        xs = [o for o in obs if o.series_id == T.series_id(s.replace("Yr", " Yr"))]
        smp = CV.direction_samples(xs, H, LOOKBACK)
        ins = [x for x in smp if x["label_end"][:10] <= IS_END]
        split = next(i for i, x in enumerate(smp) if x["t"][:10] >= OOS_START)
        r = {"n_samples": len(smp), "range": [smp[0]["t"][:10], smp[-1]["t"][:10]], "up_share": sum(x["y"] for x in smp) / len(smp),
             "trials": []}
        for m, b in TRIALS:
            eid = f"STUDY-UST{s}-DIR{H}-{m}-vs-{b}"
            if not any(e.get("experiment_id") == eid and e["record_type"] == "experiment" for e in reg.entries()):
                reg.declare(eid, f"{m} forecasts P(UST {s} par yield higher in {H} business days) better than {b} (Brier)",
                            RULE, [smp[0]["t"][:10], IS_END], [OOS_START, smp[-1]["t"][:10]],
                            "US Treasury daily par yield CSV 2016-2026 (CC0), pinned in studies/data/snapshots", synthetic=False)
            elif reg.runs(eid):
                r["trials"].append({"experiment_id": eid, "skipped": "already run; one look only", "runs": reg.runs(eid)})
                continue
            cv = CV.purged_cv(ins, m, b, K, H, H)
            reg.record_run(eid, {"model": m, "baseline": b, "k": K, "embargo": H, "horizon": H, "lookback": LOOKBACK},
                           "in_sample", {"mean_brier_diff": cv["mean_loss_diff"], "ci": cv["ci"], "n": cv["n"]}, code)
            ho = CV.forward_holdout(smp, m, b, split, H)
            reg.record_run(eid, {"model": m, "baseline": b}, "out_of_sample",
                           {"mean_brier_diff": ho["mean_loss_diff"], "ci": ho["ci"], "n": ho["n_test"]}, code)
            ok = cv["mean_loss_diff"] < 0 and cv["ci"]["hi"] is not None and cv["ci"]["hi"] < 0 and ho["mean_loss_diff"] < 0
            r["trials"].append({"experiment_id": eid, "cv": cv, "holdout": ho, "accepted": ok})
        res["series"][s] = r
    res["disclosure"] = {"n_trials_total": len(SERIES) * len(TRIALS), "registry": "studies/experiments.jsonl"}
    day = res["generated_lisbon"][:10]
    out = ROOT / "reports" / f"study_rates_direction_cv_{day}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, sort_keys=True))
    L = [f"# Study: 21-business-day direction of US Treasury par yields — purged CV ({day})", "",
         f"Generated {res['generated_lisbon']} (Lisbon), code {code}. Standalone study; not part of the daily routine.",
         "Data: U.S. Treasury daily par yield curve CSVs 2016–2026 (CC0), pinned in `studies/data/snapshots`.", "",
         "**Status: exploratory, retrospective.** Declared in `studies/experiments.jsonl` immediately before the run "
         "(not pre-registered weeks ahead). Purged CV is *not* forward out-of-sample evidence; the forward hold-out "
         "is a single look with overlapping 21-day labels, so its effective sample is roughly n/21. "
         "Nothing here is a trading signal or a recommendation.", "",
         f"Acceptance rule: {RULE}", "",
         "| series | model vs coin | CV mean ΔBrier | CV 90% CI | hold-out ΔBrier (n) | accepted |", "|---|---|---|---|---|---|"]
    for s, r in res["series"].items():
        for t in r["trials"]:
            if "cv" not in t:
                L.append(f"| {s} | {t['experiment_id']} | (already run) | | | |")
                continue
            c, h = t["cv"], t["holdout"]
            L.append(f"| {s} | {t['experiment_id'].split('-')[-3]} | {c['mean_loss_diff']:+.4f} | "
                     f"[{c['ci']['lo']:+.4f}, {c['ci']['hi']:+.4f}] | {h['mean_loss_diff']:+.4f} ({h['n_test']}) | "
                     f"{'yes' if t['accepted'] else 'no'} |")
    L += ["", "ΔBrier < 0 means the model beat the coin. Folds, per-fold losses and CIs are in the JSON next to this file.",
          f"Trials disclosed: {res['disclosure']['n_trials_total']} (all recorded in the registry).", ""]
    for s, r in res["series"].items():
        L.append(f"- {s}: {r['n_samples']} samples {r['range'][0]}–{r['range'][1]}, share of 'higher in 21 days' = {r['up_share']:.3f}")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"))


if __name__ == "__main__":
    main()
