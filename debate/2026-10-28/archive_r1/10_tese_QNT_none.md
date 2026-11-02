# DAC 2026-10-28 · r1 (redo D-111) · ronda 0 às cegas · QNT — Sem tese hoje

- **Autor:** QNT
- **Id:** `none`
- **Pacote:** `debate/2026-10-28/00_pacote.json`
  - ficheiro sha256 `8c341a26d067857ad81ec58566b53c0759471d6789c7792292ec3aa073af1afb`
  - `bundle_sha256` `ed165bd620bed02a6309b0caa21fcf598b7e39a53bd251f3ad53d3ecea71899c`
  - `information_cutoff` `2026-10-28T10:25:38+00:00`
- **Prior (não evidência):** `INJECT_QNT.md` — arte: encolher para o base quando o sinal quant não tem edge no pacote; failure mode dominante `#-print momentum z` exige 2.º canal; `us_mkt` ainda amostra fina (n≪500) → size pequeno / BASE+tilt.
- **Decisão:** **Sem tese tática** (nenhuma ordem buy / day-trade / stop-limit).

## Passos numerados (M0+)

1. Li o pacote r1 e a `02_convocatoria_r1.md`. **Não** li qualquer `10_tese_MAC_*`.
2. Há **27** fechos IEX validados (sessão `2026-10-27`, SIP cross-check `pass`) sob ids `T:price:validated:iex:<SYM>:2026-10-27` [`00_pacote.json` → `prices` / `evidence_keys.prices`]. É **um** print por símbolo, não uma série.
3. Sem série de prints no pacote, **não** posso construir o sinal `#-print momentum z` nem bandas de confiança |p−0.5| com evidence id. Inventar momentum seria leakage / especulação fora do pacote.
4. Holdings paper estão disponíveis [`E:portfolio:holdings`]: 28 posições + cash 87314.87. Mark-to-close vs `avg_cost` mostra dispersão (ex.: CART ≈ +16,5% vs custo; FICO ≈ −15,2%; DECK ≈ −5,5%) — útil para inventário, **não** é por si um edge day-trade falsificável.
5. Notícias [`E:news:benzinga:batch`]: 30 itens de **metadados**; paráfrases do tipo «Benzinga published an item about X» sem direção, magnitude nem claim verificável. Não sustentam mecanismo «o mercado está errado».
6. Lacuna explícita: `gaps` = `news: GDELT fetch failed` [`00_pacote.json` → `gaps`]. Canal de notícias incompleto.
7. Calendário: **FOMC policy decision** hoje `2026-10-28T18:00:00+00:00` (durante a sessão EUA) e BCE amanhã [`00_pacote.json` → `calendar.meetings`]. Evento macro de alta volatilidade **sem** sinal direcional quant no pacote → razão para **não** forçar day-trade, não para inventar um.
8. BLS no dia: Employment Dynamics / Metropolitan Area Employment 14:00 UTC [`calendar.bls`] — mais ruído de calendário, sem mapeamento preço←→evento no pacote.
9. Prior INJECT (não evidência): em `us_mkt` size pequeno até n≥500; em falhas, momentum z sem 2.º canal. O pacote não oferece 2.º canal (preço multi-print ou fundamental pontuável ligado ao ativo).
10. Conclusão QNT: **abster**. Uma buy day-trade com stop-limit exigiria (i) mecanismo com evidence ids, (ii) `pre_debate_p` ≠ baseline justificado, (iii) stop citável. Hoje falham (i) e (ii); (iii) seria cosmética.

## Campos de tese (vazios de propósito)

| Campo | Valor |
|---|---|
| Ativo / ação | — |
| Mecanismo | — |
| Evidência (só ids deste pacote) | `T:price:validated:iex:*:2026-10-27` (27 ids); `E:portfolio:holdings`; `E:news:benzinga:batch`; `calendar.meetings` (FOMC/ECB); `calendar.bls`; `gaps` |
| Forecast pontuável | **N/A** |
| `pre_debate_p` | **N/A** |
| Baseline | **N/A** |
| Refutação antecipada | Reabriria tese se o pacote trouxesse ≥2 canais citáveis (ex. série de preços + surpresa oficial linkável) com mecanismo falsificável e stop. |
| Stop | **N/A** |

## Metacognição M0 (sem aposta)

```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "no_tactical_thesis_r1",
  "new_evidence": [],
  "note": "r1 D-111: prices/news/holdings present but insufficient for QNT edge; no sizing."
}
```

## Honestidade

O pacote r1 **resolve** a abstenção da manhã por falta total de preço/holdings/news. **Não** resolve a ausência de edge quant day-trade. Preço de ontem + metadados Benzinga + FOMC no mesmo dia ≠ tese.
