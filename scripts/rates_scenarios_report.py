#!/usr/bin/env python3
"""Rate-scenario report from the pinned official Treasury snapshot of a daily run (deterministic, no LLM).
usage: scripts/rates_scenarios_report.py --as-of YYYY-MM-DD [--base-dir DIR]  -> reports/rates_scenarios_<date>.md"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.adapters import treasury as T  # noqa: E402
from agent.analytics import rates_scenarios as RS  # noqa: E402
from agent.snapshots import SnapshotStore  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--base-dir", default=str(ROOT))
    a = ap.parse_args(argv)
    base = Path(a.base_dir).resolve()
    inp = json.loads((base / "daily" / a.as_of / "inputs.json").read_text())
    st = SnapshotStore(base)
    e = st.get(inp["snapshots"]["treasury"]["snapshot_id"])
    obs = [o for o in T.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"]) if o.value is not None]
    last = max(o.observation_time[:10] for o in obs)
    curve = {o.series_id.split(":")[-1]: o.value / 100 for o in obs if o.observation_time[:10] == last}
    tm, mm = RS.tenor_metrics(curve), RS.mandate_metrics(curve)
    pct = lambda x: f"{x * 100:+.2f}%"  # noqa: E731
    L = [f"# Rate scenarios on the official US Treasury par curve ({last})", "",
         f"Source: U.S. Department of the Treasury, daily par yield curve (snapshot `{e['snapshot_id']}`, retrieved "
         f"{e['retrieved_at_utc']}). Information cutoff of the daily run: {inp['information_cutoff']}.", "",
         "Deterministic bond maths on official data (exact repricing of par bonds; bills approximated). These are "
         "**sensitivities, not forecasts**; no view on the direction of rates is expressed.", "",
         "## Per tenor", "", "| Tenor | Par yield | Mod. duration | DV01 per 100 | 1y carry breakeven (bp) | +100bp | −100bp | bear steepener | bull flattener |",
         "|---|---|---|---|---|---|---|---|---|"]
    for t in sorted(tm, key=lambda k: tm[k]["years"]):
        m = tm[t]; s = m["scenario_price_change"]
        be = f"{m['one_year_carry_breakeven_bp']:.0f}" if m["one_year_carry_breakeven_bp"] else "n/a (bill)"
        L.append(f"| {t} | {m['yield'] * 100:.2f}% | {m['mod_duration']:.2f} | {m['dv01_per_100']:.4f} | {be} | "
                 f"{pct(s['parallel_up_100bp'])} | {pct(s['parallel_down_100bp'])} | {pct(s['bear_steepener_10y_plus_50bp'])} | "
                 f"{pct(s['bull_flattener_long_minus_50bp'])} |")
    L += ["", "## Model portfolios on generic mandates (labelled models — NOT Tiago's holdings, no personal sizing)", "",
          "| Model | Yield | Mod. duration | +100bp | −100bp | +50bp | bear steepener | bull flattener |", "|---|---|---|---|---|---|---|---|"]
    for mid, m in mm.items():
        if m["status"] != "ok":
            L.append(f"| {m['label']} | unavailable (missing {', '.join(m['missing'])}) | | | | | | |")
            continue
        s = m["scenario_price_change"]
        L.append(f"| {m['label']} | {m['yield'] * 100:.2f}% | {m['mod_duration']:.2f} | {pct(s['parallel_up_100bp'])} | "
                 f"{pct(s['parallel_down_100bp'])} | {pct(s['parallel_up_50bp'])} | {pct(s['bear_steepener_10y_plus_50bp'])} | "
                 f"{pct(s['bull_flattener_long_minus_50bp'])} |")
    L += ["", "## What this supports and what it does not", "",
          "- Supports: how much each tenor/model loses or gains under stated instantaneous shocks; how large a parallel "
          "rise would offset one year of coupon income (first-order).",
          "- Does not support: any expectation about future yields, relative value vs other assets (no validated prices "
          "for equities/credit), FX-hedged returns for a EUR investor (hedging costs not modelled), or personal suitability.",
          "- Assumptions: par bonds, semi-annual coupons, no roll-down, no reinvestment, no costs or taxes; slope "
          "scenarios: bear steepener = +50bp × min(T,10)/10; bull flattener = −50bp × min(T,30)/30.", ""]
    out = base / "reports" / f"rates_scenarios_{a.as_of}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(L))
    print(out)


if __name__ == "__main__":
    main()
