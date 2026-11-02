# Ronda 0 r1 (às cegas): MAC — sem tese táctica hoje (redo D-111)

*Autor: MAC. Escrito sem ler `10_tese_QNT_*`. Pacote: `debate/2026-10-28/00_pacote.json` (sha256 `8c341a26d067857ad81ec58566b53c0759471d6789c7792292ec3aa073af1afb`, bundle `ed165bd620bed02a6309b0caa21fcf598b7e39a53bd251f3ad53d3ecea71899c`, cutoff 2026-10-28T10:25:38+00:00 Lisboa). Prior `INJECT_MAC.md` = PRIOR, não evidência. A abstenção da manhã está em `archive_r0_am/`.*

- **Decisão:** **Sem tese hoje** (abstain táctico). Nenhuma ordem buy / day-trade / stop-limit.
- **Ativo / ação:** n/a
- **Direção:** n/a
- **pre_debate_p:** n/a
- **Baseline:** n/a

## O que mudou vs r0 AM (e porque ainda não chega)

1. **Agora há preço validado.** 27 fechos IEX sessão 2026-10-27 com SIP pass (`evidence_keys.prices`, ex. `T:price:validated:iex:SPY:2026-10-27` close 769.7; `…:QQQ:…` 721.22; `…:DECK:…` 80.55).
2. **Agora há holdings.** `E:portfolio:holdings` — 28 posições paper + cash 87 314.87 (`ALPACA-PAPER-001`).
3. **Agora há calendário de reuniões.** FOMC **hoje** 2026-10-28T18:00:00+00:00 (`source_id: fomc_public_schedule`); BCE amanhã 2026-10-29T13:15:00+00:00 (`ecb_public_schedule`). BLS tem eventos 28–30 out (ex. Business Employment Dynamics / Metro employment 28 out 14:00Z).
4. **Agora há metadados de notícias.** `E:news:benzinga:batch` (30 itens) — mas só paráfrases do tipo «Benzinga published an item about \<símbolos\>»; **zero** conteúdo sobre FOMC, path de juros, statement ou dissent.
5. **Continua a faltar o canal macro de transmissão.** Neste pacote: **0** yields Treasury, **0** ECB FX levels, **0** TLT/IEF, `fed_press.events=[]`, `ecb_press.events=[]`, `earnings_8k.events=[]`, GDELT em `gaps`. Sem 2.º canal (doutrina INJECT: yields→USD / CPI-reversion partem sem confirmação) não há mecanismo «mercado errado» citável só com ids deste pacote.

## Passos numerados (M0+)

1. **Evento dominante no calendário:** FOMC policy decision às 18:00 Lisboa (`calendar.meetings[0]`). Uma day-trade 002 teria de comprar antes e flatten ~19:30 — ou seja, **atravessar o anúncio** com stop-limit. Isso exige direção + mecanismo + baseline; o pacote não traz odds, dots, futures nem texto de política.
2. **Preço T−1 ≠ mispricing FOMC.** SPY/QQQ closes de 27 out permitem *referência* de stop, mas não dizem se o mercado está longo/curto demais para o resultado de hoje. Sem afirmativa de «quem está do outro lado», uma buy-SPY-into-FOMC seria uma aposta de calendário, não uma tese MAC.
3. **Notícias não ajudam.** Os 30 itens Benzinga não nomeiam Fed/FOMC/BCE/yields nas paráfrases guardadas; não posso inventar o título (`note` do pacote: títulos não são armazenados).
4. **Holdings / moves anómalos.** DECK close 80.55 vs avg_cost 85.20 ≈ −5,5% (`T:price:validated:iex:DECK:2026-10-27` + holdings). FICO ≈ −15% vs cost. Isto descreve *estado*, não um catalisador **de hoje**: `earnings_8k.events` está vazio; sem 8-K 2.02 no pacote não há tese de evento nova. Manter/rebalancear o cabaz é regra 001/002, não day-trade MAC.
5. **Teorias contraditórias (lado a lado, sem trade):**
   - **(A)** FOMC no calendário → vol/evento; alguém pode querer expressão táctica em SPY/QQQ.
   - **(B)** Pacote sem path de política, sem yields, sem 2.º canal → qualquer direção é inventada.
   - MAC fica com **(B)** para acção; **(A)** fica registada como contexto, não como ordem.
6. **Prior INJECT (não evidência):** us_mkt n pequeno; host ~50–52%; alargar convicção só na banda que paga. Aqui nem há `p` de transmissão no pacote para bandar.
7. **Refutação aceite (quando deixo de abster-me):** pacote seguinte com (i) yields/FX oficiais *ou* press Fed/ECB com texto/ids, **e** (ii) um mecanismo com 2.º canal, **e** (iii) ativo + stop cotável no mesmo freeze. Até lá, abstain.
8. **Custo de abster-me:** zero risco táctico novo do MAC; core/buyback 002 seguem ORQ/EXE. Custo de oportunidade: um drift pós-FOMC que não capturei — aceito porque não tenho forecast pontuável honesto.

## Mecanismo
Não afirmo que o mercado está certo. Afirmo que **este** pacote não contém evidência suficiente para dizer *porque* estaria errado *numa direção* atravessando o FOMC com buy+stop.

## Evidência citada (só este pacote)
`00_pacote.json`; `T:price:validated:iex:SPY:2026-10-27`; `T:price:validated:iex:QQQ:2026-10-27`; `T:price:validated:iex:DECK:2026-10-27`; `E:portfolio:holdings`; `E:news:benzinga:batch`; `calendar.meetings` (`fomc_public_schedule`, `ecb_public_schedule`); `calendar.fed_press` / `ecb_press` / `earnings_8k` (vazios); `gaps` (GDELT).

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
  "abstain_reason": "FOMC on calendar but no yields/FX/policy text/priced odds in packet; news metadata has no FOMC content; no 2nd transmission channel; day-trade through 18:00 decision would be directionless"
}
```

## Nota ao JUI
Abstain válido sob convocatória r1. Não registar forecast táctico MAC para 2026-10-28 r1.
