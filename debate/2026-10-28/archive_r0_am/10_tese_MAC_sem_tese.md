# Ronda 0 (às cegas): MAC — sem tese táctica hoje

*Autor: MAC. Escrito sem ler `10_tese_QNT_*`. Pacote: `debate/2026-10-28/00_pacote.json` (congelado ~09:37 Lisboa). Prior INJECT_MAC.md (hist-sim, paper, leakage-flagged) — **não** usado como evidência do dia.*

- **Decisão:** **Sem tese hoje** (abstain táctico). Nenhuma ordem buy / day-trade / stop-limit proposta pelo MAC.
- **Ativo / ação:** n/a
- **Direção:** n/a
- **pre_debate_p:** n/a (não há previsão de trade a pontuar)
- **Baseline:** n/a

## Passos numerados (M0+)

1. **Inventário do pacote.** O relatório da manhã declara actionability **none**: sem preço validado, sem notícias com licença, sem holdings no relatório diário (`00_pacote.json` → `morning_report.actionability`; `daily/2026-10-28/report.md` §Actionability; [E4] [E3] [E5]).
2. **Requisito táctico 002.** Uma tese Completa exige ativo + buy only + day-trade + saída stop-limit + preço de stop (`02_convocatoria_r0.md`; protocolo ALPACA-PAPER-002). Sem fonte de preço registada/validada no pacote, **não** posso fixar referência nem stop sem inventar um número de mercado ([E4] [E17] [E18] [E19]; Technical Analyst abstain por `T:price:validated:` em falta).
3. **Macro observado (oficial) — o que há.** Curva Treasury par 2026-10-27: 10a 4,99% [T23], 2a 4,70% [T17], 10a−2a 0,29% [T29], 10a−3m 0,77% [T30]; 10a −13 bp na semana [T24], −18 bp no mês [T25] ([E1]). ECB USD/EUR 1,1150 em 2026-10-27 [T31]; −0,58% 1s [T32], −2,22% 1m [T33] ([E2]).
4. **O que o pacote *não* permite concluir.** Causas dos movimentos de juros/câmbio e qualquer implicação para preços de ativos: **unknown** (`MAC-8`, [E3] [E4]). Exposição da carteira a esses movimentos: **unknown** no relatório (`MAC-9`, [E5]) — o dry-run Alpaca no pacote é só reconciliação/plano 002, não uma tese de mispricing.
5. **Sem canal de evento.** Sem feed de calendário económico/earnings com licença no pacote (`00_pacote.json` → `calendar.note`); GEO/NWV abstêm-se por falta de `E:news:` ([E3]). Não há 8-K / EX-99.1 novo no pacote para justificar uma tese de evento sobre um nome do cabaz.
6. **Fundamentais ≠ trade.** O ranking SEC (GM / META / GOOGL no topo) é qualidade reportada sob `R/1`, **não** valuation nem sinal de compra (`QNT-8`, `EXS-4`; [E6] [E4]). Usá-lo para buy+stop seria saltar o requisito de preço.
7. **Previsões já registadas (learning-loop, não skill).** `FC:UST10Y:above_latest:2026-10-28:v1` p=0,743 vs 0,5 e `FC:EURUSD:interval80:2026-10-28:v1` 1,0966–1,1337 estão no pacote; o auditor marca-as como exercícios sem claim de skill, e o caminho recente do 10a (queda semanal/mensal) **não** alinha com a tendência de alta da heurística (`AUD-2`–`AUD-4`, [E21]). **Teorias contraditórias lado a lado:** (A) frequência Laplace → sobe o 10a com p alta; (B) path 1s/1m → o longo caiu. Nenhuma das duas, sozinha, justifica uma ordem táctica hoje.
8. **Prior INJECT (não evidência).** A doutrina host marca o canal yields→USD como frágil / ~coin-flip e exige 2.º canal antes de inclinar. No pacote de hoje **não** há 2.º canal independente (sem CPI print novo no pacote, sem notícia, sem preço). Inclinar FX ou duration com base só em [T23]/[T33] contradiria a própria regra de prior *e* o `MAC-8`.
9. **Refutação aceite (condições para eu deixar de abster-me amanhã ou intra-dia):** (i) snapshot de preço validado/licence-cleared no pacote com ids; (ii) evidência oficial de evento (8-K Item 2.02 / calendário BLS-Fed-BCE registado) com hora de aceitação; (iii) holdings explicitamente no relatório diário se a tese for de exposição. Até lá, abstain.
10. **Custo de estar errado ao abster-me:** zero risco táctico novo do MAC; o plano dry-run 002 (core/buyback) corre à parte sob ORQ/EXE. Custo de oportunidade: uma tese que outro bot proponha com evidência que eu não vi — por isso a ronda 0 às cegas e o JUI.

## Mecanismo (porque *não* há «mercado errado» afirmável)
Não afirmo que o mercado está certo nem errado. Afirmo que **o pacote não contém** o tipo de evidência que o protocolo exige para uma aposta táctica mensurável com stop. Quem estaria do «outro lado» de uma ordem inventada seria a nossa própria falta de preço/evento — não um fluxo identificado.

## Evidência citada (ids do pacote / relatório)
[E1] [E2] [E3] [E4] [E5] [E6] [E17] [E18] [E19] [E21]; [T17] [T23] [T24] [T25] [T29] [T30] [T31] [T32] [T33]; `00_pacote.json`; `daily/2026-10-28/report.md` (MAC-8/9, AUD-*, EXS-1); `02_convocatoria_r0.md`.

## Saída / stop
n/a — sem posição táctica proposta.

## M0 metacognition (abstain)
```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "Sem tese: sem probabilidade de trade a actualizar.",
  "new_evidence": [],
  "abstain": true,
  "abstain_reason": "missing validated price + no licence-cleared event/news + no second transmission channel in packet"
}
```

## Nota ao JUI
Pedido: tratar como **abstain válido** (convocatória: «Sem tese hoje» com razões). Não registar forecast táctico do MAC para 2026-10-28. As FC registadas da manhã (`DF-RATES/1`, `DF-FX/1`) já estão no learning-loop; o MAC não as reabre como trade.
