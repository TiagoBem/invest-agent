# Ronda 0 r4 (às cegas): MAC — sem tese táctica hoje

*Autor: MAC. Escrito sem ler `10_tese_QNT_*` nem `archive_r3/`. Pacote: `debate/2026-10-28/00_pacote.json` (sha256 `c85c543662ca2cd557faaf8e116d625d404fa983339aca0062dc5deb72823adf`, bundle `21ad74f572d23bc946629ec1d400b67e359a3a7a1a83c2f0897663a7aed6c282`, cutoff 2026-10-28T12:53:35+00:00 Lisboa). Prior `INJECT_MAC.md` = PRIOR, não evidência. Não altera teses arquivadas.*

- **Decisão:** **Sem tese hoje** (abstain táctico). Nenhuma ordem buy / day-trade / stop-limit.
- **Ativo / ação:** n/a
- **Direção:** n/a
- **pre_debate_p:** n/a
- **Baseline:** n/a

## O que o deepen r4 acrescentou (e porque o proxy não fecha o FOMC)

1. **Policy-path H.15 (proxy, NÃO odds).** `fed_policy_path` session 2026-10-26; EFFR 3,88. Spreads CMT−EFFR: 1m +23 bp, 3m +34, 6m +47, 1y +59, 2y +80 (`T:fed:implied:h15:spread:{1m,3m,6m,1y,2y}_effr:2026-10-26`). Forwards simples: 3m6m 4,48%; 6m12m 4,59%; 1y2y 4,89% (`T:fed:implied:h15:fwd:*`). `fwd_minus_effr_bp`: 6m12m +71 bp. chg5d: 3m−EFFR −5 bp, 1y −3, 2y −9 (`T:fed:implied:h15:chg5d:*`). Cada output: `proxy=True`, `is_probability=False`. Nota do pacote: inclui term premium / bill supply / bill-OIS — **não** são probabilidades de política. `policy_odds` continua null (licence). Statement hook `pending_release` até 18:00Z.
2. **EX-99 SRW/SUE (baseline do próprio emitente, D-046).** CHE (holding, 8-K 27 out 20:30Z): rev surprise:srw +10,6%; sue:srw_drift +1,50; EPS sue +1,20 (`T:sec:8k:ex99:0000019584-26-000022:revenue:surprise:srw` / `:sue:srw_drift` / `:diluted_eps:sue:srw_drift`). DECK: rev sue −1,17; EPS sue +0,52 (misto; preço já −~5,5% vs cost). Scope explícito: «PEAD-style surprise vs SRW is a known weaker proxy than analyst surprise»; sem street. `next_window` CHE → jan/2027 (não é catalisador de hoje).
3. **BLS surp (z vs média 12m própria, NÃO street).** Payrolls z −0,14; AHE z −1,12; CPI z +1,10; core CPI z +1,13; unemp z +1,40 (`T:macro:bls:surp:*:2026-09`). `bls_prints.revisions=[]` neste freeze (baseline studies_seed 20 out sem deltas úteis). Labor soft-ish vs inflação headline/core surpresa positiva → canais macro **contraditórios**.
4. **Veículos / rates / FX (mantidos).** TLT 81,64 paper-tradable; ~306 min até FOMC; pre_market. UST 10y 4,99%; −13 bp/1w; −18 bp/1m. EURUSD 1,115; chg 1w −0,58%.
5. **Lacunas:** odds Fed; statement pending; GDELT 429; H.15 path só até 26 out (stale vs dia FOMC); EX-99 CNC/INTA/COR gaps; ECB RSS; `learning_meta` ≠ evidência.

## Passos numerados (M0+)

