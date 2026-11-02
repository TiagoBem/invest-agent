# Convocatória r4 — 2026-10-28 (policy-path H.15 + EX-99 SRW/SUE + BLS revisions)

Nova ronda após r3 (dupla abstenção justificada: mesmo canal duration; FOMC sem odds/statement; EX-99 sem baseline). Convocatória **às cegas** QNT + MAC; «sem tese» continua válida; nenhuma tese pré-escrita. `archive_r3/` = ronda anterior.

- Pacote: `debate/2026-10-28/00_pacote.json`
  - sha256 (ficheiro): `c85c543662ca2cd557faaf8e116d625d404fa983339aca0062dc5deb72823adf`
  - bundle_sha256: `21ad74f572d23bc946629ec1d400b67e359a3a7a1a83c2f0897663a7aed6c282`
  - information_cutoff: 2026-10-28T12:53:35+00:00 (Lisboa)
- Evidência nova vs r3 (commit `b148674`):
  - **Policy-path proxy** (NÃO odds): chaves `T:fed:implied:h15:*` a partir de H.15 já allowlisted (EFFR + CMT). Cada output: `proxy=True`, `is_probability=False`. Front-end separado de duration TLT/10y (ex. spreads vs EFFR, fwd 6m12m, chg5d 2y, 2s10s). `policy_odds` continua null (gap licence: CME/Atlanta/FRED bloqueados).
  - **EX-99.1 beat/miss sem street** (WC2/D-046): baseline do próprio emitente (SRW / SRW+drift+SUE + yoy_stated + next_window). Chaves `…:est:srw`, `:surprise:srw`, `:sue:srw_drift`, `:yoy_stated`, `T:sec:8k:next_window:*` — todas `is_estimate=True` onde aplicável. 7/9 emitentes scoreáveis no preview.
  - **BLS**: revisões vs studies-seed 20 out + `T:macro:bls:surp:*` z vs 12m (is_estimate).
  - Mantém: veículos TLT/IEF/FXE/UUP + rvol/atr; EX-99 níveis; BLS prints; statement hook pending 18:00.
  - `learning_meta` DF-RATES/DF-FX: **NÃO** é evidência.
- Lacunas: odds Fed (licence); statement FOMC pending 18:00; GDELT 429; FXE 58/60; alguns EX-99 sem baseline (CNC/INTA sub-line, COR vazio); ECB decision RSS; H.15 até 26 out.
- Prazo teses: **≤13:25 Lisboa** (para JUI antes do EXE ~14:00 dry-run). ADV/RSK só se houver tese pontuável.
