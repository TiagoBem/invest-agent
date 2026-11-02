# Convocatória r2 — 2026-10-28 (profundidade do pacote, PR #5)

Nova ronda do DAC depois do PR #5 (profundidade do pacote: séries multi-dia, taxas/câmbio citáveis, Fed H.10/H.15, calendário refrescado). Convocatória **às cegas** de QNT + MAC (nenhum vê o outro), regras iguais: «sem tese» continua a ser resposta válida; nenhuma tese é pré-escrita.

- Pacote: `debate/2026-10-28/00_pacote.json`
  - sha256 (ficheiro): `5dcf645d7d9c026f239caf86be38d5286ec0c538033269eacb1021aa445c807f`
  - bundle_sha256: `92cf50e708406042c7e1f64a7521ee466924ef00a251ab58adcbdcd3a5f009ec`
  - information_cutoff: 2026-10-28T12:05:44+00:00 (12:05 Lisboa)
- Evidência:
  - 50 fechos IEX HIST validados `T:price:validated:iex:<SYM>:2026-10-27` (holdings + universo resolvido), cross-check SIP em memória só na última sessão: 50/50 pass.
  - 50 séries `T:price:series:iex:<SYM>`, todas com 60 sessões diárias contíguas (2026-08-04 → 2026-10-27; 50/50 com ≥20). Os 6 dias que faltavam (08-28, 09-09, 09-10, 09-11, 09-14, 09-15) foram construídos nesta ronda. Não há fins de mês misturados.
  - 34 chaves `T:rates:ust:*` (nível 2026-10-27, variação 1s/1m, spreads 10y2y/10y3m, path) e 16 `T:fx:ecb:*` (EURUSD/GBP/JPY/CHF: nível, variação, path), dos snapshots da manhã (pinned r0).
  - 82 chaves Fed (58 `T:fx:fed_h10:*`, 24 `T:rates:fed_h15:*`) via DDP.
  - Notícias: Benzinga metadata (30 itens, títulos não guardados). Holdings Alpaca paper (28 posições + cash).
  - Calendário (janela 21 out → 18 nov), refrescado agora com `scripts/refresh_dac_calendars.py`: BLS ok (13), Eurostat ok (28), ECB press ok (7), 8-K 2.02 ok (9), Fed press ok (0 itens na janela), BEA indisponível (sem adapter). Reuniões: FOMC 28 out 18:00 e BCE 29 out 13:15 Lisboa.
- Lacunas:
  - GDELT: sem artigos à hora do cutoff (houve 429 em tentativas anteriores; desta vez veio vazio).
  - Universo: CIK 34088 (Exxon Mobil) e 1618921 (Walgreens Boots Alliance) sem ticker no SEC (company_tickers e submissions vazios), por isso não têm preço nem série. Não foi inventado nenhum ticker.
  - BEA sem calendário; Fed press sem itens na janela.
- `archive_r1/` guarda a ronda r1 (redo D-111), fechada em dupla abstenção (QNT none, MAC sem tese). `archive_r0_am/` guarda a ronda da manhã.
- report.md / agents/ do dia não foram regenerados nesta ronda; `daily/2026-10-28/inputs.json` e `bundle.json` foram atualizados com o free_evidence r2 (histórico do manifest intacto).
