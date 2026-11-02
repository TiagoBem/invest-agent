# DAC 2026-10-28 · ronda 0 (às cegas) · QNT — Sem tese hoje

- **Autor:** QNT
- **Id:** `none`
- **As-of / pacote:** `debate/2026-10-28/00_pacote.json` (congelado ~09:38 Lisboa)
- **Prior (não evidência):** `INJECT_QNT.md` (hist-sim; paper; `parametric_leakage_risk` em dias host) — arte: encolher para o base quando o sinal quant não tem edge demonstrável no pacote.
- **Decisão:** **Sem tese tática hoje** (nenhuma ordem buy / day-trade / stop-limit proposta).

## Passos numerados (M0+)

1. Li só o pacote congelado e a convocatória; **não** li `10_tese_MAC_*`.
2. O pacote declara `morning_report.actionability` = «none (report states no validated price, news, or holdings inputs)» [`00_pacote.json` → `morning_report.actionability`].
3. O relatório diário confirma: «**No actionable price-based conclusion is possible today.**» e «Prices: **missing** (no validated source)» [`daily/2026-10-28/report.md` · Actionability / Data status].
4. A convocatória exige ativo/ação **buy only**, **day-trade**, saída **stop-limit**, com preço de stop. Sem fonte de preço validada no pacote, **não há** referência de entrada nem stop citável com evidence id — inventar preço violaria D-004 / PIT-4.
5. O ecrã fundamental (GM / META / GOOGL no topo) é explicitamente «NOT a recommendation, NOT a valuation» e «says **nothing** about price, valuation or expected return» [`daily/2026-10-28/report.md` · Fundamental screen; ranks em `morning_report.fundamental_rank_top`]. Não basta para uma tese de compra tática.
6. Opportunities: Validated price **unknown**; Timing / technical **not available**; Actionable **no** [`daily/2026-10-28/report.md` · Opportunities].
7. Já existem previsões registadas no pacote (`FC:UST10Y:above_latest:2026-10-28:v1` p=0.743 vs 0.5; `FC:EURUSD:interval80:2026-10-28:v1` 1.0966–1.1337) [`00_pacote.json` → `morning_report.registered_forecasts`; report T133/T134]. São horizontes ~1 mês (avaliação 2026-11-27), **não** day-trades com stop-limit; não as reescrevo como ordem tática.
8. Prior INJECT (não evidencia): em eurusd o p QNT não bate o base (skill −0.0001) → default shrink para BASE; em ust10y há skill fraco mas o failure mode dominante é `#-print momentum z` sem 2.º canal — e o pacote **não** traz série de preços/momentum validada para montar esse 2.º canal hoje.
9. O dry-run Alpaca do pacote já planeia só core/buyback/ETH sell, **«no tactical orders (no orders_intent.json)»** [`00_pacote.json` → `alpaca_paper_readonly.protocol_002_dry_run_plan`]. Alinhar-me a isso: não forçar uma aposta tática sem evidência de preço.
10. Conclusão: abster-me é a resposta correta do QNT hoje. Qualquer buy day-trade com stop seria mecanismo inventado + preço sem evidence id.

## Campos de tese (vazios de propósito)

| Campo | Valor |
|---|---|
| Ativo / ação | — (nenhum) |
| Mecanismo | — |
| Evidência (só ids do pacote) | `00_pacote.json:morning_report.actionability`; `daily/2026-10-28/report.md` Actionability / Data status / Opportunities / Fundamental screen disclaimer; `00_pacote.json:morning_report.registered_forecasts`; `00_pacote.json:alpaca_paper_readonly.protocol_002_dry_run_plan` |
| Forecast pontuável | **N/A** — sem aposta tática |
| `pre_debate_p` | **N/A** |
| Baseline | **N/A** |
| Refutação antecipada | Se o pacote tivesse tido (i) preço validado com evidence id e (ii) sinal quant com 2.º canal citado no pacote, reabriria uma tese; hoje não tem. |
| Stop | **N/A** |

## Metacognição M0 (sem aposta)

```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "no_tactical_thesis",
  "new_evidence": [],
  "note": "Sem tese tática; campos de probabilidade omitidos de propósito. Não há sizing."
}
```

## Honestidade

Não digo que «não há oportunidades no mercado»; digo que **este pacote** não contém a evidência (preço validado + mecanismo falsificável) exigida pelas regras QNT/DAC para uma ordem tática paper hoje.