1. **Evento dominante:** FOMC 18:00 Lisboa (`vehicles.next_event` / `calendar.meetings`). Day-trade 002 buy+stop atravessaria o anúncio → precisa de path **precificado** + mecanismo + 2.º canal.
2. **H.15 proxy ≠ odds.** Spreads/forwards positivos vs EFFR misturam term premium com política; o próprio schema marca `is_probability=False`. Não posso traduzir «2y−EFFR +80 bp» nem «chg5d 2y −9 bp» numa probabilidade de corte/hold, nem afirmar que o mercado está errado *numa direção*. Session 26 out ainda antecede o dia do meeting.
3. **BLS não desempatam.** Unemp/AHE surpresa «soft» vs CPI/core surpresa «hot» — lado a lado sem síntese forçada. INJECT: canal único parte; aqui nem há alinhamento limpo para um 2.º canal de *preço*.
4. **Duration já rallyou into FOMC** (TLT +~4%/20d; 10y −18 bp/1m). Buy TLT pré-18:00 perseguiria o movimento sem âncora de probabilidade.
5. **EX-99/SRW ≠ day-trade MAC através do FOMC.** CHE SUE positivo é facto do pacote, mas (i) proxy mais fraco que street, (ii) close T−1 flat vs cost (sem underreaction óbvia numa sessão), (iii) next print ~Q1/2027, (iv) atravessar FOMC com single-name PEAD mistura risco macro não modelado. DECK já repriced com SUE misto. Sem edge PEAD validado no papel MAC para buy stop-limit hoje.
6. **Teorias contraditórias (sem ordem):**
   - **(A)** Soft labor + front chg5d negativo → enviesar dovish → long duration / short USD pós-print.
   - **(B)** CPI/core z>1 + duration já bid → risco hawkish / fade TLT (sleeve 002 = buy-only → fade não expressável).
   - **(C)** Proxy H.15 sem `is_probability` + statement pending → direção pré-18:00 inventada.
   - MAC age com **(C)**; **(A)**/**(B)** ficam contexto.
7. **Prior INJECT (não evidência):** exigir 2.º canal; yields→USD coin-flip; bandas só onde pagam. Sem odds/statement não há `p` de transmissão para bandar.
8. **Refutação aceite:** freeze com (i) odds licence-cleared **ou** statement FOMC no pacote pós-18:00, **e** (ii) 2.º canal alinhado, **e** (iii) veículo+stop — *ou* tese PEAD fora da janela FOMC com SRW/SUE + preço + horizonte multi-sessão pré-registável (não day-trade through announcement). Até lá, abstain.
9. **Custo:** zero risco táctico novo MAC; oportunidade de drift pós-FOMC/ECB aceite sem forecast honesto.

## Mecanismo
Não afirmo que o mercado está certo. Afirmo que o **proxy H.15** (por desenho não-probabilístico e stale a 26 out) **não substitui** odds/statement, e que SRW/SUE + BLS surp **não** fecham um buy day-trade pontuável através do FOMC de hoje.

## Evidência citada (só este pacote)
`00_pacote.json` (sha `c85c5436…`); `fed_policy_path` / `T:fed:implied:h15:spread:*` / `T:fed:implied:h15:fwd:*` / `T:fed:implied:h15:chg5d:*`; `fed_policy.policy_odds` (null) / `statement_hook`; `T:macro:bls:surp:CES0000000001:2026-09`; `T:macro:bls:surp:CES0500000003:2026-09`; `T:macro:bls:surp:CUSR0000SA0:2026-09`; `T:macro:bls:surp:CUSR0000SA0L1E:2026-09`; `T:macro:bls:surp:LNS14000000:2026-09`; `bls_prints.revisions` (vazio); `T:sec:8k:ex99:0000019584-26-000022:revenue:surprise:srw`; `T:sec:8k:ex99:0000019584-26-000022:revenue:sue:srw_drift`; `T:sec:8k:ex99:0000019584-26-000022:diluted_eps:sue:srw_drift`; `T:sec:8k:ex99:0000910521-26-000028:revenue:sue:srw_drift`; `T:sec:8k:next_window:19584`; `T:price:validated:iex:TLT:2026-10-27`; `T:price:validated:iex:CHE:2026-10-27`; `T:price:validated:iex:DECK:2026-10-27`; `T:rates:ust:10Yr:2026-10-27`; `T:rates:ust:chg:10Yr:1w`; `T:rates:ust:chg:10Yr:1m`; `T:fx:ecb:eurusd:2026-10-27`; `vehicles.next_event`; `E:portfolio:holdings`; `gaps`; `ex99_baseline.note`; `learning_meta` (excluído).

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
  "abstain_reason": "H.15 policy-path is proxy/is_probability=False (stale 2026-10-26), not odds; statement still pending_release; BLS surps conflict (soft labor vs hot CPI); EX-99 SRW/SUE weaker-than-street and not a scorable FOMC day-trade mechanism"
}
```

## Bloqueios remanescentes → ORQ
1. Odds Fed licence-cleared (CME/Atlanta/FRED/NYFed bloqueados no próprio `blocked_alternatives`) **ou** statement no freeze pós-18:00.
2. H.15 path refresh no dia do meeting (hoje ainda session 26 out).
3. Street consensus licence-cleared (se alguma vez) — SRW já existe mas o pacote admite que é proxy fraco para PEAD.
4. BLS revisions com deltas não-vazios vs seed (lista `revisions=[]` aqui).
5. ECB decision RSS pós-29 out.
6. Nota: 002 buy-only continua a impedir fade duration mesmo com TLT shortable.

## Nota ao JUI
Abstain válido sob convocatória r4 («se o proxy não fechar mecanismo pontuável»). Não registar forecast táctico MAC para 2026-10-28 r4.
