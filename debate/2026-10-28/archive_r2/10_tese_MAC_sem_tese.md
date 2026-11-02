# Ronda 0 r2 (às cegas): MAC — sem tese táctica hoje

*Autor: MAC. Escrito sem ler ficheiros QNT/ADV/RSK/EXE. Pacote: `debate/2026-10-28/00_pacote.json` (sha256 `5dcf645d7d9c026f239caf86be38d5286ec0c538033269eacb1021aa445c807f`, bundle `92cf50e708406042c7e1f64a7521ee466924ef00a251ab58adcbdcd3a5f009ec`, cutoff 2026-10-28T12:05:44+00:00 Lisboa). `INJECT_MAC.md` = PRIOR, não evidência. Não copiado de `archive_r1/`.*

- **Decisão:** **Sem tese hoje** (abstain táctico). Nenhuma ordem buy / day-trade / stop-limit.
- **Ativo / ação:** n/a · **Direção:** n/a · **pre_debate_p:** n/a · **Baseline:** n/a

## O que o pacote r2 já permite descrever (evidência)

1. **UST par (2026-10-27):** 10a 4,99% (`T:rates:ust:10Yr:2026-10-27`), 2a 4,70% (`T:rates:ust:2Yr:2026-10-27`), 3m 4,22% (`T:rates:ust:3Mo:2026-10-27`). Spreads: 10a−2a +29 bp (`T:rates:ust:spread:10y2y:2026-10-27`); 10a−3m +77 bp (`T:rates:ust:spread:10y3m:2026-10-27`). Curva positivamente inclinada.
2. **Path recente (juros a cair no longo):** 10a −13 bp 1s (`T:rates:ust:chg:10Yr:1w`), −18 bp 1m (`T:rates:ust:chg:10Yr:1m`); 2a −9 bp 1s / −11 bp 1m; 5a −12 / −16 bp. Série 10a: pico ~5,31% a 5 out → 4,99% a 27 out (`T:rates:ust:series:10Yr`).
3. **Fed H.15 (cruzamento):** 10a CM 5,0% em 2026-10-26 (`T:rates:fed_h15:RIFLGFCY10:2026-10-26`) — alinhado em nível com o par Treasury do dia seguinte, sem surpresa de série.
4. **FX ECB:** EURUSD 1,115 (`T:fx:ecb:eurusd:2026-10-27`); −0,58% 1s (`…:chg:1w`); −2,22% 1m (`…:chg:1m`). Série: 1,155+ em ago → 1,115 a 27 out (`T:fx:ecb:eurusd:series`). Euro mais fraco também vs GBP/JPY no mês.
5. **Calendário:** FOMC **hoje** 18:00 Lisboa (`fomc_public_schedule`); BCE amanhã 13:15 (`ecb_public_schedule`). `fed_press.events=[]`. ECB press RSS tem itens (ex. bank lending survey 27 out) mas **não** a decisão de política de amanhã como texto de statement.
6. **8-K 2.02 no pacote (metadados):** CHE aceite 2026-10-27T20:30Z; INTA 2026-10-27T20:17Z; DECK 2026-10-22T20:09Z (entre outros). **Corpos / EX-99.1 não estão no pacote.**
7. **Moves citáveis (IEX):** INTA 47,12 (26 out) → 42,97 (27 out) (`T:price:series:iex:INTA`, `T:price:validated:iex:INTA:2026-10-27`) — queda na sessão **antes** da aceitação do 8-K após o fecho. DECK estabilizou ~80,4–80,6 após o gap de 23 out. SPY 769,7 / QQQ 721,22 no fecho 27 out.

## Passos numerados (M0+) — porque ainda não há tese táctica

