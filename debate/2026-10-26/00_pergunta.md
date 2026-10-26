# DAC: debate de ENSAIO de 26 out 2026: pergunta

> **ENSAIO OFFLINE (Fase 1).** Todos os ficheiros desta pasta foram escritos pelo **ORQ a simular os papéis** (QNT, ADV, RSK, JUI), para provar o protocolo de pastas de `docs/TEAM_ADVERSARIAL_DEBATE.md` §4. **Nenhum bot da equipa foi contactado** (os bots ainda não têm contexto do sistema de ficheiros). **Nenhuma ordem, nenhum `--submit`, nenhuma chamada à Alpaca.** Um ensaio não conta para o H-DAC-1 nem para o placar.

- **Modo:** Completo (evento anómalo: DECK −8,5% num dia, §2.3), limitado a **1 ronda** por ser ensaio.
- **Pergunta:** *Deve a conta paper (ALPACA-PAPER-001) manter a pequena posição em DECK (Deckers Outdoor) até ao rebalanceamento mensal?*
- **Opções:** (A) manter até ao rebalanceamento mensal; (B) sair já (venda antecipada fora da regra do cabaz).
- **Resultado por omissão (§2.2 p.5, §4.4):** manter / não fazer nada.

## Pacote congelado (substitui `00_pacote.json` neste ensaio; só fontes já no repositório)
| Facto | Valor | Fonte [repo] |
|---|---|---|
| Posição | 2,33863 un. DECK, entrada 85,20 USD, ~200 USD (0,20% do património; peso-alvo do cabaz 5%/25) | `reports/alpaca_paper/2026-10-21.md`, `docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md` §3 |
| Evento | Resultados Q2 FY27 depois do fecho de **22 out** (8-K Item 2.02): vendas abaixo do esperado, guia de vendas anual cortado, Hoka a abrandar; EPS +27%, guia de EPS subido, recompras de 637 M USD no semestre | `reports/daily_v3/2026-10-23.md`, `docs/CHANGELOG.md` (23 out) |
| Movimento | −8,5% face à entrada na leitura de 23 out 08:42; −6,8% na leitura de 09:02; ~−2,4% no ciclo de 23 out ~15:00 (após recuperação na sessão) | relatórios v1/v3 de 23 out, relato do ciclo das 15:00 |
| Porque está na carteira | Membro do top-25 do cabaz de recompras (H-EV3M, dev_supported) | protocolo §3 |
| Regras de saída existentes | Membros só mudam no rebalanceamento mensal do v3; não há stop por nome; travões só ao nível da conta (−20% / −30%); limiar de rebalanceamento max(25 USD, 25% do alvo); sem round-trips no mesmo dia | protocolo §3–§5 |
| Próximo rebalanceamento | fim de outubro: último dia útil nos EUA é **sex. 30 out 2026** (31 out é sábado) | calendário |
| Estado da conta | ~99,9k USD, queda desde o máximo ≈ −0,1%; longe do travão −20% | `reports/alpaca_paper/2026-10-23.md` |

Não houve leitura nova da Alpaca neste ensaio (fim de semana; rehearsal só com ficheiros).
