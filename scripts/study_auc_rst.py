#!/usr/bin/env python3
"""Run the pre-registered pending hypotheses that are legal and cheap now: H-AUC (Treasury auctions) and H-RST
(10-K/A restatement proxy vs F1 errors). Registered in PENDING-2026-10-21 before this script existed."""
import gzip, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses import data_v2 as V
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, auctions as A, restatements as RS, surprise as SU
from scripts.study_fundamental_f1 import holm

F1 = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")


def main():
    reg_path = sys.argv[sys.argv.index("--registry") + 1] if "--registry" in sys.argv else str(STUDIES_BASE / "hypotheses/registry.jsonl")
    out_dir = Path(sys.argv[sys.argv.index("--out-dir") + 1]) if "--out-dir" in sys.argv else ROOT / "reports"
    reg = HypothesisRegistry(Path(reg_path))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    curve = V.load_treasury_all()["daily"]
    evs = [e for e in A.events(A.fetch()) if "2010-01-01" <= e["date"] <= "2023-12-31"]
    for e in evs:
        e["dy"] = A.outcome(e, curve)
    evs = [e for e in evs if e["dy"] is not None]
    b, t, G = A.cluster_diff(evs)
    sub = {}
    for lo, hi in (("2010", "2016"), ("2017", "2023")):
        s = [e for e in evs if lo <= e["date"][:4] <= hi]
        sub[f"{lo}-{hi}"] = A.cluster_diff(s)[:2]
    by_t = {}
    for ten in sorted({e["tenor"] for e in evs}):
        s = [e for e in evs if e["tenor"] == ten]
        if len({e["weak"] for e in s}) == 2:
            by_t[ten] = {"n": len(s), "diff_bp": A.cluster_diff(s)[0] * 1e4}
    auc = {"n_events": len(evs), "n_weak": sum(e["weak"] for e in evs), "diff_bp": b * 1e4, "t_month_clustered": t, "clusters": G,
           "uncond_mean_dy_bp": fmean(e["dy"] for e in evs) * 1e4, "subperiods_bp_t": {k: (v[0] * 1e4, v[1]) for k, v in sub.items()}, "by_tenor": by_t}
    auc["supported"] = b > 0 and t > 2 and all(v[0] > 0 for v in sub.values())
    reg.record_trial("H-AUC", {"btc_rule": "below_trailing8_mean"}, auc, code)
    reg.record_verdict("H-AUC", "supported_in_development" if auc["supported"] else "not_supported", {"diff_bp": auc["diff_bp"], "t": t})
    f1 = [json.loads(l) for l in gzip.open(F1, "rt")]
    am = RS.amendment_dates()
    rst = {tg: RS.test(SU.oos_m3(f1, tg), am) for tg in ("rev", "eps")}
    adj = holm([rst[k]["p_one_sided"] for k in ("rev", "eps")])
    for k, pa in zip(("rev", "eps"), adj):
        rst[k]["p_holm"] = pa; rst[k]["supported"] = rst[k]["mean_diff"] > 0 and pa < 0.05
        reg.record_trial("H-RST", {"target": k}, rst[k], code)
    reg.record_verdict("H-RST", "supported_in_development" if any(v["supported"] for v in rst.values()) else "not_supported",
                       {k: v["p_holm"] for k, v in rst.items()})
    res = {"H-AUC": auc, "H-RST": rst, "code": code, "generated": now}
    p = out_dir / "study_AUC_RST_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(res, indent=1))
    L = [f"# Pending hypotheses run now: H-AUC and H-RST ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`; specs registered in plan "
         "`PENDING-2026-10-21` before this code was written. Not run: H-NT (EDGAR full-index not fetched), H-GD1 (taxonomy/history), H-F2REV (no historical 8-K panel; vault).", "",
         "## H-AUC — weak Treasury auctions (bid-to-cover < trailing 8 mean) → 5-day yield drift", "",
         f"Source: FiscalData auctions_query (public domain), auctions 2010-01..2023-12 only; outcome from the Treasury par curve. {auc['n_events']} note/bond auctions "
         f"(TIPS/FRN excluded), {auc['n_weak']} weak.", "",
         f"- Weak − strong mean 5-day yield change: **{auc['diff_bp']:+.2f} bp** (month-clustered t {t:.2f}, {G} clusters); unconditional mean {auc['uncond_mean_dy_bp']:+.2f} bp.",
         "- Subperiods: " + "; ".join(f"{k}: {v[0]:+.2f} bp (t {v[1]:.2f})" for k, v in auc["subperiods_bp_t"].items()),
         "- By tenor (weak − strong, bp): " + ", ".join(f"{k} {v['diff_bp']:+.1f} (n {v['n']})" for k, v in by_t.items()),
         f"- Verdict: **{'supported in development' if auc['supported'] else 'not supported'}** (gate: diff > 0, t > 2, same sign in both subperiods).", "",
         "## H-RST — prior 10-K/A (restatement proxy) → larger F1-M3 absolute errors", "",
         "| target | years | mean |e| diff (amended − not) | years positive | t | p Holm | n amended / not | supported |", "|---|---|---|---|---|---|---|---|---|"]
    for k, v in rst.items():
        L.append(f"| {k} | {v['years']} | {v['mean_diff']:+.4f} | {v['years_pos']}/{v['years']} | {v['t_year']:.2f} | {v['p_holm']:.4f} | {v['n_amended']} / {v['n_not']} | {v['supported']} |")
    L += ["", "Caveats: H-AUC uses bid-to-cover, not auction tails (when-issued yields unavailable); the end-of-day curve already contains the same-day reaction. "
          "H-RST: a 10-K/A with annual revenue/EPS facts is only a proxy for a restatement; amended firms differ in size/age (no matching); "
          "accuracy statement only, no price or trading implication."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p.with_suffix(".md"), reg.counts())


if __name__ == "__main__":
    main()
