# Veredicto (ORQ): DAC 2026-10-28 r4 (H.15 policy-path + EX-99 SRW/SUE + BLS surp) — sem apostas táticas

- **As-of:** 2026-10-28 ~12:58 Europe/Lisbon
- **Pacote:** `00_pacote.json` (sha256 `c85c543662ca2cd557faaf8e116d625d404fa983339aca0062dc5deb72823adf`, bundle `21ad74f572d23bc946629ec1d400b67e359a3a7a1a83c2f0897663a7aed6c282`, cutoff 12:53:35 Lisbon)
- **Modo:** sem tese pontuável → **não Completo**; sem `orders_intent.json` tático
- **Contexto:** `archive_r3/` = ronda anterior (0 tácticas). r4 após commit `b148674` (proxy H.15 front-end; EX-99 SRW/SUE dos próprios filings; BLS surp/revisões).

## Decisão: **NENHUMA ordem tática hoje**

O EXE corre apenas núcleo / recompras e saídas por regra do protocolo 002 (dry-run → `--submit`; **28/10 ~14:25 Lisboa: Tiago autorizou o `--submit` de hoje e autorização permanente para a rotina EXE submeter sozinha nos dias seguintes** — submit executado 14:27 Lisboa, 28/28 ordens preenchidas). Nenhuma ordem nova nasce deste debate.

## Gate

| Condição | Estado |
|---|---|
| ≥1 tese tática com forecast pontuável | **Não** — QNT `none` + MAC `sem_tese` |
| JUI pontuabilidade | ✔ ambos `accepted none` (`22_pontuavel_JUI_none.md` / `22_pontuavel_JUI_sem_tese.md`) |
| ADV / RSK | **Não aplicável** — 0 teses (ronda dispensada) |
| `orders_intent` | **Não emitido** |
| Pacote r4 | Veículos TLT/IEF/FXE/UUP; `T:fed:implied:h15:*` (proxy, não odds); EX-99 SRW/SUE/`next_window`; BLS surp; statement hook pending 18:00; **odds = gap licence** |

## Porquê ainda abster (r4 fechou lacunas de baseline; não o FOMC)

1. **QNT:** H.15 front-end é canal separado de duration, mas níveis (2y−EFFR +80 bp; fwd 6m12m 4,59 vs EFFR 3,88) **não** confirmam buy-duration; BLS surp misto (labor soft / CPI z≈+1,1); EX-99 SUE sem street e filings já digeridos — não day-trade into FOMC sem odds/statement.
2. **MAC:** proxy ≠ odds (`is_probability=False`, session 26 out, term premium); statement ainda `pending_release`; BLS surps conflitam; EX-99 SRW/SUE (CHE sue~1,5) marcado como proxy fraco vs street e não fecha day-trade through FOMC. Sleeve 002 = buy-only (fade duration não expressável).

## Próximo rumo ideal (ORQ)

- **18:05 Lisboa (rotina one-shot):** apanhar statement FOMC e rebuild se disponível.
- **Odds:** CME/Atlanta/FRED continuam bloqueados; candidata seguinte = NY Fed Markets API (precisa decisão do owner sobre AI use).
- **H.15:** refresh no dia do meeting quando o DDP publicar a sessão.
- Manhã seguinte: ECB RSS pós-decisão 29 out; BLS revisions a partir do vintage de hoje.

## Ficheiros r4

| Artefacto | sha256 (ficheiro) |
|---|---|
| `00_pacote.json` | `c85c543662ca2cd557faaf8e116d625d404fa983339aca0062dc5deb72823adf` |
| `02_convocatoria_r4.md` | `90a972dad17349c0301a3babf430572c91ffafcaf424deb33afcecd2934496eb` |
| `10_tese_QNT_none.md` | `dd275ec7aa819a59172780345653c36f18ad37e02b4624ba60dda75ae8334ab0` |
| `10_tese_MAC_sem_tese.md` | `e3cb143f9d3ce66122ba3ca0bb9e2d8964e8e3fc0d439e67a62adc57d59eca2e` |
| `22_pontuavel_JUI_none.md` | `827a5e2deaff27f25928075317b860feba18526aff9cdd9d691707aba115b745` |
| `22_pontuavel_JUI_sem_tese.md` | `3f2c4abcec35509ae6a96d8fcda0ee86bf5c2230d1ee12fe59a20b9362ee5568` |
