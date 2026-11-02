# Convocatória r3 — 2026-10-28 (veículos macro + EX-99.1 + BLS)

Nova ronda após r2 (dupla abstenção justificada: sem TLT/IEF/FX, sem EX-99.1, FOMC sem statement/odds, sem 2.º canal). Convocatória **às cegas** QNT + MAC; «sem tese» continua válida; nenhuma tese pré-escrita.

- Pacote: `debate/2026-10-28/00_pacote.json`
  - sha256 (ficheiro): `8d9930e51d431985c98158034128cbdc92704d1fa2b89856530bdb98b3195ef7`
  - bundle_sha256: `cb9a0ee081bdfa4e6646b40f3613728e340d9695b764679f4db77a82456897cc`
  - information_cutoff: 2026-10-28T12:30:45+00:00 (Lisboa)
- Evidência nova vs r2:
  - Veículos macro sempre no pacote: TLT/IEF/FXE/UUP — 54 fechos validados, 54 séries; bloco `vehicles` com paper-tradable, sessão NY, minutes-to-event (próximo: {'event': 'FOMC policy decision', 'minutes_to': 329, 'source_id': 'fomc_public_schedule', 'start': '2026-10-28T18:00:00+00:00'}).
  - Vol: 8 chaves `T:price:rvol20` / `T:price:atr20` nos veículos.
  - EX-99.1: 33 chaves (9 filings: CHE/NVR/DECK/CNC/COR/ELV/META/INTA/MEDP) com revenue/EPS quando parseável.
  - BLS prints: 5 chaves CPI/core/payrolls/unemp/AHE (vintage 2026-09; revisões a partir do próximo run).
  - Fed: EFFR + latest FOMC press; statement hook pós-18:00 Lisboa; **odds = gap licence**.
  - `learning_meta` DF-RATES/DF-FX: NÃO é evidência.
- Lacunas: GDELT; odds Fed; statement FOMC ainda pending; ECB decision RSS vazio; FXE 58/60 sessões; BLS sem vintage anterior; CIK XOM/WBA sem ticker.
- `archive_r2/` = ronda anterior (0 tácticas). Não copies teses antigas.
