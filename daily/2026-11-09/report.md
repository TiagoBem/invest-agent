# Relatório diário 2026-11-09 (publicado com secções pendentes)

Estado do pipeline: awaiting_host_response. Corte de informação: 2026-11-09T08:17:23+00:00. Pacote do DAC: `debate/2026-11-09/00_pacote.json`.

- passo `inputs`: ok em 317.736 s
- passo `bundle`: ok em 530.138 s
- passo `agents`: awaiting_host_response em 0.046 s

## Perguntas do modelo (probabilidade usada, por pergunta)

| Pergunta | p usada | climatologia | veredicto | feita em |
|---|---|---|---|---|
| eurusd_dir_5d | 0.5029 | 0.5029 | worse | 2026-11-06 |
| eurusd_vol_5d | 0.6021 | 0.4734 | better | 2026-11-06 |
| fed_cut_20d_pool | 0.041 | 0.0966 | better | 2026-11-05 |
| fed_hike_20d_pool | 0.1326 | 0.1156 | better | 2026-11-05 |
| ust10y_dir_5d | 0.4608 | 0.4608 | worse | 2026-11-06 |
| ust10y_vol_5d | 0.6856 | 0.4921 | better | 2026-11-06 |

## Fontes no pacote

- prices: 55
- price_series: 55
- rates_ust: 34
- fx_ecb: 16
- fed: 82
- policy_odds: 49
- positioning: 132
- news: 1
- lacuna: prices: universe CIKs unresolved after the SEC ticker map and the 10-Q/10-K cover-page fallback: 1618921 (no current ticker; e.g. no 10-Q/10-K within 400 d = delisted or private); series covers the names that resolved
- lacuna: news: GDELT HTTP 429 after retries
- lacuna: vehicles: FXE has 58 of 60 IEX sessions (no IEX trade in FXE on the missing days: 2026-10-16,2026-10-21; SIP bars are in-memory only under D-102, so not back-filled; rvol/ATR use the 58 IEX sessions)
- lacuna: fed: CME/futures-implied odds unavailable (licence); Polymarket prediction-market odds present (D-120)
- lacuna: fed_path: latest H.15 session 2026-11-05 is stale vs the cutoff
- lacuna: ecb: no monetary-policy decision item in the press RSS window (refresh after the scheduled decision)
- lacuna: bls: studies seed has no prior vintage for CES0500000003, CUSR0000SA0L1E; revisions for those start now
- lacuna: x_narrative: no drop file for the day or the previous 3 days at or before the cutoff (the Pre-DAC routine writes it with scripts/x_narrative_drop.py after the x connector reads)

## Análises por papel

### Macro
**pendente** (à espera de resposta; não inventada)

### Quant
**pendente** (à espera de resposta; não inventada)

### Técnica
**pendente** (à espera de resposta; não inventada)

### Geopolítica
**pendente** (à espera de resposta; não inventada)

### Notícias
**pendente** (à espera de resposta; não inventada)

### Carteira
**pendente** (à espera de resposta; não inventada)

### Contraditório
**pendente** (à espera de resposta; não inventada)

### Risco
**pendente** (à espera de resposta; não inventada)

### Auditoria de previsões
**pendente** (à espera de resposta; não inventada)

### Síntese
**pendente** (à espera de resposta; não inventada)

Números citados só a partir do manifesto e do pacote. Nenhuma secção pendente foi preenchida.
