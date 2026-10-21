#!/usr/bin/env python3
"""Validate IEX-derived month-end closes against the official previous-day close in SEC fails-to-deliver data.
For each cached IEX month-end d: FTD rows with the first settlement date after d carry close(d). Writes aggregates
only (no prices) to reports/iex_hist_validation_<today>.json."""
import json, sys
from datetime import date
from pathlib import Path
from statistics import median
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.prices import iex_hist, sec_ftd, equity_panel as EP


def q(xs, p):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def main():
    days = [d for d in iex_hist.cached_days() if EP._is_month_end(d)]
    ftd = sec_ftd.closes_for_months({d[:7] for d in days})
    settles = sorted(ftd)
    per_day, allerr, buckets = [], [], {"trades<20": [], "20-199": [], ">=200": []}
    for d in days:
        nxt = [s for s in settles if s > d][:1]
        if not nxt:
            continue
        f = ftd[nxt[0]]; bars = iex_hist.load_day(d)
        errs = []
        for s, b in bars.items():
            if s in f and f[s] > 1:
                e = b["close"] / f[s] - 1
                errs.append(abs(e)); allerr.append(abs(e))
                k = "trades<20" if b["trades"] < 20 else ("20-199" if b["trades"] < 200 else ">=200")
                buckets[k].append(abs(e))
        if errs:
            per_day.append({"iex_day": d, "ftd_settle": nxt[0], "matched": len(errs), "iex_symbols": len(bars),
                            "median_abs_err": median(errs), "p90_abs_err": q(errs, .9), "share_within_0p5pct": sum(e < .005 for e in errs) / len(errs)})
    out = {"generated": date.today().isoformat(), "days": len(per_day), "matched_total": len(allerr),
           "median_abs_err": median(allerr) if allerr else None, "p90_abs_err": q(allerr, .9), "p99_abs_err": q(allerr, .99),
           "share_within_0p5pct": sum(e < .005 for e in allerr) / len(allerr) if allerr else None,
           "share_within_2pct": sum(e < .02 for e in allerr) / len(allerr) if allerr else None,
           "by_liquidity": {k: {"n": len(v), "median": median(v) if v else None, "p90": q(v, .9), "within_0p5pct": (sum(e < .005 for e in v) / len(v)) if v else None} for k, v in buckets.items()},
           "per_day": per_day,
           "note": "aggregates only; IEX close = last IEX regular-session trade; FTD price = official previous-day close per SEC"}
    p = ROOT / f"reports/iex_hist_validation_{date.today().isoformat()}.json"
    p.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "per_day"}, indent=1))


if __name__ == "__main__":
    main()
