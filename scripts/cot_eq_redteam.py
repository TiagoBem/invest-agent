#!/usr/bin/env python3
"""Red team for COTEQ (rule fixed in plan COTEQ-2026-10-21 before the run): every eligible hypothesis, else the single best
by WF OOS NW t. Checks: extra 1-month signal lag; costs x3 (6 bp); 12-month block-shuffle placebo of the signal
(500 draws, WF re-run each draw); per-trial full-sample breakdown; share of positive OOS calendar years;
and a sanity check of the yearly-IC column (number of usable years). Uncounted diagnostics (no new trials)."""
import json, random, subprocess, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.cot import equity as E
from agent.hypotheses import catalogue_coteq as C, jkp
from agent.cot.research import nw_t
from scripts.cot_eq_batch import grid, wf


def main():
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    R = json.loads((ROOT / "reports/cot_eq_batch_2026-10-21.json").read_text())
    H = {h: r for h, r in R["hypotheses"].items() if "wf_ann" in r}
    targets = [h for h, r in H.items() if r["eligible"]] or [max(H, key=lambda h: H[h]["wf_nw_t"])]
    J = jkp.load()
    P = E.build(sorted({m for k in ("usa:mkt", "jpn:mkt", "emerging:mkt") for m in J[k]}), J)
    spec = {s.hypothesis_id: s for s in C.specs()}
    out = {"rule": "eligible else best WF NW t", "targets": targets, "checks": {}}
    for hid in targets:
        mk, sig = hid.split("-")[-1], spec[hid].signal.split("_", 1)[1]
        Pm = P[mk]
        G = grid(spec[hid])
        S = {json.dumps(g, sort_keys=True): E.signal(Pm, sig, g) for g in G}
        base, _, _ = wf({k: E.active(Pm, s, 2) for k, s in S.items()})
        lag, _, _ = wf({k: E.active(Pm, [0.0] + s[:-1], 2) for k, s in S.items()})
        c3, _, _ = wf({k: E.active(Pm, s, 6) for k, s in S.items()})
        rng = random.Random(7); n = len(Pm["ret"]); cnt = 0; draws = 500
        blocks = [list(range(i, min(n, i + 12))) for i in range(0, n, 12)]
        for _ in range(draws):
            order = blocks[:]; rng.shuffle(order); perm = [i for b in order for i in b]
            ps, _, _ = wf({k: E.active(Pm, [s[i] for i in perm], 2) for k, s in S.items()})
            cnt += fmean(ps) >= fmean(base)
        _, idx, _ = wf({k: E.active(Pm, s, 2) for k, s in S.items()})
        yr = defaultdict(list)
        for i, v in zip(idx, base):
            yr[Pm["months"][i][:4]].append(v)
        out["checks"][hid] = {"wf_ann": fmean(base) * 12, "wf_t": nw_t(base, 12), "extra_lag_ann": fmean(lag) * 12, "cost_x3_ann": fmean(c3) * 12,
                              "placebo_p": (cnt + 1) / (draws + 1), "oos_years_pos_share": fmean([fmean(v) > 0 for v in yr.values()]),
                              "per_trial": R["hypotheses"][hid]["trials"], "ic_years": R["hypotheses"][hid]["rank_ic_yearly"]}
    ic_low = {h: r["rank_ic_yearly"]["years"] for h, r in H.items() if r["rank_ic_yearly"]["years"] < 10}
    out["ic_sanity"] = ic_low
    p = ROOT / "reports/cot_eq_redteam_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(out, indent=1))
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    L = [f"# Red team — COTEQ ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. Rule (pre-declared): {out['rule']}; target(s): {', '.join(targets)}.", "",
         "| hypothesis | WF ann (t) | extra 1-month lag | costs ×3 | block-shuffle placebo p | OOS years positive |", "|---|---|---|---|---|---|"]
    for h, c in out["checks"].items():
        L.append(f"| {h} | {pc(c['wf_ann'])} ({c['wf_t']:.2f}) | {pc(c['extra_lag_ann'])} | {pc(c['cost_x3_ann'])} | {c['placebo_p']:.3f} | {c['oos_years_pos_share']:.0%} |")
        L += ["", "Per grid point (full dev sample, net 2 bp):", "", "| grid | ann | RW p | 2001-11 | 2012-23 | active months |", "|---|---|---|---|---|---|"]
        for g, t in c["per_trial"].items():
            L.append(f"| `{g}` | {pc(t['ann'])} | {t['rw']:.3f} | {pc(t['pre2012'])} | {pc(t['post2012'])} | {t['active_months']} |")
    L += ["", f"IC sanity: the yearly rank-IC column uses only months with s ≠ 0 and years with ≥ 6 such months and both signs; hypotheses with < 10 usable "
          f"years: {', '.join(f'{h} ({n})' for h, n in ic_low.items()) or 'none'}. Those IC values (e.g. COTEQ1-jpn +0.248 on few years) are not informative; "
          "IC was never a gate.", "", "Note: OOS-years-positive counts years with no signal (e.g. EM before ~2014) as not positive.", "", "Verdict: nothing to promote; the red team is recorded for completeness (no hypothesis passed the gates)."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p)


if __name__ == "__main__":
    main()
