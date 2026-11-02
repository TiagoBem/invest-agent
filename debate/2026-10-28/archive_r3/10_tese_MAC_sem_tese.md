# Ronda 0 r3 (às cegas): MAC — sem tese táctica hoje

*Autor: MAC. Escrito sem ler `10_tese_QNT_*` nem `archive_r2/`. Pacote: `debate/2026-10-28/00_pacote.json` (sha256 `8d9930e51d431985c98158034128cbdc92704d1fa2b89856530bdb98b3195ef7`, bundle `cb9a0ee081bdfa4e6646b40f3613728e340d9695b764679f4db77a82456897cc`, cutoff 2026-10-28T12:30:45+00:00 Lisboa). Prior `INJECT_MAC.md` = PRIOR, não evidência. Não altera a tese r2 arquivada.*

- **Decisão:** **Sem tese hoje** (abstain táctico). Nenhuma ordem buy / day-trade / stop-limit.
- **Ativo / ação:** n/a
- **Direção:** n/a
- **pre_debate_p:** n/a
- **Baseline:** n/a

## O que o deepen desbloqueou (e o que ainda falta para mecanismo)

1. **Veículos macro presentes e paper-tradable.** `vehicles.symbols`: TLT / IEF / FXE / UUP — `paper_tradable=true` (alpaca paper /v2/assets); TLT/IEF/UUP shortable; FXE não shortable; sessões 60/60/58/60. Fechos validados 2026-10-27: TLT 81.64, IEF 91.09, FXE 102.9, UUP 29.11 (`T:price:validated:iex:{TLT,IEF,FXE,UUP}:2026-10-27`, SIP pass). Séries: `T:price:series:iex:TLT` (+~4,3% / 20 sessões; +~1,9% / 5); IEF +~1,8% / 20; FXE −~2,2% / 20; UUP +~1,2% / 20. Vol: `T:price:rvol20:iex:TLT` 0,006586/dia (~10,5% ann.); ATR20 TLT 0,8075 (`T:price:atr20:iex:TLT`). Sessão no cutoff: pre_market NY (`vehicles.session.phase`), ~329 min até FOMC (`vehicles.next_event` / `fomc_public_schedule`).
2. **Rates + FX oficiais.** UST 10y 4,99% (`T:rates:ust:10Yr:2026-10-27`); −13 bp / 1w (`T:rates:ust:chg:10Yr:1w`); −18 bp / 1m (`T:rates:ust:chg:10Yr:1m`). Spread 10y−2y +29 bp (`T:rates:ust:spread:10y2y:2026-10-27`). EFFR 3,88 (`T:rates:fed_h15:RIFSPFF:2026-10-26` / `fed_policy.effr_level_key`). EURUSD 1,115 (`T:fx:ecb:eurusd:2026-10-27`); chg 1w −0,58% (`T:fx:ecb:eurusd:chg:1w`); 1m −2,22% (`T:fx:ecb:eurusd:chg:1m`).
3. **BLS prints (vintage 2026-09).** Payrolls SA 159 044k, mom +29k (`T:macro:bls:CES0000000001:2026-09`); unemp 4,2%, mom +0,1 pp (`T:macro:bls:LNS14000000:2026-09`); AHE 37,81, yoy +3,02% (`T:macro:bls:CES0500000003:2026-09`); CPI-U SA yoy +3,72% / mom +0,65% (`T:macro:bls:CUSR0000SA0:2026-09`); core CPI yoy +2,57% / mom +0,33% (`T:macro:bls:CUSR0000SA0L1E:2026-09`). Sem vintage anterior no pacote (`gaps`: revisions only from this vintage).
4. **Fed press + statement hook — sem odds, statement pending.** `fed_policy.latest_fomc_press`: minutos 15–16 set (publicado 2026-10-07); statement 16 set. `fed_policy.policy_odds=null` (`policy_odds_status`: licence). `statement_hook.status=pending_release` até 2026-10-28T18:00:00+00:00. `calendar.fed_press.events=[]` neste freeze. `calendar.meetings[0]`: FOMC hoje 18:00Z.
5. **EX-99.1 numérico (9 filings).** Ex. holdings: CHE rev 690,9M / EPS 5,45 Q3 FY2026 (`T:sec:8k:ex99:0000019584-26-000022:revenue` / `:diluted_eps`, accepted 2026-10-27T20:30:19Z); DECK rev 1,481B / EPS 2,31 Q2 FY2027 (`…0000910521-26-000028:…`); NVR / INTA / MEDP também. **Sem consensus/estimate baseline no pacote** → não há beat/miss citável; números sozinhos ≠ mispricing.
6. **Holdings / moves.** `E:portfolio:holdings` (ALPACA-PAPER-001). DECK close 80,55 vs avg_cost 85,20 (~−5,5%); path pós-8-K (accepted 22 out) já desceu 87,4→80,55. CHE flat vs cost após print de ontem. Manter/rebalancear = regra 001/002, não day-trade MAC sem catalisador **de hoje** + expectativa.
7. **Lacunas restantes.** Odds Fed (licence); statement FOMC ainda não saiu; ECB decision RSS vazio até refresh pós-decisão; GDELT vazio; FXE 58/60; BLS sem vintage anterior; `learning_meta` DF-RATES/DF-FX **não é evidência**.

