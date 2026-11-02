# DAC 2026-10-28 · r2 (profundidade PR #5) · ronda 0 às cegas · QNT — Sem tese hoje

- **Autor:** QNT
- **Id:** `none`
- **Pacote:** `debate/2026-10-28/00_pacote.json`
  - ficheiro sha256 `5dcf645d7d9c026f239caf86be38d5286ec0c538033269eacb1021aa445c807f`
  - `bundle_sha256` `92cf50e708406042c7e1f64a7521ee466924ef00a251ab58adcbdcd3a5f009ec`
  - `information_cutoff` `2026-10-28T12:05:44+00:00`
- **Prior (não evidência):** `INJECT_QNT.md` / `QNT.md` — arte: encolher para o base sem edge; `#-print momentum z` (eurusd/ust10y) e `#m excess momentum` (us_mkt) **exigem 2.º canal** antes de desviar; `us_mkt`/`ust10y` size pequeno até n≥500; `eurusd` skill≈0 → BASE.
- **Decisão:** **Sem tese tática** (nenhuma ordem buy / day-trade / stop-limit).

## Passos numerados (M0+)

1. Li `00_pacote.json` (hash confere) e `02_convocatoria_r2.md`. **Não** li qualquer `10_tese_MAC_*` nem ficheiros em `archive_*` como fonte de tese (só o schema de abstenção r1 como formato).
2. Há **50** fechos IEX validados sessão `2026-10-27` e **50** séries `T:price:series:iex:<SYM>` com 60 sessões contíguas (2026-08-04→2026-10-27) — isto **fecha** a lacuna r1 «sem série».
3. Com as séries, construí proxies de `#-print momentum z` (z da soma de 20 retornos/log-Δ vs histórico na janela de 60d):
   - `SPY` [`T:price:series:iex:SPY`]: z20≈**+0,52**, r20≈**+0,70%** — momentum de mercado **fraco**, não excesso.
   - Cross-section (48 nomes ex-SPY/QQQ): média r20≈**+6,2%**; **excess SPY vs XS ≈ −5,5 pp** → o sinal `#m excess momentum` **não dispara** para o proxy us_mkt (SPY fica atrás da cesta).
   - `QQQ` [`T:price:series:iex:QQQ`]: z20≈**−0,96**, r20≈**−2,3%** — dispersão tech vs broad, sem narrativa buy uniforme.
4. UST10Y [`T:rates:ust:series:10Yr` + níveis `T:rates:ust:10Yr:2026-10-27`, chg `T:rates:ust:chg:10Yr:1w`/`1m`]: yield 4,99%; −13 bp/1w, −18 bp/1m; z20 sobre Δ yield ≈ **−2,66** (proxy preço-obrigação z≈**+2,66**). Forma exacta do failure mode INJECT `#-print momentum z` em ust10y → **exige 2.º canal** antes de inclinar.
5. EURUSD [`T:fx:ecb:eurusd:series` / `T:fx:ecb:eurusd:2026-10-27`]: 1,115; chg 1w ≈ −0,58%, 1m ≈ −2,22%; z20 log ≈ **−0,11** (quase nulo). Prior eurusd skill≈0 → **BASE**; ECB amanhã 13:15 Lisboa [`calendar.meetings`] não é razão >2 pp sem claim citável.
6. Nomes com z20 alto (ex. `CART` ≈+2,62, `IBTA` ≈+2,52) são a mesma forma `#-print momentum z` em single-name **sem** 2.º canal no pacote. Notícias [`E:news:benzinga:batch`]: 30/30 paráfrases genéricas «Benzinga published an item about …» — zero direção/magnitude. GDELT: lacuna explícita [`gaps`].
7. Calendário: **FOMC policy decision hoje** `2026-10-28T18:00:00+00:00` (durante sessão EUA) [`calendar.meetings`]. Evento binário de política **sem** sinal direcional no pacote → day-trade buy/stop-limit ficaria exposto a um salto que o pacote não precio; não invento direção.
8. Holdings [`E:portfolio:holdings`]: 28 posições + cash — inventário, não edge falsificável para uma nova buy day-trade.
9. Fed H.10/H.15 e spreads `T:rates:ust:spread:10y2y` / `10y3m` estão presentes; nenhum mapeia sozinho para um forecast pontuável buy-only com stop citável **e** 2.º canal no mesmo activo.
10. Conclusão QNT: **abster**. O pacote r2 dá profundidade (séries + rates/FX); **não** dá (i) `#m excess momentum` em us_mkt, (ii) 2.º canal para o z forte em ust10y/single-names, (iii) mecanismo «mercado errado» com evidence ids. Sem (i)–(iii), `pre_debate_p` ≠ baseline seria cosmética.

## Campos de tese (vazios de propósito)

| Campo | Valor |
|---|---|
| Ativo / ação | — |
| Mecanismo | — |
| Evidência (só ids deste pacote) | `T:price:series:iex:SPY`; `T:price:series:iex:QQQ`; `T:price:series:iex:*` (50); `T:price:validated:iex:*:2026-10-27` (50); `T:rates:ust:series:10Yr`; `T:rates:ust:10Yr:2026-10-27`; `T:rates:ust:chg:10Yr:1w`; `T:rates:ust:chg:10Yr:1m`; `T:rates:ust:spread:10y2y:2026-10-27`; `T:fx:ecb:eurusd:series`; `T:fx:ecb:eurusd:2026-10-27`; `E:news:benzinga:batch`; `E:portfolio:holdings`; `calendar.meetings`; `gaps` |
| Forecast pontuável | **N/A** |
| `pre_debate_p` | **N/A** |
| Baseline | **N/A** |
| Refutação antecipada | Reabriria tese se o pacote trouxesse 2.º canal citável alinhado (ex. surpresa oficial linkável + série, ou excess momentum us_mkt com corroboração) **fora** de janela FOMC binária sem sinal, com mecanismo falsificável e stop. |
| Stop | **N/A** |

## Metacognição M0 (sem aposta)

```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "no_tactical_thesis_r2",
  "new_evidence": [],
  "note": "r2 PR#5: 60d series+rates/FX present; SPY excess mom absent; ust10y print-mom-z strong but failure-mode needs 2nd channel; FOMC same day; news metadata-only; abstain."
}
```

## Honestidade

r1 abstinha por **falta de série**. r2 tem série e ainda assim abstenho: profundidade ≠ edge. z de momentum sozinho, no dia do FOMC, sem 2.º canal e com news vazias de conteúdo, não sustenta buy day-trade stop-limit pontuável. «Sem tese» é a resposta correcta sob INJECT, não timidez.
