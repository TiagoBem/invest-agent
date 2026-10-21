#!/usr/bin/env python3
"""Red team for DFCAL (read-only on the stored cases; no new trials). Writes reports/dfcal_redteam_2026-10-21.{json,md}."""
import gzip, json, sys
from statistics import fmean
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.studies import daily_rules_backtest as B

res = json.loads((ROOT / "reports/study_DFCAL_2026-10-21.json").read_text())
D = json.load(gzip.open(res["store"], "rt"))
FX, R = D["fx"], D["rates"]
out = {}
out["pit_violations"] = {"fx": sum(not (c["max_input_date"] < c["as_of"] < c["y_date"] <= c["ev"] <= B.DEV_EVAL_TO) for c in FX),
                         "rates": sum(not (c["max_input_date"] < c["as_of"] <= c["y_date"] <= c["ev"] <= B.DEV_EVAL_TO) for c in R)}
out["rates_same_day_outcome"] = sum(c["y_date"] == c["as_of"] for c in R)


def fxs(C):
    return {"n": len(C), "cov": fmean(c["cov_m"] for c in C), "is_diff": fmean(c["is_m"] - c["is_b"] for c in C)}


def rs(C):
    return {"n": len(C), "brier_diff": fmean(c["brier_m"] - c["brier_b"] for c in C), "hit": fmean(c["hit"] for c in C)}


out["nonoverlap_every_22nd"] = {"fx": fxs(FX[::22]), "rates": rs(R[::22])}
out["halves"] = {"fx": {"1999-2011": fxs([c for c in FX if c["as_of"] < "2012"]), "2012-2024": fxs([c for c in FX if c["as_of"] >= "2012"])},
                 "rates": {"1990-2007": rs([c for c in R if c["as_of"] < "2008"]), "2008-2024": rs([c for c in R if c["as_of"] >= "2008"])}}
sds = sorted(c["sd"] for c in FX)
t1, t2 = sds[len(sds) // 3], sds[2 * len(sds) // 3]
out["fx_vol_terciles"] = {"low": fxs([c for c in FX if c["sd"] < t1]), "mid": fxs([c for c in FX if t1 <= c["sd"] < t2]), "high": fxs([c for c in FX if c["sd"] >= t2])}
out["rates_extreme_p"] = {"p>=0.7": rs([c for c in R if c["p"] >= 0.7]), "p<=0.3": rs([c for c in R if c["p"] <= 0.3])}
out["rates_constant_hit_rate_diagnostic"] = "a constant p equal to the in-sample hit rate is NOT a trial (look-ahead); shown only to size the drift effect: " + \
    f"{fmean(((fmean(c['hit'] for c in R)) - c['hit']) ** 2 for c in R) - 0.25:+.4f} vs coin"
v = []
v.append("FX: PIT ok" if not out["pit_violations"]["fx"] else "FX: PIT VIOLATIONS")
v.append("rates: PIT ok" if not out["pit_violations"]["rates"] else "rates: PIT VIOLATIONS")
v.append(f"FX passes in both halves on interval score: {all(h['is_diff'] < 0 for h in out['halves']['fx'].values())}; "
         f"coverage high-vol tercile {out['fx_vol_terciles']['high']['cov']:.3f}")
v.append(f"rates worse than coin in both halves: {all(h['brier_diff'] > 0 for h in out['halves']['rates'].values())}")
out["summary"] = v
(ROOT / "reports/dfcal_redteam_2026-10-21.json").write_text(json.dumps(out, indent=1))
L = ["# DFCAL red team (21 Oct 2026)", "", "Read-only on stored cases; no new trials.", ""] + [f"- {x}" for x in v] + ["", "```", json.dumps(out, indent=1), "```"]
(ROOT / "reports/dfcal_redteam_2026-10-21.md").write_text("\n".join(L) + "\n")
print("\n".join(v)); print(json.dumps({k: out[k] for k in ("nonoverlap_every_22nd", "halves", "fx_vol_terciles", "rates_extreme_p", "rates_same_day_outcome")}, indent=0))
