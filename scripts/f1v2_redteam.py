#!/usr/bin/env python3
"""Red team for F1v2 (rule in plan F1V2-2026-10-21; written before the run; uncounted diagnostics):
 P1 placebo: NT flags permuted across firms within each origin year (seed 11, 20 draws) -> V2 rel MAE vs M3;
 P2 subperiods 2013-17 / 2018-23 (point and interval score); P3 point gain on NT rows vs non-NT rows;
 P4 coverage of conditional intervals by size tercile and min/max by year; P5 conditional vs pooled past-OOS quantiles."""
import gzip, json, random, subprocess, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.studies import fundamental_v2 as V, nt_filings as NT, restatements as RS
from agent.studies.interval_flag import iscore
from scripts.study_f1v2 import F1, run_all


def rel(F, sel=lambda f: True):
    fs = [f for f in F if f["Y"] in V.TEST_YEARS and sel(f)]
    return sum(abs(f["y"] - f["v2"]) for f in fs) / sum(abs(f["y"] - f["m3"]) for f in fs) if fs else None


def main():
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    Fr, Fe, Ir, Ie = run_all()
    rows = [json.loads(l) for l in gzip.open(F1, "rt")]
    nt, am = NT.load(), RS.amendment_dates()
    rng = random.Random(11); plac = []
    ntset = {(r["cik"], r["origin"]): NT.nt_before(nt, r["cik"], r["origin"]) for r in rows}
    byY = defaultdict(list)
    for k in ntset:
        byY[k[1][:4]].append(k)
    for _ in range(20):
        perm = {}
        for Y, ks in byY.items():
            vals = [ntset[k] for k in ks]; rng.shuffle(vals); perm.update(zip(ks, vals))
        fake = {}
        for (c, o), v in perm.items():
            if v:
                fake.setdefault(c, []).append(o)          # flag True iff an "NT" dated 1 day before origin
        fake = {c: sorted(str(V_) for V_ in [__import__("datetime").date.fromisoformat(o) - __import__("datetime").timedelta(1) for o in os]) for c, os in fake.items()}
        plac.append(rel(V.forecasts(rows, "rev", fake, am)))
    sub = {}
    for lo, hi in ((2013, 2017), (2018, 2023)):
        s = lambda f: lo <= f["Y"] <= hi  # noqa: E731
        sub[f"{lo}-{hi}"] = {"rel_mae": rel(Fr, s),
                             "rev_int_score_cond_minus_base": fmean(iscore(f["y"], f["lo_c"], f["hi_c"]) - iscore(f["y"], f["lo_b"], f["hi_b"]) for f in Ir if s(f)),
                             "eps_int_score_cond_minus_base": fmean(iscore(f["y"], f["lo_c"], f["hi_c"]) - iscore(f["y"], f["lo_b"], f["hi_b"]) for f in Ie if s(f))}
    cov = {}
    for name, I in (("rev", Ir), ("eps", Ie)):
        sz = sorted(f["size"] for f in I if f["size"] is not None); c1, c2 = sz[len(sz) // 3], sz[2 * len(sz) // 3]
        t = lambda s: "missing" if s is None else ("small" if s < c1 else "mid" if s < c2 else "large")  # noqa: E731
        g = defaultdict(list); y = defaultdict(list)
        for f in I:
            g[t(f["size"])].append(f["lo_c"] <= f["y"] <= f["hi_c"]); y[f["Y"]].append(f["lo_c"] <= f["y"] <= f["hi_c"])
        cov[name] = {"by_size": {k: fmean(v) for k, v in g.items()}, "year_min": min(fmean(v) for v in y.values()), "year_max": max(fmean(v) for v in y.values()),
                     "score_cond": fmean(iscore(f["y"], f["lo_c"], f["hi_c"]) for f in I), "score_pooled_oos": fmean(iscore(f["y"], f["lo_p"], f["hi_p"]) for f in I)}
    out = {"P1_placebo_rel_mae": {"actual": rel(Fr), "placebo_mean": fmean(plac), "placebo_min": min(plac), "share_placebo_le_actual": fmean(p <= rel(Fr) for p in plac)},
           "P2_subperiods": sub, "P3_nt_rows": rel(Fr, lambda f: f["nt"]), "P3_non_nt_rows": rel(Fr, lambda f: not f["nt"]),
           "P3_n_nt": sum(1 for f in Fr if f["nt"] and f["Y"] in V.TEST_YEARS), "P4_P5": cov}
    p = ROOT / "reports/f1v2_redteam_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(out, indent=1))
    P1 = out["P1_placebo_rel_mae"]
    L = [f"# Red team — F1v2 ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. Uncounted diagnostics; rule fixed in the plan before the run.", "",
         "```", __doc__.strip(), "```", "",
         f"- P1 placebo (NT flags permuted within origin year, 20 draws): actual rel MAE {P1['actual']:.4f}; placebo mean {P1['placebo_mean']:.4f}, "
         f"best {P1['placebo_min']:.4f}; share of placebos ≤ actual {P1['share_placebo_le_actual']:.2f}",
         "- P2 subperiods: " + "; ".join(f"{k}: rel MAE {v['rel_mae']:.4f}, Δ interval score rev {v['rev_int_score_cond_minus_base']:+.4f}, eps {v['eps_int_score_cond_minus_base']:+.4f}" for k, v in sub.items()),
         f"- P3 point gain: NT rows rel MAE {out['P3_nt_rows']:.4f} (n {out['P3_n_nt']}); non-NT rows {out['P3_non_nt_rows']:.4f}"]
    for k, c in cov.items():
        L.append(f"- P4/P5 {k}: conditional coverage by size {', '.join(f'{a} {100 * b:.1f}%' for a, b in c['by_size'].items())}; by year {100 * c['year_min']:.1f}–{100 * c['year_max']:.1f}%; "
                 f"score conditional {c['score_cond']:.4f} vs pooled past-OOS {c['score_pooled_oos']:.4f}")
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p)


if __name__ == "__main__":
    main()
