#!/usr/bin/env python3
"""Red team for H-RST (uncounted diagnostics; written after reading the H-RST result, so it can only weaken it):
 R1 size: difference within ln-size deciles (per year), then averaged; R2 excluding loss firms; R3 only 10-K/A filed in
 the 3 years before origin; R4 placebo: firms whose FIRST 10-K/A comes after the outcome filing (future amenders) vs never
 amended — if they also show larger errors, the effect is firm type, not information in the amendment; R5 subperiods."""
import gzip, json, subprocess, sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.studies import restatements as RS, surprise as SU
from agent.studies.fundamental_forecast import t_cdf

F1 = Path("/workspace/data-cache/sec/derived/f1_rows.jsonl.gz")


def tstat(d):
    n = len(d); mu = fmean(d); sd = (sum((v - mu) ** 2 for v in d) / (n - 1)) ** 0.5
    t = mu / (sd / n ** 0.5) if sd else 0.0
    return {"mean_diff": mu, "t": t, "p_one_sided": 1 - t_cdf(t, n - 1), "years": n, "years_pos": sum(v > 0 for v in d)}


def diff(items, grp, strata=None, years=range(2012, 2024)):
    """items: (Y, |e|, row); grp(row) -> True/False/None (None = excluded)."""
    by = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for Y, e, r in items:
        if Y not in years:
            continue
        g = grp(r)
        if g is None:
            continue
        by[Y][strata(r) if strata else 0][0 if g else 1].append(e)
    d = []
    for Y, st in sorted(by.items()):
        ds = [fmean(a) - fmean(b) for a, b in st.values() if len(a) >= 5 and len(b) >= 5]
        if ds:
            d.append(fmean(ds))
    return tstat(d)


def main():
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    f1 = [json.loads(l) for l in gzip.open(F1, "rt")]
    am = RS.amendment_dates()
    out = {}
    for tg in ("rev", "eps"):
        m3 = SU.oos_m3(f1, tg)
        items = [(Y, abs(y - yh), dict(r, _origin=o, _cik=c, _out=of)) for (c, o), (Y, y, yh, of, r) in m3.items()]
        sizes = defaultdict(list)
        for Y, _, r in items:
            if r.get("ln_size") is not None:
                sizes[Y].append(r["ln_size"])
        cuts = {Y: sorted(v)[::max(1, len(v) // 10)] for Y, v in sizes.items()}
        dec = lambda r: sum(r["ln_size"] >= c for c in cuts[int(r["_origin"][:4])]) if r.get("ln_size") is not None else -1  # noqa: E731
        prior = lambda r: any(d < r["_origin"] for d in am.get(r["_cik"], ()))  # noqa: E731
        o3 = lambda r: (date.fromisoformat(r["_origin"]) - timedelta(3 * 365)).isoformat()  # noqa: E731
        out[tg] = {
            "base": diff(items, prior),
            "R1_size_deciles": diff(items, prior, dec),
            "R2_ex_loss": diff(items, lambda r: None if r.get("loss") == 1.0 else prior(r)),
            "R3_last_3y": diff(items, lambda r: any(o3(r) <= d < r["_origin"] for d in am.get(r["_cik"], ()))),
            "R4_placebo_future_amenders": diff(items, lambda r: None if prior(r) else (True if any(d > r["_out"] for d in am.get(r["_cik"], ())) else (False if not am.get(r["_cik"]) else None))),
            "R5_2012_17": diff(items, prior, years=range(2012, 2018)), "R5_2018_23": diff(items, prior, years=range(2018, 2024))}
    p = ROOT / "reports/rst_redteam_2026-10-21"
    p.with_suffix(".json").write_text(json.dumps(out, indent=1))
    L = [f"# Red team — H-RST ({now[:10]})", "", f"Generated {now} (Lisbon), code `{code}`. Post hoc, uncounted.", "", "```", __doc__.strip(), "```", "",
         "| check | rev: diff (t, yrs+) | eps: diff (t, yrs+) |", "|---|---|---|"]
    for k in out["rev"]:
        f = lambda z: f"{z['mean_diff']:+.4f} (t {z['t']:.2f}, {z['years_pos']}/{z['years']})"  # noqa: E731
        L.append(f"| {k} | {f(out['rev'][k])} | {f(out['eps'][k])} |")
    L += ["", "Reading: if R1 (size-matched) and R4 (placebo) are both large, the 10-K/A flag mostly marks a firm type; it is then a risk/uncertainty "
          "flag for forecast intervals, not new information and not a return signal."]
    p.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(p)


if __name__ == "__main__":
    main()
