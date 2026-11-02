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


def words(s: str) -> int:
    return len(s.split())


def brief(role: str, j: dict, max_words: int) -> str:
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
    return text + "\n\n## Regras permanentes (D-126..D-132)\n\n" + rules_for(role) + packet_v2_section(role)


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
    for role in ROLES:
        j = json.loads((outdir / f"{role}.json").read_text(encoding="utf-8"))
        meta = j
        t = brief(role, j, a.max_words)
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
