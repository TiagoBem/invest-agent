#!/usr/bin/env python3
"""Render reports/cot_batch_2026-10-21.md and reports/cot_redteam_2026-10-21.md from the JSON outputs (no computation)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = json.loads((ROOT / "reports/cot_batch_2026-10-21.json").read_text())
RT = json.loads((ROOT / "reports/cot_redteam_2026-10-21.json").read_text())
V = json.loads(Path("/workspace/data-cache/cftc/parsed/validation__2026-10-21_r2.json").read_text())


def pct(x): return "n/a" if x is None else f"{100 * x:+.2f}%"
def f3(x): return "n/a" if x is None else f"{x:.3f}"


L = ["# COT batch 1 — CFTC Commitments of Traders positioning research (21 Oct 2026)", "",
     "Data: CFTC historical compressed files (public domain; 66 files, one GET each, vintage 2026-10-21, sha256 in "
     "`/workspace/data-cache/cftc/manifest.jsonl`; summary `reports/data_vintages/cftc_cot_2026-10-21.json`). "
     "Pre-registered before any signal was computed (`studies/hypotheses/registry.jsonl`, plan COT1-2026-10-21, 68 trials). "
     f"Point-in-time: {B['pit']['checks']:,} availability/price assertions, {B['pit']['violations']} violations. "
     "Development sample: decisions 2001-01..2024-09; locked holdout 2024-10..2026-09 never built into a panel.", "",
     "**Prices are proxies:** FX = ECB reference rates + BIS policy-rate carry (futures proxy); Treasuries = YIELD-CHANGE PROXY "
     "(synthetic par bonds 2/5/7/20Y minus 3M bill); commodities = EIA SPOT (no roll yield; WTI −$37 on 2020-04-20 dropped). "
     "Positions are vol-targeted (10%/yr per market, cap 3x) and equally weighted; costs per family in the plan.", "",
     "## Validation of the COT store", "", "| report | rows | markets | first | last | duplicates | OI identity fails | negative values |",
     "|---|---|---|---|---|---|---|---|"]
for k, v in V.items():
    L.append(f"| {k} | {v['rows']:,} | {v['markets']} | {v['first']} | {v['last']} | {v['duplicates']} | {v['oi_identity_fail']} | {v['negative_values']} |")
L += ["", "OI identity: long side (and short side) of all categories incl. spreading = open interest within 0.1%. All 239 failures are in "
      "futures+options combined reports (max error 0.42%; cause not verified, plausibly delta-adjusted option rounding). Negative position values (69 rows) "
      "touch the 13 research markets only in 1987–1989, outside every window used (signals use at most 5 years before 2001). Weekly gaps exist for markets that stop/start "
      "trading; the 13 research markets have at most holiday gaps (and NZD/AUD gaps in 2001–2005 when below reporting thresholds).", "",
      "## Results (development sample, after costs)", ""]
for fam, fr in B["families"].items():
    L += [f"### {fam}: {', '.join(fr['markets'])} — {fr['weeks']} weeks {fr['window'][0]}..{fr['window'][1]}",
          f"Baselines: buy-and-hold {pct(fr['buy_hold']['ann'])}/yr (Sharpe {fr['buy_hold']['sharpe']:.2f}); price momentum 12w, h=4 "
          f"{pct(fr['price_mom_h4']['ann'])}/yr (Sharpe {fr['price_mom_h4']['sharpe']:.2f}). White RC p={f3(fr['white_rc']['p_value'])}, "
          f"SPA p={f3(fr['hansen_spa']['p_c'])}.", "",
          "| hypothesis | WF active/yr (CI90) | stress | DSR | best RW p | alpha t vs price mom | WF 2006-08 / 09-16 / 17-24 | eligible |",
          "|---|---|---|---|---|---|---|---|"]
    for h, x in fr["hypotheses"].items():
        if "vol_forecast" in x:
            vf = x["vol_forecast"]
            L.append(f"| {h} (vol forecast) | rel MAE {vf['rel_mae']:.3f} vs trailing vol | DM t {vf['dm_t']:.2f} | — | Holm p {f3(vf['p_holm'])} | — | — | {'yes' if vf['passes'] else 'no'} |")
            continue
        s = x["subperiods_wf"]
        L.append(f"| {h} | {pct(x['wf_active_ann'])} ({pct(x['wf_ci90'][0])}, {pct(x['wf_ci90'][1])}) | {pct(x['wf_stress_ann'])} | {f3(x['dsr'])} | "
                 f"{f3(x['rw_p_best'])} | {x['alpha_vs_pmom']['t']:.2f} | {pct(s['2001-08'])} / {pct(s['2009-16'])} / {pct(s['2017-24'])} | {'**yes**' if x['eligible'] else 'no'} |")
    L.append("")
L += ["Walk-forward OOS starts 2006 (260-week minimum training). Full trial table with every grid point: `reports/cot_batch_2026-10-21.json`.", "",
      "## Red team (independent adversarial pass, `reports/cot_redteam_2026-10-21.md`)", "",
      "- **Look-ahead found in COT6 (TFF):** TFF history before 2010-07-20 was backcast and only published 2010-12-03, with LATER trader "
      "classifications. COT6 v1 used it on the normal schedule. Re-run as COT6R (registered, 4 trials, original records kept): "
      f"rates WF {pct(RT['cot6r']['H-COT6R-rates']['wf_active_ann'])} (CI90 {pct(RT['cot6r']['H-COT6R-rates']['wf_ci90'][0])}…{pct(RT['cot6r']['H-COT6R-rates']['wf_ci90'][1])}), "
      f"DSR {f3(RT['cot6r']['H-COT6R-rates']['dsr'])}, RW p {f3(RT['cot6r']['H-COT6R-rates']['rw_p_best'])}; v1 was +1.70%, DSR 0.497.",
      "- Rank-IC diagnostics in the v1 JSON used a Spearman that ranked ties by input order (wrong for discrete signals); corrected ICs are in the red-team JSON. "
      "Gates never used IC.", "",
      "## Verdict", "", "**0 of 21 hypotheses eligible.** No COT strategy passes Romano-Wolf p<0.05 or DSR ≥ 0.95. Contrarian-at-extremes and "
      "hedger signals lose money in FX (−0.3…−1.1%/yr WF); positioning-trend loses after costs everywhere; the COT filter does not improve price "
      "momentum; the crowding filter on FX carry adds ~0; crowding does not improve volatility forecasts. The only positive candidate, asset managers "
      "vs leveraged funds in Treasuries (COT6R-rates, +1.1%/yr WF), is not significant, concentrated in 2017–2022 and in the 10Y note, and its "
      "block-shuffle placebo p is 0.10.", ""]
(ROOT / "reports/cot_batch_2026-10-21.md").write_text("\n".join(L) + "\n")

L = ["# Red team — COT batch 1 (21 Oct 2026)", "", "Separate script (`scripts/cot_redteam.py`) whose job is to refute the batch-1 results. Diagnostics "
     "below are not selection steps and are not recorded as trials; COT6R grid points are recorded (4 trials).",
     f"PIT assertions in this pass: {RT['pit']['checks']:,}, violations {RT['pit']['violations']}.", "",
     "## 1. Look-ahead", "", "- TFF/Disaggregated backcast history (2006-06..2010-07 / 2009-09) was not public in real time and uses later "
     "classifications. Fixed in `agent/cot/calendar.available_utc_report` + `Panel(extra_report=...)` (no TFF signal before 2010-12-03).",
     "- Legacy COT files are the CURRENT versions: CFTC corrections to past weeks are not tracked by vintage (only one vintage collected). Residual risk.",
     "- Treasury/EIA prices: signals use prices dated strictly before the execution date (asserted).", "", "## 2. COT6R (corrected re-run)", "",
     "| hypothesis | first signal | WF active/yr (CI90) | stress | DSR | RW p | alpha t vs price mom | alpha vs buy-hold (t) | eligible |", "|---|---|---|---|---|---|---|---|---|"]
for h, v in RT["cot6r"].items():
    L.append(f"| {h} | {v['first_active_week']} | {pct(v['wf_active_ann'])} ({pct(v['wf_ci90'][0])}, {pct(v['wf_ci90'][1])}) | {pct(v['wf_stress_ann'])} | {f3(v['dsr'])} | "
             f"{f3(v['rw_p_best'])} | {v['alpha_vs_pmom_t']:.2f} | {pct(v['alpha_vs_buyhold']['alpha_ann'])} ({v['alpha_vs_buyhold']['t']:.2f}) | {'yes' if v['eligible'] else 'no'} |")
L += ["", "## 3. Adversarial checks (best grid point, full development sample)", ""]
for h, c in RT["checks"].items():
    L.append(f"### {h}")
    L.append(f"- base {pct(c['base_ann'])}/yr; " + "; ".join(f"{k.replace('_ann', '')} {pct(v)}" for k, v in c.items() if k.endswith("_ann") and k != "base_ann" and not isinstance(v, dict)))
    if "placebo_block_shuffle" in c:
        p = c["placebo_block_shuffle"]
        L.append(f"- block-shuffle placebo (52-week blocks, {p['n']} draws): p = {p['p_ge_actual']:.3f}; null mean {pct(p['null_mean'])}, null 95th pct {pct(p['null_p95'])}")
        L.append(f"- alpha vs buy-and-hold t = {c['alpha_vs_buyhold']['t']:.2f}, beta {c['alpha_vs_buyhold']['beta']:.3f}")
        L.append("- per market: " + ", ".join(f"{k} {pct(v)}" for k, v in c["per_market_ann"].items()))
        L.append("- leave one out: " + ", ".join(f"−{k} {pct(v)}" for k, v in c["leave_one_out_ann"].items()))
    L.append(f"- share of active years positive: {f3(c['share_positive_years'])}; by year: " + ", ".join(f"{y} {100 * v:+.1f}" for y, v in c["by_year_ann"].items() if v))
    L.append("")
L += ["## 4. Rank-IC (tie-corrected Spearman, pooled per year, signal vs next-week return)", "", "| hypothesis | mean yearly IC | share of years > 0 |", "|---|---|---|"]
for h, v in RT["ic_corrected"].items():
    L.append(f"| {h} | {f3(v['mean'])} | {f3(v['share_pos'])} |")
L += ["", "Positive rank-IC with negative mean returns (e.g. COT1-fx) means the contrarian signal is right more often than wrong in rank terms "
      "but loses on average: small frequent gains, large losses (skew). Mean returns decide; rank-IC is descriptive only.", "",
      "## Conclusion", "", "Nothing survives. COT6R-rates is the only result worth monitoring: it is not significant, depends on 2017–2022 and on the "
      "10Y note, and does not beat a block-shuffle placebo at 5%. Next step if pursued: an independent replication on another universe "
      "(e.g. TFF equity-index futures with JKP monthly market returns) registered in advance — not a re-tune."]
(ROOT / "reports/cot_redteam_2026-10-21.md").write_text("\n".join(L) + "\n")
print("ok")
