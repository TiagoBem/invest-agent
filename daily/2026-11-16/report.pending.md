# Relatório diário 2026-11-16 (publicado com secções pendentes)

Estado do pipeline: awaiting_host_response. Corte de informação: 2026-11-16T07:40:43+00:00. Pacote do DAC: `debate/2026-11-16/00_pacote.json`.

- passo `inputs`: ok em 0.008 s
- passo `bundle`: ok em 492.022 s
- passo `agents`: awaiting_host_response em 0.094 s

## Perguntas do modelo (probabilidade usada, por pergunta)

| Pergunta | p usada | climatologia | veredicto | feita em |
|---|---|---|---|---|
| cpi_mm_above_nowcast | 0.5641 | 0.5641 | not_demonstrated | 2026-11-13 |
| cpi_mm_accel_cle | 0.3357 | 0.4936 | better | 2026-11-13 |
| cpicore_mm_accel_cle | 0.4725 | 0.5321 | better | 2026-11-13 |
| effr_move_5d | 0.0528 | 0.5412 | better | 2026-11-12 |
| eurusd_dir_5d | 0.5027 | 0.5027 | worse | 2026-11-13 |
| eurusd_vol_5d | 0.6042 | 0.4738 | better | 2026-11-13 |
| fed_cut_20d_pool | 0.02 | 0.0965 | better | 2026-11-12 |
| fed_hike_20d_pool | 0.5664 | 0.1155 | better | 2026-11-12 |
| us2s10s_vol_5d | 0.6344 | 0.4875 | better | 2026-11-13 |
| usdjpy_vol_5d | 0.4795 | 0.4687 | better | 2026-11-13 |
| ust10y_dir_5d | 0.4609 | 0.4609 | worse | 2026-11-13 |
| ust10y_vol_5d | 0.7758 | 0.4924 | better | 2026-11-13 |
| ust2y_vol_5d | 0.741 | 0.4815 | better | 2026-11-13 |

## Fontes no pacote

- prices: 55
- price_series: 55
- rates_ust: 34
- fx_ecb: 16
- fed: 24
- policy_odds: 49
- positioning: 132
- news: 2
- lacuna: prices: universe CIKs unresolved after the SEC ticker map and the 10-Q/10-K cover-page fallback: 1618921 (no current ticker; e.g. no 10-Q/10-K within 400 d = delisted or private); series covers the names that resolved
- lacuna: prices: IEX HIST index: HTTPError: HTTP Error 403: Forbidden
- lacuna: fed_h10: unreadable
- lacuna: vehicles: FXE has 58 of 60 IEX sessions (no IEX trade in FXE on the missing days: 2026-10-16,2026-10-21; SIP bars are in-memory only under D-102, so not back-filled; rvol/ATR use the 58 IEX sessions)
- lacuna: fed: CME/futures-implied odds unavailable (licence); Polymarket prediction-market odds present (D-120)
- lacuna: fed: FOMC statement not yet released (scheduled 2026-12-09T19:00:00+00:00)
- lacuna: fed_path: latest H.15 session 2026-11-12 is stale vs the cutoff
- lacuna: x_narrative: no drop file for the day or the previous 3 days at or before the cutoff (the Pre-DAC routine writes it with scripts/x_narrative_drop.py after the x connector reads)
- lacuna: insider: SEC Form 4 data set ends 2026-09-30 (47 days; quarterly files lag)

## Conta (registos próprios no pacote)

- posições: 28
- cash: 29730.23
- fonte: alpaca_paper_positions
Números do pacote do dia; não é uma análise de carteira.

## Análises por papel

### Macro
Concluída; ver `agents/`.

### Quant
Concluída; ver `agents/`.

### Técnica
Concluída; ver `agents/`.

### Geopolítica
Concluída; ver `agents/`.

### Notícias
Concluída; ver `agents/`.

### Carteira
Concluída; ver `agents/`.

### Contraditório
Concluída; ver `agents/`.

### Risco
Concluída; ver `agents/`.

### Auditoria de previsões
Concluída; ver `agents/`.

### Síntese
**pendente** (à espera de resposta; não inventada)

Números citados só a partir do manifesto e do pacote. Nenhuma secção pendente foi preenchida.
