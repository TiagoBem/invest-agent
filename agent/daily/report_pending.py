"""Publish a morning report with "pendente" sections instead of blocking on host answers (D-155, D-161, D-165).

On 9 Nov the 07:30 run stopped at exit 10 (6 report-role requests unanswered) and no report.md was written,
because the pipeline only rendered the report after every role completed. The wrapper called this module
only after D-155; a direct `python -m agent daily` still left the file missing. D-161 writes the pending
report from the pipeline itself whenever the run is not complete, so the owner always gets report.md.

On 10 Nov the pipeline raised before returning from `_run` (tool `insider` missing from the catalog). The
exception handler discarded the in-progress manifest (`m = {}` is falsy), so write_if_missing published a
hollow report (cutoff/packet/sources all blank) even though bundle.json and 00_pacote.json were already
on disk. D-165 keeps the in-progress manifest, reconstructs counts from the packet/bundle when the
manifest is thin, and refreshes report.md when it is itself a pending publication (a later complete run
still overwrites report.md; a complete report is never replaced by a pending one).

Deterministic, no model, no network. Pending role sections are marked, never invented.
"""
from __future__ import annotations

import json
from pathlib import Path


PENDING_MARK = "publicado com secções pendentes"


def _load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


ROLE_PT = {"macro_analyst": "Macro", "quant_analyst": "Quant", "technical_analyst": "Técnica",
           "geopolitical_analyst": "Geopolítica", "news_verifier": "Notícias", "portfolio_analyst": "Carteira",
           "challenger": "Contraditório", "risk_officer": "Risco", "forecast_auditor": "Auditoria de previsões",
           "executive_synthesis": "Síntese"}


def _count_outs(outs, prefix, skip=None):
    n = 0
    for o in outs:
        oid = str(o.get("output_id", ""))
        if skip and skip(oid):
            continue
        if isinstance(prefix, tuple):
            if oid.startswith(prefix):
                n += 1
        elif oid.startswith(prefix):
            n += 1
    return n


def _fe_from_artifacts(m: dict, pk: dict, bundle: dict) -> dict:
    """Prefer the manifest counts; if the exit-2 path dropped them, recover from bundle then packet."""
    fe = dict(m.get("free_evidence") or {})
    if fe.get("prices") is not None or fe.get("gaps"):
        return fe
    outs = (bundle or {}).get("tool_outputs") or []
    ev = (bundle or {}).get("evidence") or []
    if outs:
        return {
            "prices": _count_outs(outs, "T:price:validated:iex:", skip=lambda i: i.endswith(":rel_diff")),
            "price_series": _count_outs(outs, "T:price:series:iex:"),
            "rates_ust": _count_outs(outs, "T:rates:ust:"),
            "fx_ecb": _count_outs(outs, "T:fx:ecb:"),
            "fed": _count_outs(outs, ("T:rates:fed_h15:", "T:fx:fed_h10:")),
            "policy_odds": _count_outs(outs, "T:odds:polymarket:"),
            "positioning": _count_outs(outs, "T:positioning:cftc_tff:"),
            "news": sum(1 for e in ev if str(e.get("evidence_id", "")).startswith("E:news:")),
            "holdings": any(e.get("evidence_id") == "E:portfolio:holdings" for e in ev),
            "gaps": list((pk or {}).get("gaps") or []),
        }
    if pk:
        return {
            "prices": len(pk.get("prices") or []),
            "price_series": len(pk.get("price_series") or []),
            "rates_ust": len(pk.get("rates") or []),
            "fx_ecb": len(pk.get("fx") or []),
            "fed": len(pk.get("fed") or []),
            "policy_odds": len(pk.get("policy_odds") or []),
            "positioning": len(pk.get("positioning") or []),
            "news": len(pk.get("news") or []),
            "holdings": bool(pk.get("holdings")),
            "gaps": list(pk.get("gaps") or []),
        }
    return fe


def _is_pending_report(path: Path) -> bool:
    try:
        return PENDING_MARK in path.read_text(encoding="utf-8")[:800]
    except OSError:
        return False


def build(base: Path, as_of: str) -> str:
    d = Path(base) / "daily" / as_of
    m = _load(d / "manifest.json") or {}
    run = _load(d / "agents" / "run.json") or {}
    pk = _load(Path(base) / "debate" / as_of / "00_pacote.json") or {}
    bundle = _load(d / "bundle.json") or {}
    cutoff = m.get("information_cutoff") or pk.get("information_cutoff") or "—"
    dac = m.get("dac_packet") or (f"debate/{as_of}/00_pacote.json" if pk else "—")
    lines = [f"# Relatório diário {as_of} ({PENDING_MARK})", "",
             f"Estado do pipeline: {m.get('status', 'desconhecido')}. Corte de informação: "
             f"{cutoff}. Pacote do DAC: `{dac}`.", ""]
    if m.get("errors"):
        lines.append("Erro do pipeline:")
        for e in m["errors"]:
            lines.append(f"- {e}")
        lines.append("")
    for st in m.get("stages") or []:
        lines.append(f"- passo `{st.get('stage')}`: {st.get('status')} em {st.get('wall_s')} s")
    lines += ["", "## Perguntas do modelo (probabilidade usada, por pergunta)", "",
              "| Pergunta | p usada | climatologia | veredicto | feita em |", "|---|---|---|---|---|"]
    for q, v in sorted(((pk.get("model_questions") or {}).get("questions") or {}).items()):
        lines.append(f"| {q} | {v.get('p_use')} | {v.get('pit_climatology')} | {v.get('verdict_vs_climatology')} | "
                     f"{v.get('made')} |")
    fe = _fe_from_artifacts(m, pk, bundle)
    lines += ["", "## Fontes no pacote", ""]
    for k in ("prices", "price_series", "rates_ust", "fx_ecb", "fed", "policy_odds", "positioning", "news"):
        lines.append(f"- {k}: {fe.get(k)}")
    for g in fe.get("gaps") or []:
        lines.append(f"- lacuna: {g}")
    h = pk.get("holdings") if isinstance(pk.get("holdings"), dict) else None
    content = (h or {}).get("content") if h else None
    if content:
        lines += ["", "## Conta (registos próprios no pacote)", "",
                  f"- posições: {len(content.get('positions') or [])}",
                  f"- cash: {content.get('cash')}",
                  f"- fonte: {content.get('source') or '—'}",
                  "Números do pacote do dia; não é uma análise de carteira."]
    roles = (run.get("dag") or {}).get("roles") or list(ROLE_PT)
    done = {o.get("role") for o in run.get("outputs") or []}
    lines += ["", "## Análises por papel", ""]
    for r in roles:
        lines.append(f"### {ROLE_PT.get(r, r)}")
        lines.append("Concluída; ver `agents/`." if r in done else "**pendente** (à espera de resposta; não inventada)")
        lines.append("")
    lines.append("Números citados só a partir do manifesto e do pacote. Nenhuma secção pendente foi preenchida.")
    return "\n".join(lines) + "\n"


def write_if_missing(base: Path, as_of: str) -> dict:
    """Write report.pending.md always; write report.md when missing or itself a pending publication."""
    base = Path(base)
    d = base / "daily" / as_of
    d.mkdir(parents=True, exist_ok=True)
    text = build(base, as_of)
    pending = d / "report.pending.md"
    pending.write_text(text, encoding="utf-8")
    report = d / "report.md"
    wrote_report = False
    if not report.exists() or _is_pending_report(report):
        report.write_text(text, encoding="utf-8")
        wrote_report = True
    return {"report": str(report), "pending": str(pending), "wrote_report": wrote_report}
