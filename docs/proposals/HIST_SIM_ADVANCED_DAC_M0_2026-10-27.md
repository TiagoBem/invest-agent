# Hist-sim avançado DAC + M0 (27 out 2026, noite)

**Estado:** APROVADO por Tiago (t77u) — correr em background; aprendizagem usável a meio.

## Decisão
- Cadência: **diária**, as-of force-advance (sem pausas de calendário real).
- Arranque: **2000-01-03** (ou 1.º dia de sessão EUA ≥ 2000-01-01) → **2026-10-27**.
- Cada dia: debate DAC curto + metacognição M0 (p antes/depois + passo que partiu a inferência).
- Ledger semanal 1979 (PR #2) **mantém-se**; avançado escreve em `studies/historical_sim/advanced/`.
- **Mid-run:** a rotina paper lê `lessons.jsonl` / `progress_advanced.json` sem esperar o fim.

## Porquê 2000 diário
Máximo retorno de aprendizagem que Tiago pediu, em background (pode ultrapassar 10 h). ETA ordem ~19–56 h conforme latência do debate (10–30 s/dia).

## Leakage
Só pacote point-in-time. Gaps explícitos (GDELT/IEX). Respostas de modelo 2026 → `parametric_leakage_risk: true`.
