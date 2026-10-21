#!/usr/bin/env python3
"""Study F1 — SEC XBRL fundamental forecasting (revenue growth, EPS change) vs random walk. --register-only | --run."""
import argparse, gzip, json, subprocess, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses.registry import HypothesisRegistry
from agent.hypotheses.spec import HypothesisSpec as H
from agent.studies import STUDIES_BASE, fundamental_forecast as FF

MODELS = {"B1": "drift: last observed change", "B2": "cross-sectional median of training targets", "M1": "OLS on last change",
          "M2": "M1 + ln size + ROA + accruals + loss dummy", "M3": "M2 + net share issuance + buyback intensity"}
SPECS = [H(f"H-SF1-{t}-{m}", 1, "equity", f"{'Revenue growth' if t == 'rev' else 'Diluted EPS change'} next fiscal year is predictable "
           f"beyond a random walk using {d} (as-filed SEC data)", "annual, at each 10-K filing", ("US SEC 10-K filers, revenue >= $10M",),
           "forecast at 10-K filing date", "outcome at next 10-K", ("survivorship of XBRL-era filers", "tag changes", "restatements"),
           {"note": "no trading; forecast accuracy only"},
           ("relative MAE vs random walk >= 1", "Holm-adjusted year-clustered one-sided p >= 0.05", "better than RW in < 9 of 12 test years"),
           ("sec_edgar companyfacts bulk 2026-10-20 (sha256 in reports/data_vintages)",), "RW", {"model": [m]}, f"ff_{m}", "strict",
           notes="Origins 2012-2023 evaluated; origins >= 2024-01-01 are the vault (not evaluated)")
         for t in ("rev", "eps") for m, d in MODELS.items()]
PLAN = {"plan_id": "SF1-2026-10-20", "targets": "rev: ln growth clipped [-1,1]; eps: scaled change clipped [-2,2]",
        "models": MODELS, "baseline": "random walk (no change)", "evaluation": "expanding by calendar year of origin 2012..2023; "
        "fit on pairs whose outcome was filed before Jan 1 of the test year", "vault": "origins >= 2024-01-01 never evaluated",
        "gates": "rel MAE < 1 AND Holm(10) one-sided year-clustered t p < 0.05 AND better than RW in >= 9/12 years",
        "also": "80% interval coverage from training residual quantiles; directional accuracy vs majority class"}


def fx(v, n=4):
    return "n/a" if v is None else f"{v:.{n}f}"


def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i]); adj = [None] * len(ps); prev = 0
    for r, i in enumerate(o):
        prev = max(prev, min(1, (len(ps) - r) * ps[i])); adj[i] = prev
    return adj


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in SPECS:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == PLAN["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **PLAN, "code_version": code})
        print(reg.counts()); return
    rows = FF.load_rows()
    cache = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")
    with gzip.open(cache, "wt") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    stats = {"rows": len(rows), "firms": len({r["cik"] for r in rows}), "by_origin_year": dict(sorted(Counter(r["origin"][:4] for r in rows).items())),
             "rows_with_eps": sum(1 for r in rows if "y_eps" in r), "tags": dict(Counter(r["tag"] for r in rows).most_common())}
    res = {"plan": PLAN, "data": stats, "targets": {}}
    allp = []
    for t in ("rev", "eps"):
        ev = FF.evaluate(rows, t)
        sm = FF.summarise(ev)
        res["targets"][t] = sm
        for m in MODELS:
            allp.append((t, m, sm[m]["p_one_sided_better"] if sm[m]["p_one_sided_better"] is not None else 1.0))
    adj = holm([p for *_, p in allp])
    for (t, m, p), pa in zip(allp, adj):
        s = res["targets"][t][m]
        s["p_holm"] = pa
        s["passes"] = s["rel_mae_vs_rw"] < 1 and pa < 0.05 and s["years_better_than_rw"] >= 9
        reg.record_trial(f"H-SF1-{t}-{m}", {"model": m}, {k: v for k, v in s.items() if k != "rel_mae_by_year"}, code)
        reg.record_verdict(f"H-SF1-{t}-{m}", "supported_in_development" if s["passes"] else "not_supported", {"rel_mae": s["rel_mae_vs_rw"], "p_holm": pa})
    out = Path(x.out_dir) / f"study_F1_fundamentals_{now[:10]}"
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Study F1 — SEC XBRL fundamental forecasting ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`. Data: SEC companyfacts bulk (one request, 2026-10-20; `reports/data_vintages/sec_companyfacts_2026-10-20.json`). "
         f"{stats['rows']} firm-years, {stats['firms']} firms; origins 2012–2023 evaluated, ≥ 2024 vault untouched.", "",
         "Limitations: XBRL era only (2009+); current bulk file includes deregistered filers but coverage of firms that stopped filing early is incomplete; "
         "revenue tag choice is per firm-year (highest-priority tag present for t−1, t, t+1); restatements handled by measuring growth on the t+1 filing's basis.", ""]
    for t in ("rev", "eps"):
        L += [f"## Target {t}", "", "| model | n | MAE | rel MAE vs RW | years better | p (1-sided) | Holm p | 80% coverage | direction acc (majority) | passes |", "|---|---|---|---|---|---|---|---|---|---|"]
        for m, s in res["targets"][t].items():
            L.append(f"| {m} | {s['n']} | {s['mae']:.4f} | {s['rel_mae_vs_rw']:.3f} | {s['years_better_than_rw']}/{s['years']} | "
                     f"{fx(s['p_one_sided_better'])} | {fx(s.get('p_holm'))} | {s['coverage80']:.3f} | {fx(s['directional_acc'], 3)} "
                     f"({s['always_up_acc']:.3f}) | {'**yes**' if s.get('passes') else 'no'} |")
        L.append("")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"), stats["rows"], stats["firms"])


if __name__ == "__main__":
    main()
