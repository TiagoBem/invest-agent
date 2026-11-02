# Veredicto (ORQ): DAC 2026-10-28 r2 (profundidade PR #5) — sem apostas táticas

- **As-of:** 2026-10-28 ~12:12 Europe/Lisbon
- **Pacote:** `00_pacote.json` (sha256 `5dcf645d7d9c026f239caf86be38d5286ec0c538033269eacb1021aa445c807f`, bundle `92cf50e708406042c7e1f64a7521ee466924ef00a251ab58adcbdcd3a5f009ec`, cutoff 12:05:44 Lisbon)
- **Modo:** sem tese pontuável → **não Completo**; sem `orders_intent.json` tático
- **Contexto:** `archive_r1/` = redo D-111 (dupla abstenção por evidência fina). r2 correu após PR #5 (séries 60d contíguas, UST/ECB/Fed citáveis, calendário refrescado).

## Decisão: **NENHUMA ordem tática hoje**

O EXE corre apenas núcleo / recompras e saídas por regra do protocolo 002 (dry-run às ~14:00 Lisboa até OK explícito do owner para `--submit`). Nenhuma ordem nova nasce deste debate.

## Gate

| Condição | Estado |
|---|---|
| ≥1 tese tática com forecast pontuável | **Não** — QNT `none` + MAC `sem_tese` |
| JUI pontuabilidade | ✔ ambos `accepted none` (`22_pontuavel_JUI_none.md` / `22_pontuavel_JUI_sem_tese.md`) |
| ADV / RSK | **Não aplicável** — 0 teses (ronda dispensada) |
| `orders_intent` | **Não emitido** |
| Pacote r2 | **50** fechos IEX validados + **50** séries 60d contíguas; **34** `T:rates:ust:*`; **16** `T:fx:ecb:*`; **82** Fed H.10/H.15; Benzinga meta; holdings paper; calendário BLS/Eurostat/ECB press/8-K 2.02 + FOMC hoje / BCE amanhã |

## Porquê ainda abster (não é o buraco do r0/r1)

1. **QNT:** séries e rates presentes; SPY sem excess momentum vs cross-section; ust10y z forte mas failure-mode exige **2.º canal** (Benzinga só meta; GDELT vazio); FOMC no mesmo dia sem sinal direcional → não forçar buy day-trade.
2. **MAC:** UST/FX agora descrevíveis, mas **sem veículo** duration/FX (TLT/IEF/FXE/UUP) no pacote; `fed_press` vazio em dia FOMC; 8-K 2.02 só metadados **sem EX-99.1** numérico.

## Próximo rumo ideal (ORQ, sem esperar pedido)

Deepen em curso para um possível **r3** no mesmo dia (se fechar a tempo) ou na rotina da manhã: veículos TLT/IEF/FXE/UUP + rvol20/flags paper-tradable; EX-99.1 via WC2; prints BLS quando aplicável; press Fed/ECB fresco; odds de política só se free/licence-cleared (senão gap explícito).

## Ficheiros r2

| Artefacto | sha256 (ficheiro) |
|---|---|
| `00_pacote.json` | `5dcf645d7d9c026f239caf86be38d5286ec0c538033269eacb1021aa445c807f` |
| `02_convocatoria_r2.md` | `eb58e5fb9790ff78ce8b9103d8949d00b9b0e5aed9055dd54bcc2c6efac1bc5f` |
| `10_tese_QNT_none.md` | `f8cb801593429049941740c940f3b21fd089f7c77f2586bb46e9e63a0d54f06f` |
| `10_tese_MAC_sem_tese.md` | `92f5daf1cba92d618b92b565c0201f223e2c5234bafbba687bff67407744b455` |
| `22_pontuavel_JUI_none.md` | `bffdb575b083b62c9612573774319743e2949372da8a04e33bf2a91667bbddf3` |
| `22_pontuavel_JUI_sem_tese.md` | `7965eced14f8be50e5a7223dec4915441547f287515e293b9cab8f5d016e613f` |
