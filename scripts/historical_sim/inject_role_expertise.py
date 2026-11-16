"""Build short per-role injection briefs (≤800 words) from expertise/<ROLE>.md/.json.

python3 -m scripts.historical_sim.inject_role_expertise [--root lived|rule|<path>] [--max-words 800]

Writes <root>/expertise/INJECT_<ROLE>.md (ready for ORQ SendToAgent / bot memory) and
<root>/expertise/EXPERTISE_INDEX.md. Sends nothing; the ORQ does the delivery.
Run export_role_expertise first (this script re-runs it if a role json is missing).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

try:
    from .export_role_expertise import PIT_RULES, ROLE_TITLE, ROLES, LISBON, doctrine, pct, resolve_root
    from .export_role_expertise import main as export_main
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.historical_sim.export_role_expertise import (  # type: ignore
        PIT_RULES, ROLE_TITLE, ROLES, LISBON, doctrine, pct, resolve_root)
    from scripts.historical_sim.export_role_expertise import main as export_main  # type: ignore

try:
    from agent.debate.role_rules import rules_for
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from agent.debate.role_rules import rules_for  # type: ignore

MISSION = {
    "QNT": "Dás p(up) a partir de momentum/base rates. A tua arte: saber quando um sinal quantitativo NÃO tem edge e encolher para o base.",
    "MAC": "Dás p(up) a partir de transmissão macro (yields, CPI, FX). A tua arte: canais causais citados do pacote, sem narrativa pós-facto.",
    "ADV": "Atacas as propostas QNT/MAC. A tua arte: atacar a base de evidência (n, z, regime, calibração), não só a direcção.",
    "JUI": "Fechas M0_after a partir de M0_before + papéis. A tua arte: calibração (Brier), deferir ao base quando o debate não demonstrou edge.",
    "RSK": "Dimensionas (cap 3%/nome). A tua arte: tamanho proporcional a edge demonstrado, não a convicção.",
    "EXE": "Executas os pesos aprovados. A tua arte: turnover mínimo, no-trade bands, nunca improvisar em timeout.",
}


# D-141: how each role reads the packet v2 channels. Priors, not evidence; outside the lived word budget.
PACKET_V2 = {
    "QNT": "Curve slope (`ctx:curve:*` s2s10s, 3m10y, 63-day change) and FX-cross 20-day changes are quant inputs. Cite the ctx id; a PARTIAL or STALE block is a smaller size, not a filled number.",
    "MAC": "Transmission reads `ctx:policy:*` (EFFR, FOMC target, last change, 12-month count), the curve and `events_today` (`evt:fomc_target_change:*`, `evt:cpi_print:*`). CPI timing is the conservative month+2 rule, not the release minute.",
    "ADV": "Attack through `coverage`: a thesis that leans on an ABSENT, STALE, PARTIAL or OUT channel fails the source_real lens; a thesis sized on CFTC positioning alone fails correct (COT signals were rejected, D-051/D-058).",
    "JUI": "A lived day is COMPLETE only with a valid roles block and evidence ids printed in the packet; otherwise DEGRADED with the reason. Data gaps are coverage warnings, not failures (D-138 parity).",
    "RSK": "Positioning (`ctx:cot:*`) is descriptive context: it may shrink a size, never raise one. A day with STALE policy or curve data keeps the cap tight.",
    "EXE": "Packet v2 adds no execution input. A timeout or DEGRADED day is never improvised into an order.",
}


def packet_v2_section(role: str) -> str:
    return ("\n\n## Packet v2 (D-141, lived days after 2005-08-31; live packets carry comparable families: H.10/H.15, NY Fed, CFTC TFF)\n\n"
            "Channels: Treasury 3m/2y/10y/30y curve, ECB USDJPY/GBPUSD/USDCHF crosses, NY Fed EFFR and FOMC target, "
            "CFTC TFF positioning (from 2006-06), GDELT when loaded, `events_today`, and `coverage` "
            "(IN / PARTIAL / STALE / ABSENT / OUT). OUT in the lived window: Polymarket, X narrative, Time Machine "
            "5-minute pool, historical BEA/BLS calendars, SEC 8-K tags.\n\n- " + PACKET_V2[role] + "\n")


# D-143: the counterfactual backtest table, read from <root>/backtest/summary.json (written by
# `python3 -m scripts.historical_sim.backtest`). Each role reads the strategies it owns.
BACKTEST_FOCUS = {
    "QNT": ("ROLE_QNT", "ROLE_host_QNT", "BASE_M0", "BASE_M0_RECAL", "RULE_INRUN", "RULE_CONTROL"),
    "MAC": ("ROLE_MAC", "ROLE_host_MAC", "BASE_M0", "BASE_M0_RECAL", "RULE_INRUN", "RULE_CONTROL"),
    "ADV": ("BASE_M0", "BLEND_50", "ACTUAL_RECAL", "RULE_INRUN", "RULE_CONTROL", "ROLE_QNT", "ROLE_MAC"),
    "JUI": ("BASE_M0", "BLEND_50", "ACTUAL_RECAL", "BASE_M0_RECAL", "RULE_INRUN", "RULE_CONTROL"),
    "RSK": ("FLAT", "ACTUAL_HALF", "ACTUAL_RSK", "ACTUAL_CAP"),
    "EXE": ("FLAT", "ACTUAL_HALF", "ACTUAL_RSK", "ACTUAL_CAP"),
}
BACKTEST_USE = {
    "QNT": "If ROLE_QNT is not `better` than BASE_M0, a momentum tilt is a prior to shrink, not a thesis to size.",
    "MAC": "If ROLE_MAC is not `better` than BASE_M0, a macro channel needs a packet evidence id that the base rate lacks.",
    "ADV": "Attack any proposal whose strategy family is `worse` than BASE_M0 or RULE_CONTROL in this table.",
    "JUI": "When BASE_M0 or BLEND_50 is `better` on Brier, shrink M0_after toward M0_before; `not_demonstrated` is not edge. ACTUAL_RECAL replaces the actual probability only after it is `better` (|t| >= 2) and a decision-log entry promotes it.",
    "RSK": "Size from the P&L verdicts: a sizing variant that is `better` with |t| >= 2 may replace the default; otherwise keep the cap tight.",
    "EXE": "No sizing variant changes execution unless RSK adopts it; never improvise size from this table.",
}


def backtest_section(role: str, doc: dict | None) -> str:
    if not doc or not doc.get("summary"):
        return ""
    rows = (doc["summary"].get("ALL") or {})
    act = rows.get("ACTUAL")
    if not act:
        return ""
    out = ["", "", f"## Counterfactual backtest (D-143, {doc.get('n_outcomes')} scored outcomes settled "
           f"{doc.get('first_settle')} → {doc.get('last_settle')})", "",
           "Same as-of inputs, same revealed outcome; paired difference vs ACTUAL. `better`/`worse` only with "
           "|t| >= 2 and n >= 30, otherwise `not_demonstrated`. Tool-printed by `scripts/historical_sim/backtest.py`.", "",
           f"- ACTUAL: Brier {act['brier']:.4f}, P&L sum {act['pnl_sum']:+.5f}, hit {pct(act.get('hit_rate'))}"]
    for name in BACKTEST_FOCUS[role]:
        r = rows.get(name)
        if not r:
            continue
        tag = "" if r.get("leakage_free") else " [host-derived]"
        out.append(f"- {name}{tag} n={r['n']}: Brier {r['brier']:.4f} (d {r['d_brier_vs_actual']:+.5f}, t {r['t_brier']}, "
                   f"{r['brier_verdict']}); P&L d {r['d_pnl_vs_actual']:+.5f} (t {r['t_pnl']}, {r['pnl_verdict']})")
    out += ["", "- " + BACKTEST_USE[role]]
    return "\n".join(out) + "\n"


# D-144: standing base-rate rule with the tool-printed PIT base rate per series (summary.json "climatology").
BASE_RATE_USE = {
    "QNT": "No second channel and no `better` verdict: p(up) = base rate of the series, sized small.",
    "MAC": "A macro tilt away from the base rate cites an evidence id the base rate lacks; otherwise p(up) = base rate.",
    "ADV": "Attack any p away from the base rate that cites neither a second channel nor a `better` backtest verdict.",
    "JUI": "No thesis with a second channel or a demonstrated edge: close M0_after at the base rate, not 0.5. Judge Brier per question against the base rate (BSS), never one pooled number.",
    "RSK": "A p at the base rate is no edge: size at the floor or flat.",
    "EXE": "A day closed at the base rate carries no new exposure unless RSK prints a size.",
}


def base_rate_section(role: str, doc: dict | None) -> str:
    clim = (doc or {}).get("climatology") or {}
    rows = clim.get("series") or {}
    out = ["", "", "## Base rate (D-144)", "",
           "Without a second channel or a demonstrated edge, p(up) is the point-in-time base rate, not 0.5 "
           "(lived packet id `bt:climatology`)."]
    if rows:
        out.append("Tool-printed base rates (scored outcomes settled through " + str(clim.get("through")) + "): "
                   + "; ".join(f"{s} {r['base_rate_up']:.3f} (n={r['n']})" for s, r in sorted(rows.items())) + ".")
    out += ["", "- " + BASE_RATE_USE[role]]
    return "\n".join(out) + "\n"


# D-146: per-question BSS of the model-only questions and the combiner verdicts (backtest/brier_levers.json).
LEVERS_FOCUS = {
    "QNT": ("ust10y_vol_5d", "eurusd_vol_5d", "ust10y_band80", "eurusd_band80", "ust10y_dir_5d", "eurusd_dir_5d",
            "ust10y_dir_20d", "eurusd_dir_20d"),
    "MAC": ("fed_hike_20d_pool", "fed_cut_20d_pool", "fed_hike_20d", "fed_cut_20d", "cpi_yoy_up", "ust10y_dir_20d", "eurusd_dir_20d"),
    "ADV": ("ust10y_dir_5d", "eurusd_dir_5d", "ust10y_dir_20d", "eurusd_dir_20d", "fed_hike_20d", "fed_cut_20d"),
    "JUI": ("ust10y_vol_5d", "ust10y_band80", "fed_hike_20d_pool", "fed_cut_20d_pool", "cpi_yoy_up", "ust10y_dir_5d"),
    "RSK": ("ust10y_vol_5d", "eurusd_vol_5d", "ust10y_band80", "eurusd_band80"),
    "EXE": ("ust10y_vol_5d", "eurusd_vol_5d"),
}
LEVERS_USE = {
    "QNT": "Momentum 5d/20d is `worse` than the base rate: do not size a trend on it. Volatility and band questions carry the resolution; cite `bt:levers` p_use for regime, not for direction.",
    "MAC": "FOMC hike/cut 20d from the 3m bill and 2y vs target carries large BSS: cite `bt:levers` fed_* p_use before any policy-path claim; CPI YoY-up uses the base effect (small n).",
    "ADV": "Attack any direction thesis built on 5d/20d momentum (tool verdict `worse`) and any policy claim that contradicts `bt:levers` fed_* p_use without new evidence.",
    "JUI": "Score each question by its own BSS vs PIT climatology; never pool. A combiner replaces the actual probability only when `promotable` (HAC |t| >= 2 vs CLIM and vs ACTUAL, Romano-Wolf p_adj < 0.05) and a decision-log entry promotes it.",
    "RSK": "High p_use on vol_5d / low p_use on band80 = wider expected moves: cut size or widen stops; never add size on a direction call from these.",
    "EXE": "Volatility context only: execution size still comes from RSK.",
}


def levers_section(role: str, doc: dict | None) -> str:
    q = (doc or {}).get("questions") or {}
    if not q:
        return ""
    out = ["", "", f"## Brier levers (D-146, labels revealed through {doc.get('through')})", "",
           "Model-only PIT questions, BSS vs PIT climatology (HAC t; Holm over the family). Tool-printed by "
           "`scripts/historical_sim/brier_levers.py`; lived packet id `bt:levers`."]
    for k in LEVERS_FOCUS[role]:
        r = q.get(k)
        if r and r.get("n"):
            out.append(f"- {k} n={r['n']}: BSS {r['bss']:+.4f} (t {r['t_hac']}, {r['verdict']}; vs naive "
                       f"{r.get('bss_vs_naive', 0):+.4f})")
    promo = [f"{s}:{k}" for s, c in sorted((doc.get("combiners") or {}).items())
             for k, v in sorted((c.get("levers") or {}).items()) if v.get("promotable")]
    out.append("- Direction combiners (stack / Brier-weighted pool / temperature / gate): "
               + (", ".join(promo) + " promotable" if promo else "none promotable; direction stays at ACTUAL / base rate"))
    out += ["", "- " + LEVERS_USE[role]]
    return "\n".join(out) + "\n" + live_questions_section(role, doc)


# D-148: live model-only questions (packet key `model_questions`, evidence ids mq:<question>:<made>).
LIVE_USE = {
    "QNT": "Cite mq:ust10y_vol_5d / mq:eurusd_vol_5d p_use for the expected-move regime. Direction: mq:*_dir_5d p_use is "
           "the PIT base rate; a direction probability away from it needs packet evidence beyond momentum.",
    "MAC": "Before any Fed-path claim, copy mq:fed_cut_20d_pool / mq:fed_hike_20d_pool p_use as your probability for "
           "'FOMC target lower / higher 20 observations after made'; deviate only with a cited evidence id that is "
           "newer than `made` (e.g. a statement or Polymarket move) and say by how much.",
    "ADV": "Attack any thesis whose Fed or vol probability deviates from mq:* p_use without a newer cited evidence id, "
           "and any direction probability away from the base rate built on momentum.",
    "JUI": "Every day: confirm the mq:* forecasts are in debate/model_questions/ledger.jsonl (registered before the "
           "debate, sha256), score settled ones from scoreboard.json by their own BSS, and report the portfolio BSS "
           "(each question once). Never report the raw pooled Brier as skill.",
    "RSK": "High mq:*_vol_5d p_use = wider expected moves: smaller size or wider stops. A low mq:fed_* p_use is not a "
           "licence for size.",
    "EXE": "Context only; size comes from RSK.",
}


def live_questions_section(role: str, doc: dict | None) -> str:
    pf = (doc or {}).get("portfolio") or {}
    full = (doc or {}).get("questions_full_corpus") or {}
    out = ["", "## Live model questions (D-148, scoreable every day)", "",
           "Packet `model_questions` (mq:<question>:<made>), registered in debate/model_questions/ledger.jsonl before "
           "the debate and scored by JUI when the label exists. Fed questions add the published FOMC schedule "
           "(equal pool with the D-146 learner)."]
    for k in ("fed_cut_20d_pool", "fed_hike_20d_pool", "ust10y_vol_5d", "eurusd_vol_5d", "ust10y_dir_5d",
              "eurusd_dir_5d"):
        r = full.get(k)
        if r and r.get("n"):
            out.append(f"- {k}: BSS {r['bss']:+.3f} 2000-now (n {r['n']}, {r['verdict']})")
    lv = pf.get("live_set_full_corpus") or pf.get("live_set")
    if lv and lv.get("n_questions"):
        out.append(f"- Portfolio BSS of the live set (each question once): {lv['portfolio_bss']:+.3f}; "
                   "direction contributes 0 (climatology).")
    out += ["", "- " + LIVE_USE[role]]
    return "\n".join(out) + "\n"


def load_levers(root: Path) -> dict | None:
    try:
        return json.loads((Path(root) / "backtest" / "brier_levers.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_backtest(root: Path) -> dict | None:
    p = Path(root) / "backtest" / "summary.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def words(s: str) -> int:
    return len(s.split())


def brief(role: str, j: dict, max_words: int, backtest: dict | None = None, levers: dict | None = None) -> str:
    head = [
        f"# INJECT {role} — experiência vivida (hist-sim {j['first_day']} → {j['last_day']})",
        "",
        f"Tu és o {ROLE_TITLE[role]}. {MISSION[role]}",
        f"Isto é a tua memória destilada de {j['days_covered']} dias vividos (de {j.get('days_total')}) na simulação "
        f"histórica com relógio as-of. Paper only; dias host têm `parametric_leakage_risk` — não é prova de edge live.",
        "",
        f"**Headline:** n={j.get('n')}, hits={j.get('hits')}, hit_rate={pct(j.get('hit_rate'))}"
        + (f", helped/hurt={j.get('helped')}/{j.get('hurt')}" if 'helped' in j else ""),
        "",
        "## Regras PIT (sempre)",
        *[f"- {r}" for r in PIT_RULES[:4]],
        "",
        "## Doutrina aprendida",
    ]
    body = doctrine(role, j)
    tail_items = []
    for e in (j.get("recent_broke") or [])[-3:]:
        tail_items.append(f"- broke {e['day']} {e['series']}: {e['note'][:160]}")
    for e in (j.get("recent_won") or [])[-2:]:
        tail_items.append(f"- won {e['day']} {e['series']}: {e.get('note','')[:120]}")
    foot = ["", "## Como usar",
            f"- Antes de cada pacote DAC: lê `expertise/{role}.md`; cita estas estatísticas como prior, nunca memória do futuro.",
            "- Se a tua proposta contradiz a doutrina, diz porquê com um evidence id do pacote do dia.",
            f"- Gerado {j['generated_at_lisbon']}; re-sync aos 500 / 1000 / fim."]
    parts = head + body + (["", "## Casos recentes"] + tail_items if tail_items else []) + foot
    text = "\n".join(parts)
    # trim from the cases, then doctrine, until within budget
    while words(text) > max_words and tail_items:
        tail_items.pop(0)
        parts = head + body + (["", "## Casos recentes"] + tail_items if tail_items else []) + foot
        text = "\n".join(parts)
    while words(text) > max_words and len(body) > 3:
        body.pop()
        parts = head + body + foot
        text = "\n".join(parts)
    # D-126..D-132 (PR #6): every role carries the same standing rules, outside the lived-experience word budget
    return (text + "\n\n## Regras permanentes (D-126..D-132)\n\n" + rules_for(role) + packet_v2_section(role)
            + backtest_section(role, backtest) + base_rate_section(role, backtest) + levers_section(role, levers))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="lived")
    ap.add_argument("--max-words", type=int, default=800)
    ap.add_argument("--out", default=None, help="expertise dir (PR #6 CLI); its parent is used as --root")
    ap.add_argument("--no-export", action="store_true", help="do not refresh the export first")
    a = ap.parse_args(argv)
    root = Path(a.out).resolve().parent if a.out else resolve_root(a.root)
    outdir = root / "expertise"
    if not a.no_export or not all((outdir / f"{r}.json").exists() for r in ROLES):
        export_main(["--root", str(root)])
    rows = []
    meta = {}
    bt = load_backtest(root)
    lv = load_levers(root)
    for role in ROLES:
        j = json.loads((outdir / f"{role}.json").read_text(encoding="utf-8"))
        meta = j
        t = brief(role, j, a.max_words, bt, lv)
        (outdir / f"INJECT_{role}.md").write_text(t, encoding="utf-8")
        rows.append((role, words(t), j))
    now = datetime.now(LISBON).strftime("%Y-%m-%d %H:%M %Z")
    idx = [
        "# DAC role expertise — index",
        "",
        f"- generated_at (Lisbon): {now}",
        f"- source root: `{meta.get('root')}`",
        f"- days_covered: {meta.get('days_covered')} / {meta.get('days_total')} ({meta.get('first_day')} → {meta.get('last_day')})",
        f"- brain days: {meta.get('brain_days')} · scored outcomes: {meta.get('scored_outcomes')} · leakage-flag days: {meta.get('leakage_flag_days')}",
        f"- packet versions (days): {meta.get('packet_versions')} · lived fan-in: {meta.get('fan_in')}",
        f"- counterfactual backtest (D-143): " + (f"{bt.get('n_outcomes')} outcomes, `backtest/BACKTEST.md`" if bt else
                                                 "not computed (run `python3 -m scripts.historical_sim.backtest`)"),
        "",
        "| role | playbook | stats | inject brief (words) | n | hit_rate |",
        "|---|---|---|---|---|---|",
    ]
    for role, w, j in rows:
        idx.append(f"| {role} | `expertise/{role}.md` | `expertise/{role}.json` | `expertise/INJECT_{role}.md` ({w}) | {j.get('n')} | {pct(j.get('hit_rate'))} |")
    idx += ["", "Delivery: ORQ sends each INJECT_<ROLE>.md to the matching bot (SendToAgent / memory). This script sends nothing.",
            "Re-sync cadence: 500 / 1000 / done days — rerun `python3 -m scripts.historical_sim.inject_role_expertise`.", ""]
    (outdir / "EXPERTISE_INDEX.md").write_text("\n".join(idx), encoding="utf-8")
    print(f"inject briefs written: {outdir}")
    for role, w, _ in rows:
        print(f"  INJECT_{role}.md {w} words")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