## Passos numerados (M0+)

1. **Evento dominante:** FOMC às 18:00 Lisboa (`calendar.meetings` / `vehicles.next_event`, minutes_to≈329). Uma day-trade 002 buy+stop atravessaria o anúncio (~flatten 19:30). Exige direção + mecanismo + baseline pontuável.
2. **Veículo existe; path de política precificada não.** TLT/IEF cotáveis com ATR/rvol, mas `policy_odds=null` e statement `pending_release`. Sem odds/statement não afirmo que o mercado está longo/curto demais para o resultado de hoje. Duration já subiu (TLT +~4% / 20d; 10y −18 bp / 1m) — comprar TLT *into* FOMC seria perseguir o rally sem âncora de expectativa.
3. **BLS não fecha sozinho o 2.º canal para uma buy-day-trade.** Labor soft (payrolls +29k; unemp 4,2%) + core CPI ~2,6% yoy *podem* inclinar dovish, mas CPI headline mom quente (0,65%) e **INJECT**: canal único parte; yields→USD host ~50,5%. Sem odds como 2.º canal de *preço*, fico sem mecanismo «mercado errado».
4. **FX / UUP:** EURUSD e FXE fracos, UUP firme — coerente com USD bid, mas a forma «higher yields → stronger USD» é coin-flip no prior. Sem odds Fed + sem 2.º canal independente, não proponho buy UUP (nem buy FXE).
5. **EX-99.1 ≠ tese de evento day-trade hoje.** Factos parseados sem estimate/consensus; catalisadores CHE/DECK/NVR já no tape (DECK repriced). Sem baseline de surpresa não há forecast pontuável de over/under-reaction para buy stop-limit.
6. **Teorias contraditórias (lado a lado, sem ordem):**
   - **(A)** Labor soft + duration bid → FOMC dovish → long TLT / short USD pós-print.
   - **(B)** Headline CPI mom quente + rally já feito → risco de hawkish surprise / fade duration; sleeve 002 só permite **buy**, logo fade TLT não é expressável aqui.
   - **(C)** Pacote sem odds/statement → qualquer direção pré-18:00 é inventada.
   - MAC age com **(C)**; **(A)** e **(B)** ficam registadas como contexto.
