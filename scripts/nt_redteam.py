#!/usr/bin/env python3
"""Red team for H-NT2 (rule in plan CALNT-2026-10-21; uncounted): N1 within ln-size deciles; N2 excluding loss firms;
N3 placebo: firms whose NT is filed AFTER the outcome (and none before the origin) vs never-NT firms; N4 subperiods."""
import gzip, json, subprocess, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.studies import nt_filings as NT, surprise as SU
from scripts.rst_redteam import tstat

F1 = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")


def diff(items, grp, strata=None, years=range(2012, 2024)):
    by = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for Y, e, r in items:
        g = grp(r) if Y in years else None
        if g is not None:
            by[Y][strata(r) if strata else 0][0 if g else 1].append(e)
    d = [fmean([fmean(a) - fmean(b) for a, b in st.values() if len(a) >= 3 and len(b) >= 3] or [0.0]) for _, st in sorted(by.items())]
    return tstat(d)


def main():
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    f1 = [json.loads(l) for l in gzip.open(F1, "rt")]
    nt = NT.load()
    out = {}
    for tg in ("rev", "eps"):
        m3 = SU.oos_m3(f1, tg)
        items = [(Y, y - yh, dict(r, _o=o, _c=c, _of=of)) for (c, o), (Y, y, yh, of, r) in m3.items()]
        sizes = defaultdict(list)
        for Y, _, r in items:
            if r.get("ln_size") is not None:
                sizes[Y].append(r["ln_size"])
        cuts = {Y: sorted(v)[::max(1, len(v) // 10)] for Y, v in sizes.items()}
        dec = lambda r: sum(r["ln_size"] >= c for c in cuts[int(r["_o"][:4])]) if r.get("ln_size") is not None else -1  # noqa: E731
        pri = lambda r: NT.nt_before(nt, r["_c"], r["_o"])  # noqa: E731
        fut = lambda r: None if pri(r) else (True if any(r["_of"] < d for d in nt.get(r["_c"], ())) else (False if not nt.get(r["_c"]) else None))  # noqa: E731
        out[tg] = {"base": diff(items, pri), "N1_size_deciles": diff(items, pri, dec), "N2_ex_loss": diff(items, lambda r: None if r.get("loss") == 1.0 else pri(r)),
                   "N3_placebo_future_nt": diff(items, fut), "N4_2012_17": diff(items, pri, years=range(2012, 2018)), "N4_2018_23": diff(items, pri, years=range(2018, 2024))}
    p = ROOT / "reports/nt_redteam_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(out, indent=1))
    L = [f"# Red team — H-NT2 ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. Uncounted diagnostics.", "", "```", __doc__.strip(), "```", "",
         "| check | rev: diff (t, yrs+) | eps: diff (t, yrs+) |", "|---|---|---|"]
    for k in out["rev"]:
        f = lambda z: f"{z['mean_diff']:+.4f} (t {z['t']:.2f}, {z['years_pos']}/{z['years']} yrs > 0)"  # noqa: E731
        L.append(f"| {k} | {f(out['rev'][k])} | {f(out['eps'][k])} |")
    L += ["", "Reading: the hypothesis predicts NEGATIVE differences. A placebo (N3) as negative as the base means the NT flag marks a firm type."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p)


if __name__ == "__main__":
    main()
