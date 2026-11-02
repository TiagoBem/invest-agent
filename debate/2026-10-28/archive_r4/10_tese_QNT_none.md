# DAC 2026-10-28 · r4 (H.15 policy-path + EX-99 SRW/SUE + BLS surp) · ronda 0 às cegas · QNT — Sem tese hoje

- **Autor:** QNT
- **Id:** `none`
- **Pacote:** `debate/2026-10-28/00_pacote.json`
  - ficheiro sha256 `c85c543662ca2cd557faaf8e116d625d404fa983339aca0062dc5deb72823adf`
  - `bundle_sha256` `21ad74f572d23bc946629ec1d400b67e359a3a7a1a83c2f0897663a7aed6c282`
  - `information_cutoff` `2026-10-28T12:53:35+00:00`
- **Prior (não evidência):** `INJECT_QNT.md` — `#-print momentum z` / `#m excess momentum` exigem 2.º canal **independente**; arte = BASE sem edge; `learning_meta` **não** é evidência; proxies H.15 têm `proxy=True`/`is_probability=False` (não são odds).
- **Decisão:** **Sem tese tática** (nenhuma ordem buy / day-trade / stop-limit).

## Passos numerados (M0+)

1. Li o pacote r4 e `02_convocatoria_r4.md` (hash confere). **Não** li `10_tese_MAC_*` nem `archive_r3/`.
2. Duration (inalterado na forma): `TLT` z20≈+2,7 / `IEF`≈+2,6 alinhados com UST10Y z Δ≈−2,7 — canal `#-print momentum z` ust10y; failure mode INJECT pede 2.º canal.
3. **Novo canal front-end** [`fed_policy_path` / `T:fed:implied:h15:*`], sessão H.15 **2026-10-26**, `proxy=True`, `is_probability=False`:
   - Spreads CMT−EFFR: 3m **+34 bp**, 2y **+80 bp**; fwds 3m6m **4,48** / 6m12m **4,59** / 1y2y **4,89** vs EFFR **3,88** → path **acima** do EFFR (não um corte implícito limpo).
   - chg5d: 2y−EFFR **−9 bp**, 3m−EFFR **−5 bp** (algum alívio de 5d), mas o **nível** do proxy continua a precificar front-end elevado.
   - Isto é mecanicamente separado de TLT/10y, mas **não confirma** buy-duration: duration rally + front-end ainda largo vs EFFR = tensão, não corroboração dovish. Sem `policy_odds` [`gaps` / `policy_odds=null`]; statement FOMC **pending** 18:00; ~306 min ao evento [`vehicles`].
4. **BLS surp** [`T:macro:bls:surp:*:2026-09`], `is_estimate=True`, z vs média 12m **sem street**:
   - Payrolls z≈**−0,14**; AHE z≈**−1,12**; unemp z≈**+1,40** (labor mais fraco).
   - CPI z≈**+1,10**; core z≈**+1,13** (inflação mom **quente**).
   - `revisions` no pacote = **[]** (baseline seed citada, sem deltas de revisão utilizáveis).
   - 2.º canal **conflituoso** para duration — não um impulso único.
5. **EX-99 SRW/SUE** [`…:surprise:srw` / `…:sue:srw_drift`], baselines `is_estimate` do próprio emitente (não street):
   - CHE: rev SUE≈**+1,50**, eps SUE≈**+1,20**; DECK eps surp≈+27% vs SRW mas rev SUE negativo; META eps surp enorme vs SRW; NVR SUE negativo.
   - Preços pós-filing já no pacote: CHE **desceu** na sessão do accept; META/ELV/INTA fracos — sem residual day-trade óbvio «mercado ainda errado».
   - Sem hipótese PEAD pré-registada para day-trade stop-limit; next_window aponta a **jan/2027** — horizonte ≠ flatten no close de hoje. FOMC binário no mesmo dia mata PEAD tático.
6. us_mkt: SPY sem excess momentum; eurusd/FXE≈BASE.
7. Conclusão: r4 adiciona canais honestos; **nenhum** fecha (mecanismo + forecast pontuável + stop) para buy day-trade **antes** do statement sem odds. **Abster.**

## Campos de tese (vazios de propósito)

| Campo | Valor |
|---|---|
| Ativo / ação | — |
| Mecanismo | — |
| Evidência (só ids deste pacote) | `T:price:series:iex:TLT`; `T:price:series:iex:IEF`; `T:rates:ust:series:10Yr`; `T:fed:implied:h15:spread:2y_effr:2026-10-26`; `T:fed:implied:h15:fwd:6m12m:2026-10-26`; `T:fed:implied:h15:chg5d:2y_effr:2026-10-26`; `T:rates:fed_h15:RIFSPFF:2026-10-26`; `T:macro:bls:surp:CES0000000001:2026-09`; `T:macro:bls:surp:CUSR0000SA0:2026-09`; `T:macro:bls:surp:CUSR0000SA0L1E:2026-09`; `T:macro:bls:surp:LNS14000000:2026-09`; EX-99 `…:sue:srw_drift` / `…:surprise:srw` (CHE/DECK/META/…); `vehicles.*`; `gaps` |
| Forecast pontuável | **N/A** |
| `pre_debate_p` | **N/A** |
| Baseline | **N/A** |
| Refutação antecipada | Reabriria após statement/odds citáveis, ou se front-end proxy + BLS (ou surpresa oficial) apontassem **o mesmo sentido** que duration com stop em ATR do pacote; ou PEAD com street + janela sem evento de política binário no mesmo dia. |
| Stop | **N/A** |

## Metacognição M0 (sem aposta)

```json
{
  "pre_debate_p": null,
  "post_debate_p": null,
  "change_reason": "no_tactical_thesis_r4",
  "new_evidence": [],
  "note": "r4: H.15 front-end proxy exists but levels still wide vs EFFR (not dovish confirm); BLS surp mixed soft-labor/hot-CPI; EX-99 SRW SUE not day-tradeable into FOMC; odds/statement still gap; abstain."
}
```

## Honestidade

ORQ entregou o 2.º canal pedido (front-end ≠ duration ticker). Avaliei-o: **proxy ≠ odds**, e o nível do path **não** valida buy TLT no dia do FOMC com CPI surp quente. SUE vs SRW ≠ street. «Sem tese» mantém-se correcta.
