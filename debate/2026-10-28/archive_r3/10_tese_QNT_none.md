# DAC 2026-10-28 · r3 (veículos + EX-99.1 + BLS) · ronda 0 às cegas · QNT — Sem tese hoje

- **Autor:** QNT
- **Id:** `none`
- **Pacote:** `debate/2026-10-28/00_pacote.json`
  - ficheiro sha256 `8d9930e51d431985c98158034128cbdc92704d1fa2b89856530bdb98b3195ef7`
  - `bundle_sha256` `cb9a0ee081bdfa4e6646b40f3613728e340d9695b764679f4db77a82456897cc`
  - `information_cutoff` `2026-10-28T12:30:45+00:00`
- **Prior (não evidência):** `INJECT_QNT.md` / `QNT.md` — arte: encolher para BASE sem edge; `#-print momentum z` (ust10y/eurusd) e `#m excess momentum` (us_mkt) **exigem 2.º canal independente**; `learning_meta` do pacote **não** é evidência (convocatória).
- **Decisão:** **Sem tese tática** (nenhuma ordem buy / day-trade / stop-limit).

## Passos numerados (M0+)

1. Li o pacote r3 e `02_convocatoria_r3.md` (hash confere). **Não** li `10_tese_MAC_*` nem `archive_r2/`.
2. Veículos macro presentes e paper-tradable [`vehicles`]: `TLT`/`IEF`/`FXE`/`UUP` com séries + `T:price:rvol20` / `T:price:atr20`. Sessão à cutoff: **pre_market**; **329 min** até FOMC 18:00 UTC [`vehicles.minutes_to_next_event` / `next_event`]. Isto fecha a lacuna r2 «sem veículo duration».
3. Canal duration (mesmo factor, **não** 2 canais):
   - `TLT` [`T:price:series:iex:TLT`]: z20≈**+2,68**, r20≈**+4,3%**, last 81,64 [`T:price:validated:iex:TLT:2026-10-27`].
   - `IEF` [`T:price:series:iex:IEF`]: z20≈**+2,55**, r20≈**+1,8%**, last 91,09.
   - UST10Y [`T:rates:ust:series:10Yr`]: z20 Δ yield ≈ **−2,66**; nível 4,99%; chg 1w −13 bp [`T:rates:ust:chg:10Yr:1w`].
   - TLT/IEF preço ↔ yield longo são o **mesmo** canal de duration. Contar TLT + UST10Y como «2.º canal» seria double-count. Forma exacta do failure mode INJECT `#-print momentum z` em ust10y.
4. Candidato a 2.º canal — BLS Sept [`bls_prints` / `T:macro:bls:*:2026-09`]:
   - Payrolls MoM **+29k** (prelim); unemp **4,2%** (+0,1); AHE yoy ≈3,0%; CPI mom ≈**+0,65%** / yoy ≈3,7%; core mom ≈+0,33% / yoy ≈2,6%.
   - Leitura **mista** (labor suave vs CPI mom quente) — **não** é um impulso dovish limpo para buy TLT.
   - Sem vintage anterior [`gaps` / `revision_baseline_vintage=null`]; sem consenso no pacote → não há surpresa citável. Níveis já publicados (mês 2026-09), não um print de hoje.
5. Candidato a 2.º canal — Fed [`fed_policy`]:
   - EFFR 3,88 [`T:rates:fed_h15:RIFSPFF:2026-10-26`]; statement **pending** 18:00; **odds = gap licence** [`policy_odds=null`]. Sem expectativa de mercado, não há mispricing mensurável pré-FOMC.
6. EX-99.1 [`sec_ex99` / `sec_ex99_outputs`]: 9 filings (CHE/NVR/DECK/CNC/COR/ELV/META/INTA/MEDP) com revenue/EPS e alguma guidance (ex. DECK/ELV raise). **Sem consenso/street** no pacote → sem PEAD pontuável (beat/miss). Filings já aceites (22–27 out); não fecham o canal duration nem justificam buy day-trade equity no dia do FOMC.
7. us_mkt: `SPY` z20≈+0,52 / r20≈+0,7% — sem `#m excess momentum`. FX: `FXE` z20≈−0,33; `UUP`≈−0,29; eurusd skill≈0 → BASE; ECB amanhã.
8. Notícias Benzinga: metadados sem direção; GDELT vazio [`gaps`].
9. Day-trade buy/stop-limit em TLT/IEF **antes** do statement FOMC, sem odds e sem 2.º canal independente, seria exposição a salto binário — não um forecast scorable com `pre_debate_p` justificado vs baseline.
10. Conclusão: **abster**. r3 resolve veículos; **não** resolve 2.º canal independente + FOMC sem odds/statement.

## Campos de tese (vazios de propósito)

| Campo | Valor |
|---|---|
| Ativo / ação | — |
| Mecanismo | — |
| Evidência (só ids deste pacote) | `T:price:series:iex:TLT`; `T:price:series:iex:IEF`; `T:price:validated:iex:TLT:2026-10-27`; `T:price:validated:iex:IEF:2026-10-27`; `T:price:rvol20:iex:TLT`; `T:price:atr20:iex:TLT`; `T:rates:ust:series:10Yr`; `T:rates:ust:10Yr:2026-10-27`; `T:rates:ust:chg:10Yr:1w`; `T:macro:bls:CES0000000001:2026-09`; `T:macro:bls:CUSR0000SA0:2026-09`; `T:macro:bls:CUSR0000SA0L1E:2026-09`; `T:macro:bls:LNS14000000:2026-09`; `fed_policy` / `T:rates:fed_h15:RIFSPFF:2026-10-26`; `vehicles.*`; `sec_ex99_outputs` (ids EX-99.1); `gaps` |
| Forecast pontuável | **N/A** |
| `pre_debate_p` | **N/A** |
| Baseline | **N/A** |
| Refutação antecipada | Reabriria (ex. buy TLT/IEF stop-limit) se houvesse 2.º canal **independente** do preço/yield (surpresa oficial citável vs expectativa no pacote, ou statement/odds pós-release) alinhado com duration, fora de lacuna de odds, com stop em ATR/rvol do pacote. |
| Stop | **N/A** |

## Metacognição M0 (sem aposta)

```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "no_tactical_thesis_r3",
  "new_evidence": [],
  "note": "r3: TLT/IEF vehicles exist but same duration channel as ust10y print-mom-z; BLS Sept mixed+no consensus; FOMC odds/statement gap; EX-99 levels without street; abstain."
}
```

## Honestidade

ORQ entregou o que r2 pediu (veículos + EX-99.1 + BLS). Ainda assim: **mesmo canal com ticker** ≠ 2.º canal; BLS misto sem surpresa; FOMC sem odds. «Sem tese» continua correcta sob INJECT. `learning_meta` ignorado como evidência.
