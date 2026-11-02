# Veredicto (ORQ): DAC 2026-10-28 r3 (veículos + EX-99.1 + BLS) — sem apostas táticas

- **As-of:** 2026-10-28 ~12:37 Europe/Lisbon
- **Pacote:** `00_pacote.json` (sha256 `8d9930e51d431985c98158034128cbdc92704d1fa2b89856530bdb98b3195ef7`, bundle `cb9a0ee081bdfa4e6646b40f3613728e340d9695b764679f4db77a82456897cc`, cutoff 12:30:45 Lisbon)
- **Modo:** sem tese pontuável → **não Completo**; sem `orders_intent.json` tático
- **Contexto:** `archive_r2/` = ronda anterior (0 tácticas; lacunas veículos/EX-99/BLS). r3 correu após deepen A–F (TLT/IEF/FXE/UUP + rvol/atr + EX-99.1×9 + BLS prints + fed_policy hook).

## Decisão: **NENHUMA ordem tática hoje**

O EXE corre apenas núcleo / recompras e saídas por regra do protocolo 002 (dry-run às ~14:00 Lisboa até OK explícito do owner para `--submit`). Nenhuma ordem nova nasce deste debate.

## Gate

| Condição | Estado |
|---|---|
| ≥1 tese tática com forecast pontuável | **Não** — QNT `none` + MAC `sem_tese` |
| JUI pontuabilidade | ✔ ambos `accepted none` (`22_pontuavel_JUI_none.md` / `22_pontuavel_JUI_sem_tese.md`) |
| ADV / RSK | **Não aplicável** — 0 teses (ronda dispensada) |
| `orders_intent` | **Não emitido** |
| Pacote r3 | Veículos TLT/IEF/FXE/UUP paper-tradable + séries/rvol/atr; EX-99.1 numérico ×9; BLS 2026-09 ×5; Fed press + EFFR; statement hook pending 18:00; **odds = gap licence** |

## Porquê ainda abster (r3 fechou lacunas r2; edge tático não)

1. **QNT:** TLT/IEF z≈+2,6 alinham com ust10y print-mom-z — **mesmo canal** duration (não 2.º). BLS Sept misto sem consenso/surpresa. FOMC em ~5 h sem odds/statement. EX-99.1 níveis sem street → sem PEAD. Veículos resolvem r2; edge tático ainda não.
2. **MAC:** Veículos + BLS + EX-99 + rates/FX descrevíveis, mas atravessar FOMC 18:00 sem path precificado (odds/statement) e sem estimate baseline ao lado dos EX-99 não é forecast pontuável; teorias A/B registadas, decisão **(C)** abstain. Sleeve 002 = buy-only (fade duration não expressável).

## Próximo rumo ideal (ORQ, sem esperar pedido)

Deepen pós-r3 em curso (pacote live intocado): (1) substitute licence-cleared para path de política — **sem FRED** (ADR-0001) e sem CME FedWatch; Fed DDP / press / statement pós-18:00; (2) baseline EX-99 via WC2 cadence-from-own-prior (`is_estimate`), sem Yahoo/Zacks; (3) BLS vintage anterior para revisões; (4) ECB RSS pós-decisão 29 out. Statement FOMC entra no freeze só após 18:00 Lisboa.

## Ficheiros r3

| Artefacto | sha256 (ficheiro) |
|---|---|
| `00_pacote.json` | `8d9930e51d431985c98158034128cbdc92704d1fa2b89856530bdb98b3195ef7` |
| `02_convocatoria_r3.md` | `0420cb7c496f7d90912eb9a7c76883afa23207fe7c01270f764e58e511e69302` |
| `10_tese_QNT_none.md` | `5aa56cc6b7565eb8f94741d650c8e93fccdced256fcfcd64fdbd14e1136659c6` |
| `10_tese_MAC_sem_tese.md` | `eefe0ed906bae41603bd4bfc11fa504e90d06e67bd7ffb53e261a454ee920e64` |
| `22_pontuavel_JUI_none.md` | `5a6893a1b1b74d4391441496abd5299369fea0f07b7525eaacacef83a9a5f115` |
| `22_pontuavel_JUI_sem_tese.md` | `5fbe23d4fe16d16a1284c57e2bc585c43cf5110def433a88ab1a002a27cd82da` |