7. **Prior INJECT (não evidência):** exigir 2.º canal; us_mkt n pequeno; bandas de confiança só onde pagam. Aqui não há `p` de transmissão ancorado em odds/statement para bandar.
8. **Refutação aceite (quando deixo de abster-me):** freeze com (i) odds Fed licence-cleared *ou* statement FOMC no pacote pós-18:00, **e** (ii) 2.º canal alinhado, **e** (iii) veículo + stop cotável no mesmo freeze — *ou* EX-99.1 + estimate/consensus + preço para um beat/miss pontuável em holding. Até lá, abstain.
9. **Custo de abster-me:** zero risco táctico novo MAC; core/buyback 002 seguem ORQ/EXE. Custo de oportunidade: drift pós-FOMC/ECB não capturado — aceito sem forecast honesto.

## Mecanismo
Não afirmo que o mercado está certo. Afirmo que **este** pacote, apesar de veículos + BLS + EX-99.1 + rates/FX, **ainda não** contém um path de política precificado nem um beat/miss com baseline — logo não há mecanismo pontuável para buy+day-trade+stop-limit atravessando o FOMC.

## Evidência citada (só este pacote)
`00_pacote.json` (sha `8d9930e51…`); `vehicles` / `vehicles.next_event` / `vehicles.session`; `T:price:validated:iex:TLT:2026-10-27`; `T:price:validated:iex:IEF:2026-10-27`; `T:price:validated:iex:FXE:2026-10-27`; `T:price:validated:iex:UUP:2026-10-27`; `T:price:series:iex:TLT`; `T:price:rvol20:iex:TLT`; `T:price:atr20:iex:TLT`; `T:rates:ust:10Yr:2026-10-27`; `T:rates:ust:chg:10Yr:1w`; `T:rates:ust:chg:10Yr:1m`; `T:rates:ust:spread:10y2y:2026-10-27`; `T:rates:fed_h15:RIFSPFF:2026-10-26`; `T:fx:ecb:eurusd:2026-10-27`; `T:fx:ecb:eurusd:chg:1w`; `T:fx:ecb:eurusd:chg:1m`; `T:macro:bls:CES0000000001:2026-09`; `T:macro:bls:LNS14000000:2026-09`; `T:macro:bls:CES0500000003:2026-09`; `T:macro:bls:CUSR0000SA0:2026-09`; `T:macro:bls:CUSR0000SA0L1E:2026-09`; `fed_policy` (press + `policy_odds` null + `statement_hook`); `calendar.meetings` (`fomc_public_schedule`, `ecb_public_schedule`); `T:sec:8k:ex99:0000019584-26-000022:revenue`; `T:sec:8k:ex99:0000019584-26-000022:diluted_eps`; `T:sec:8k:ex99:0000910521-26-000028:revenue`; `T:sec:8k:ex99:0000910521-26-000028:diluted_eps`; `T:price:validated:iex:DECK:2026-10-27`; `T:price:validated:iex:CHE:2026-10-27`; `E:portfolio:holdings`; `E:news:benzinga:batch`; `gaps`; `learning_meta` (excluído como evidência).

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
  "abstain_reason": "Vehicles+BLS+EX-99.1+rates/FX present, but Fed odds still licence-gap and FOMC statement pending_release; no estimate baseline next to EX-99.1; no 2nd priced channel for buy day-trade through 18:00 decision"
}
```

## Bloqueios novos / remanescentes → ORQ
1. **Odds Fed** licence-cleared no pacote (único âncora de path precificado pré-statement).
2. **Statement FOMC** no freeze pós-18:00 (`statement_hook` já existe).
3. **Estimate/consensus** ao lado de `T:sec:8k:ex99:*` (senão EX-99.1 não fecha beat/miss).
4. **BLS vintage anterior** (revisões payroll/CPI).
5. **ECB decision RSS** pós-decisão 29 out.
6. Nota operacional: sleeve 002 = **buy-only** → se a leitura honesta for fade duration, MAC não tem expressão táctica mesmo com veículo shortable.

## Nota ao JUI
Abstain válido sob convocatória r3. Não registar forecast táctico MAC para 2026-10-28 r3.
