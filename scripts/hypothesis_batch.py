#!/usr/bin/env python3
"""Hypothesis batch 1 (standalone; not the daily routine).

  --register-only   pre-register specs + the evaluation plan in studies/hypotheses/registry.jsonl (no results)
  --run             run development trials, walk-forward, multiple testing, gates, holdout for survivors only
Outputs: reports/hypothesis_batch1_<date>.md / .json"""
import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.hypotheses import catalogue, runner  # noqa: E402
from agent.hypotheses.registry import HypothesisRegistry  # noqa: E402
from agent.studies import STUDIES_BASE  # noqa: E402

REG = STUDIES_BASE / "hypotheses" / "registry.jsonl"


def pct(x, n=2):
    return "n/a" if x is None else f"{100 * x:+.{n}f}%"


def f(x, n=2):
    return "n/a" if x is None else f"{x:.{n}f}"


def render(res, code, now):
    L = [f"# Hypothesis batch 1 — rates/duration and FX on official data ({now[:10]})", "",
         f"Generated {now} (Lisbon), code `{code}`. Standalone research (studies/); not the daily routine. "
         "**No result here is a recommendation**; nothing is invested. Returns are approximations (see method).", "",
         "## Method (pre-registered: `studies/hypotheses/registry.jsonl`, plan record)", ""]
    for k, v in res["plan"].items():
        L.append(f"- **{k}**: {v if not isinstance(v, (list, dict)) else json.dumps(v)}")
    L += ["- **data**: US Treasury par yields 1990–2026 (CC0); ECB reference rates 1999–2026; BIS policy rates (monthly).",
          "- **bond returns**: constant-maturity par-bond approximation `y0·Δt − D·Δy + ½·C·Δy²` (no roll-down, no index); cash = 3M bill.",
          "- **FX returns** (EUR investor): spot change vs ECB fix + policy-rate differential as deposit proxy (assumption-based availability).",
          "- **PIT**: signals for month m use completed returns to m−2 and levels at the second-to-last observation of m−1 (enforced by `View`).",
          "- **costs**: rates 2 bp per unit turnover (stress 10 bp); FX 3 bp (stress 15 bp). No taxes; no financing spread.", ""]
    for fam, fr in res["families"].items():
        b = fr["bench_dev"]
        L += [f"## Family `{fam}` — {fr['n_trials']} trials, development {fr['window'][0]}..{fr['window'][1]}", "",
              f"Benchmark `{fr['benchmark']}`: ann. return {pct(b['ann_return'])}, Sharpe {f(b['sharpe'])}, max DD {pct(b['max_drawdown'], 1)}.",
              f"White Reality Check p = {f(fr['white_rc']['p_value'], 3)}; Hansen SPA p (consistent) = {f(fr['hansen_spa']['p_c'], 3)} "
              f"(lower {f(fr['hansen_spa']['p_l'], 3)}, upper {f(fr['hansen_spa']['p_u'], 3)}); stationary bootstrap, mean block 6, "
              f"{fr['hansen_spa']['n_boot']} draws.", "",
              "| trial | params | ann. net | Sharpe | active vs bench (ann.) | IR | max DD | turnover/yr | stress active | RW adj. p |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for t in fr["trials"]:
            m = t["metrics"]
            L.append(f"| {t['hid']} | {json.dumps(t['params'])} | {pct(m['ann_return'])} | {f(m['sharpe'])} | {pct(m['active_ann'])} | "
                     f"{f(m['info_ratio'])} | {pct(m['max_drawdown'], 1)} | {f(m['turnover_ann'], 1)} | {pct(m['stress_active_ann'])} | "
                     f"{f(t['rw']['p_adj'], 3)} |")
        L.append("")
    L += ["## Walk-forward out-of-sample (development period) and gates", "",
          "| hypothesis | WF window | active ann. (CI90) | stress active | Sharpe | IR | DSR | RW p | hit 1m/3m/12m | rising / falling-rate regime active | survivor |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for h, r in res["hypotheses"].items():
        w, ci, rg, hh = r["wf"], r["wf_active_ann_ci90"], r["regimes"], r["hit_by_horizon"]
        L.append(f"| {h} | {r['wf_window'][0]}..{r['wf_window'][1]} | {pct(w['active_ann'])} ({pct(ci[0])}, {pct(ci[1])}) | "
                 f"{pct(r['wf_stress_active_ann'])} | {f(w['sharpe'])} | {f(w['info_ratio'])} | {f(r['dsr'].get('dsr'), 3)} | "
                 f"{f(r['rw_p_adj_best'], 3)} | {f(hh['1m'])}/{f(hh['3m'])}/{f(hh['12m'])} | "
                 f"{pct(rg['rising']['active_ann'])} / {pct(rg['falling']['active_ann'])} | {'yes' if r['survivor'] else 'no'} |")
    L += ["", f"Locked-holdout touches: {len(res['holdout_touches'])} ({', '.join(res['holdout_touches']) or 'none — no hypothesis passed the development gates'}).", ""]
    for h, r in res["hypotheses"].items():
        if r["holdout"]:
            hm = r["holdout"]["metrics"]
            L.append(f"- {h} holdout: active {pct(hm['active_ann'])}, max DD {pct(hm['max_drawdown'], 1)} → {'PASS' if r['holdout']['passed'] else 'FAIL'}")
    L += ["", "## Decision engine", "", f"**{res['decision']['overall']}**", "",
          "| rank | candidate | decision | expected active ann. CI90 | 12m scenario p5 / p50 / p95 | ES 5% (monthly) | max DD | data quality | failed gates |",
          "|---|---|---|---|---|---|---|---|---|"]
    for i, e in enumerate(res["decision"]["ranked"], 1):
        s = e["scenario_12m_active"]
        L.append(f"| {i} | {e['id']} | {e['decision']} | {pct(e['expected_active_ann_ci90'][0])} … {pct(e['expected_active_ann_ci90'][1])} | "
                 f"{pct(s['p05'])} / {pct(s['p50'])} / {pct(s['p95'])} | {pct(e['es_5pct_monthly'])} | {pct(e['max_drawdown'], 1)} | "
                 f"{e['data_quality']} | {', '.join(e['failed_gates']) or '—'} |")
    L += ["", "Ranges are bootstrap scenario ranges of past active returns, not forecasts or targets.", "",
          "## Blocked hypotheses (specs registered, not run)", ""]
    for s in catalogue.BLOCKED:
        L.append(f"- {s.hypothesis_id}: {s.thesis} — blocked by {', '.join(s.blocked_by)} ({s.notes or 'validated prices missing'})")
    return "\n".join(L) + "\n"


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--register-only", action="store_true")
    a.add_argument("--run", action="store_true")
    a.add_argument("--registry", default=str(REG))
    a.add_argument("--out-dir", default=str(ROOT / "reports"))
    x = a.parse_args(argv)
    reg = HypothesisRegistry(Path(x.registry))
    code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    if x.register_only:
        for s in catalogue.BATCH1 + catalogue.BLOCKED:
            reg.register(s)
        if not any(e["record_type"] == "plan" for e in reg.entries()):
            reg._append({"record_type": "plan", **runner.PLAN, "code_version": code,
                         "hypotheses": [s.hypothesis_id for s in catalogue.BATCH1],
                         "blocked": [s.hypothesis_id for s in catalogue.BLOCKED]})
        print(reg.counts())
        return 0
    if x.run:
        res = runner.run_batch(reg, catalogue.BATCH1, code, now[:7])
        out = Path(x.out_dir) / f"hypothesis_batch1_{now[:10]}"
        out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
        out.with_suffix(".md").write_text(render(res, code, now))
        print(out.with_suffix(".md"), reg.counts())
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
