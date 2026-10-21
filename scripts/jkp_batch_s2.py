#!/usr/bin/env python3
"""Batch S2 (J5, J7, J8): --register-only | --run."""
import argparse, json, math, subprocess, sys
from datetime import datetime
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.cot.research import nw_t
from agent.hypotheses import catalogue_s2 as C, jkp, metrics as MX, multiple_testing_v2 as MT
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE
from agent.studies.fundamental_forecast import ols

FIRST, LAST = "2005-01", "2023-12"


def unit_series(P, unit, theme):
    ms = P["months"]
    if unit == "dev_ex_us_ew":
        out = []
        for i in range(len(ms)):
            v = [P["ret"][f"{c}:{theme}"][i] for c in C.DEV_EX_US if f"{c}:{theme}" in P["ret"] and P["ret"][f"{c}:{theme}"][i] is not None]
            out.append(fmean(v) if len(v) >= 10 else None)
        return out
    return P["ret"].get(f"{unit}:{theme}", [None] * len(ms))


def main():
    a = argparse.ArgumentParser(); a.add_argument("--register-only", action="store_true"); a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(STUDIES_BASE / "hypotheses/registry.jsonl")); a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args()
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in C.J5 + C.J7 + C.J8:
            reg.register(s)
        if not any(e["record_type"] == "plan" and e.get("plan_id") == C.PLAN_S2["plan_id"] for e in reg.entries()):
            reg._append({"record_type": "plan", **C.PLAN_S2, "code_version": code})
        print(reg.counts()); return
    S = jkp.load()
    keys = [k for k in S if k.split(":")[1] in ("quality", "value", "momentum", "low_risk", "mkt")]
    P = jkp.panel(S, keys, first=FIRST)
    n = P["months"].index("2024-01")
    P = {"months": P["months"][:n], "ret": {k: v[:n] for k, v in P["ret"].items()}}      # sealed: holdout months dropped
    res = {"plan": C.PLAN_S2, "window": [P["months"][0], P["months"][-1]], "families": {}}
    for hid, theme in (("H-J5", "quality"), ("H-J7", "value")):
        rows = []
        for u in C.UNITS:
            s = unit_series(P, u, theme)
            v = [z for z in s if z is not None]
            lo, hi = MX.block_bootstrap_ci(v)
            r = {"unit": u, "months": len(v), "ann_net": fmean(v) * 12, "ci90": [lo * 12, hi * 12], "nw_t": nw_t(v, 6),
                 "sharpe": fmean(v) / pstdev(v) * 12 ** 0.5, "pre2014_ann": fmean([z for z, m in zip(s, P["months"]) if z is not None and m < "2014-07"]) * 12,
                 "post2014_ann": fmean([z for z, m in zip(s, P["months"]) if z is not None and m >= "2014-07"]) * 12}
            rows.append((r, s))
        common = [i for i in range(len(P["months"])) if all(s[i] is not None for _, s in rows)]
        rw = MT.romano_wolf([[s[i] for i in common] for _, s in rows], n_boot=2000, mean_block=6)
        for (r, _), w in zip(rows, rw):
            r["rw_p"] = w["p_adj"]
            reg.record_trial(hid, {"unit": r["unit"]}, r, code)
        pooled = next(r for r, _ in rows if r["unit"] == "dev_ex_us_ew")
        npos = sum(r["ann_net"] > 0 for r, _ in rows)
        ok = pooled["nw_t"] > 2 and pooled["rw_p"] < 0.05 and npos >= 6
        res["families"][hid] = {"units": [r for r, _ in rows], "rw_common_months": len(common), "positive_units": npos, "replicated": ok}
        reg.record_verdict(hid, "supported_in_development" if ok else "not_supported", {"pooled_t": pooled["nw_t"], "positive_units": npos})
    out8 = []
    for reg_ in ("usa", "world_ex_us", "emerging"):
        q, m = P["ret"][f"{reg_}:quality"], P["ret"][f"{reg_}:mkt"]
        for th in ("value", "momentum", "low_risk"):
            y = P["ret"][f"{reg_}:{th}"]
            idx = [i for i in range(len(y)) if None not in (y[i], q[i], m[i])]
            b = ols([[1.0, q[i], m[i]] for i in idx], [y[i] for i in idx])
            resid = [y[i] - b[1] * q[i] - b[2] * m[i] for i in idx]
            t = nw_t(resid, 6)
            out8.append({"region": reg_, "theme": th, "alpha_ann": fmean(resid) * 12, "beta_quality": b[1], "beta_mkt": b[2], "nw_t": t,
                         "p_two_sided": math.erfc(abs(t) / math.sqrt(2)), "months": len(idx)})
    o = sorted(range(len(out8)), key=lambda i: out8[i]["p_two_sided"]); prev = 0
    for r_, i in enumerate(o):
        prev = max(prev, min(1, (len(out8) - r_) * out8[i]["p_two_sided"])); out8[i]["p_holm"] = prev
    for r in out8:
        r["passes"] = r["p_holm"] < 0.05 and r["alpha_ann"] > 0
        reg.record_trial("H-J8", {"region": r["region"], "theme": r["theme"]}, r, code)
    reg.record_verdict("H-J8", "supported_in_development" if any(r["passes"] for r in out8) else "not_supported",
                       {"passing": [f"{r['region']}:{r['theme']}" for r in out8 if r["passes"]]})
    res["families"]["H-J8"] = out8
    p = Path(x.out_dir) / "jkp_batch_S2_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(res, indent=1))
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    L = [f"# Batch S2 — JKP replication and incremental information ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. JKP vintage 2026-10-20 "
         f"(CC BY-NC 4.0), net of theme running costs. Window {res['window'][0]}..{res['window'][1]}; holdout 2024-01..2025-12 untouched.", ""]
    for hid, theme in (("H-J5", "quality"), ("H-J7", "value")):
        f = res["families"][hid]
        L += [f"## {hid} — {theme} outside the US, post-2005: **{'replicated' if f['replicated'] else 'NOT replicated'}** ({f['positive_units']}/9 units positive)", "",
              "| unit | months | ann net (CI90) | NW t | Sharpe | 2005-14H1 / 2014H2-23 | RW p |", "|---|---|---|---|---|---|---|"]
        for r in f["units"]:
            L.append(f"| {r['unit']} | {r['months']} | {pc(r['ann_net'])} ({pc(r['ci90'][0])}, {pc(r['ci90'][1])}) | {r['nw_t']:.2f} | {r['sharpe']:.2f} | {pc(r['pre2014_ann'])} / {pc(r['post2014_ann'])} | {r['rw_p']:.3f} |")
        L.append("")
    L += ["## H-J8 — spanning: alpha beyond quality + market", "", "| region | theme | alpha/yr | NW t | Holm p | beta quality | beta mkt | passes |", "|---|---|---|---|---|---|---|---|"]
    for r in out8:
        L.append(f"| {r['region']} | {r['theme']} | {pc(r['alpha_ann'])} | {r['nw_t']:.2f} | {r['p_holm']:.3f} | {r['beta_quality']:.2f} | {r['beta_mkt']:.2f} | {'**yes**' if r['passes'] else 'no'} |")
    L += ["", "Caveats: paper long-short portfolios (implementable returns lower); dev_ex_us_ew overlaps the non-US part of J1's 'developed' sample; "
          "RW computed on the months common to all 9 units (frontier from 2007)."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p, reg.counts())


if __name__ == "__main__":
    main()