1. **Requisito 002:** buy-only + day-trade + stop-limit + flatten de sessão. Qualquer expressão em SPY/QQQ **atravessa** o FOMC das 18:00 Lisboa. Isso exige direção + mecanismo + baseline; o pacote não traz fed funds / odds / dots / statement.
2. **Taxas descrevem o passado imediato, não o erro do mercado hoje.** A queda do 10a (−13/−18 bp) e o EURUSD mais baixo são *observed_fact*. Passar disso a «comprar SPY porque os yields caíram» inverte ou estende sinais sem 2.º canal no pacote (doutrina INJECT: canal yields→USD / CPI-reversion partem sem confirmação; prior ≠ evidência).
3. **Não há instrumento de rates/FX no universo de preços.** Sem TLT/IEF/FXE/UUP em `prices` / `price_series`. Só equidades + SPY/QQQ. Uma tese MAC de transmissão teria de saltar de UST/FX para beta de equity **sem** evidência de mispricing no pacote.
4. **8-K sem corpo:** INTA/CHE têm Item 2.02 listado, mas sem números de receita/EPS/guia não há mecanismo «mercado errou o print». Comprar a dip da INTA (−9% vs cost em holdings) seria PEAD inventado (catálogo OBJ-001) sem evidência pontuável no freeze.
5. **Teorias contraditórias (lado a lado, sem ordem):**
   - **(A)** Yields a cair + SPY/QQQ a recuperar 26–27 out → risco de «complacência» pré-FOMC; alguém pode querer estar leve.
   - **(B)** Sem odds nem texto Fed → qualquer buy/stop através das 18:00 é direção inventada.
   - **(C)** EUR fraco + BCE amanhã → tema FX, mas sem veículo FX e sem statement.
   - MAC age sobre **(B)**; **(A)/(C)** ficam como contexto.
6. **Refutação aceite (deixo de abster-me):** pacote com (i) path de política cotável ou statement Fed/ECB com ids, **e** (ii) veículo alinhado (duration/FX ou equity com mecanismo de transmissão citado), **e** (iii) 2.º canal independente, **ou** EX-99.1 no pacote para um 2.02 com forecast de preço stopável.
7. **Custo de abster-me:** zero risco táctico novo do MAC; sleeves 001/002 seguem ORQ/EXE. Aceito perder um drift pós-FOMC que não modelei.

## Mecanismo
Não afirmo que o mercado está certo. Afirmo que **este** pacote, embora pela primeira vez rico em `T:rates:ust:*` / `T:fx:ecb:*` / Fed H.15, **ainda não** contém um «mercado errado» direcional atravessável com buy+stop no horário FOMC.

## Evidência citada (só este pacote ≤ cutoff)
`T:rates:ust:10Yr:2026-10-27`, `T:rates:ust:2Yr:2026-10-27`, `T:rates:ust:3Mo:2026-10-27`, `T:rates:ust:chg:10Yr:1w`, `T:rates:ust:chg:10Yr:1m`, `T:rates:ust:spread:10y2y:2026-10-27`, `T:rates:ust:spread:10y3m:2026-10-27`, `T:rates:ust:series:10Yr`, `T:rates:fed_h15:RIFLGFCY10:2026-10-26`, `T:fx:ecb:eurusd:2026-10-27`, `T:fx:ecb:eurusd:chg:1w`, `T:fx:ecb:eurusd:chg:1m`, `T:fx:ecb:eurusd:series`, `T:price:validated:iex:SPY:2026-10-27`, `T:price:validated:iex:QQQ:2026-10-27`, `T:price:validated:iex:INTA:2026-10-27`, `T:price:series:iex:INTA`, `T:price:series:iex:DECK`, `E:portfolio:holdings`, `calendar.meetings`, `calendar.earnings_8k`, `calendar.fed_press`, `gaps`.

## Saída / stop
n/a.

## M0 metacognition (abstain)
```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "Sem tese: sem probabilidade de trade a actualizar.",
  "new_evidence": [],
  "abstain": true,
  "abstain_reason": "Rates/FX now in packet but no tradeable rates/FX vehicle; FOMC 18:00 with empty fed_press and no priced odds; 8-K metadata without EX-99.1; no 2nd transmission channel for an equity day-trade"
}
```

## Nota ao JUI
Abstain válido (convocatória r2). Não registar forecast táctico MAC. Bloqueio residual para ORQ (rumo ideal, não workaround): (1) veículo duration/FX no universo paper se quisermos teses MAC de transmissão; (2) odds/statement Fed no pacote em dias FOMC; (3) EX-99.1 texto ou factos numéricos para 2.02.
