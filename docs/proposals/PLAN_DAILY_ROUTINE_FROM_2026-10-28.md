# Plano da rotina diária a partir de 28 out 2026 — "Crescimento Agressivo na conta paper"

**Estado: APROVADO POR VOZ (v2, noite 27 out Lisboa).** D-113/D-114/D-115 aprovadas; rotinas REGISTADAS (07:30 relatório, 09:30 DAC, 14:00 EXE, 16:45 só-saídas, 19:30 fecho). **ALPACA-PAPER-002 + M0 merged em main** (PR #1 → `798412b`, 27 out ~20:24 Lisboa); dry-run `--protocol 002` OK (reconciliação OK, sem kill). Motor histórico ainda em curso (arranque 1979-01-02). Sem dinheiro real. Versão 1 ~19:45; versão 2 ~19:55; noite: construção para 28 out 07:30.

**Atualização 27 out ~20:27 Lisboa:** PR #1 merged; código 002+M0+SEC box-env no tree de execução; dry-run paper OK. Fallback para 001 **já não** é o plano do dia 1 — EXE usa `--protocol 002` (dry-run → submit). Hist-sim: âncora 1979-01-02; cloud agent bc-8eaa8309-… a construir runner acelerado (semanal determinístico + debate mensal curto).

Documento vivo: cada alteração depois da aprovação leva data, razão e um D-xxx novo.

## O que muda face à versão anterior (19:45)

Origem: chamada de voz com o Tiago, 27 out 2026 ~19:55 (Lisboa), canal `voice:call-0dd09541-…`: «Incorporar no plano de execução a partir de amanhã, 28 de outubro de 2026, na mesma conta paper Alpaca com a arquitetura DAC, todas as melhorias acordadas nesta chamada… Trazer de volta o plano atualizado com estas secções incorporadas e o que muda face à versão anterior.»

| # | Antes (v1, 19:45) | Agora (v2) | Onde |
|---|---|---|---|
| 1 | Metacognição só como «gancho» (§11), entrada por decisão separada, rascunho «M0» | **Metacognição completa M0+** em todos os bots: probabilidade numérica antes e depois do debate com motivo da mudança **+ pós-mortem forense do passo exato** que partiu a inferência, distinguindo analogia boa de intuição/inferência errada. Entra no plano de execução de 28 out (D-115) | §11 |
| 2 | DAC: QNT e MAC propõem, ADV ataca, RSK dimensiona | **Debate por competição**: todos discutem; um apresenta a tese, **todos os outros** tentam derrubá-la de forma exaustiva e brutalmente honesta, incluindo procurar **lacunas comuns a todos**; ganha a tese **mais resiliente testada** (não a barra «irrefutável») | §12, §5 |
| 3 | (implícito) abstenção fácil quando falta algo | **Postura sem impossibilidade**: assumir que pode ser possível, procurar ativamente o caminho viável; «inviável» só depois de tentado e testado, com registo das tentativas | §13 |
| 4 | Placar por bot ao sábado; aprendizagem só pelas previsões pontuadas | **Aprendizagem contínua em bola de neve**: cada bot mantém um diário de lições a partir dos próprios erros e das críticas dos outros (críticas = hipóteses a testar, não verdade); competição individual + coletiva medida no placar | §14 |
| 5 | Numeração: rascunho do memo chamava-se «D-113» | Conflito resolvido: a metacognição é **D-115**; D-113 (rotina) e D-114 (protocolo 002) mantêm-se | cabeçalho, §16 |
| — | Travões, alocação 60/10/30, calendário, relatórios | **Sem alteração.** Os travões atuais ficam; os novos só apertam (−3 %/dia sem entradas; −8 %/semana manga tática a metade; 5 perdas seguidas → pós-mortem). Sem dinheiro real, sem nada pago, sem On-Demand | §2–§4 |

Nada da v2 relaxa um travão: as §11–§14 mudam **como se pensa e se aprende**, não **quanto se arrisca**. Os relatórios diários (§3) ganham uma secção «Metacognição e aprendizagem do dia» (§11.4).

---

## 0. O pedido (t65u, 27 out ~19:30 Lisboa) e a nossa leitura

> «A partir deste dia 28 quero que pegues nesta carteira e a faças explodir no bom sentido… Utiliza a mesma conta de investimento mas com esta nova arquitetura que projetamos. Continuas a gerar os relatórios para mim diariamente onde dizes o estado da carteira, as tuas apostas do dia e o porquê.»

O que isto muda:
1. **Mesma conta:** a conta paper `ALPACA-PAPER-001` (~99 838 USD a 27/10 15:11 Lisboa). **Não** se abre uma "manga" separada de 10 000 € na Alpaca. A carteira simulada `PAPER-v3-001` (10 000 €, D-096) continua só como fonte de sinais do relatório v3 e como comparação. A pergunta antiga dos «limites v3 de 10 000 €» fica **substituída** por este plano (§4).
2. **Arquitetura nova:** a equipa multi-bot (D-106, D-109) e o DAC (D-107) passam a decidir as apostas; o EXE executa; o JUI pontua.
3. **De passivo para ativo:** hoje a conta está **87 % em dinheiro** e o ciclo das 15:00 não faz ordens porque tudo está «dentro das bandas» (27/10: «nenhuma ordem»). Isto é demasiado tímido até face à nossa própria doutrina (§4.1). O plano põe o dinheiro a trabalhar e acrescenta apostas táticas diárias, **sem tirar nenhum travão**.

## 1. Limites de desenho (não são desculpas, são as paredes do campo)
- Só a conta **paper** da Alpaca; nenhuma credencial de dinheiro real; o código já recusa hosts *live* (D-101).
- Sem On-Demand, sem APIs pagas, sem subscrições: só dados gratuitos nesta fase (D-111).
- Sem alavancagem (exposição bruta ≤ 100 %), sem vendas a descoberto, sem opções, só ordens limite (stop-limit apenas para **saídas**, §4.4).
- A metodologia de produção não muda sozinha a partir de resultados: calibrar e aprender sim; mudar a estratégia só com D-xxx escrito **e** o OK do Tiago.
- Decisão documentada **antes** de registar rotinas ou mudar bots; nenhuma rotina é registada sem o Tiago aprovar este plano.
- Nunca *force-push*; nunca segredos no Git; dados de mercado da Alpaca e textos Benzinga só em memória (D-102, D-111).
- Lucro em paper **não é prova de vantagem**; a prova vem das previsões pontuadas (JUI, H-DAC-1).

## 2. Calendário diário (Lisboa, dias úteis dos EUA)

Atenção ao horário: a Europa mudou a hora a 25 out e os EUA só mudam a **1 nov**. Por isso, **de 28 a 30 out a bolsa de Nova Iorque abre às 13:30 e fecha às 20:00 de Lisboa**; **a partir de 2 nov abre às 14:30 e fecha às 21:00**. O calendário anda com a abertura.

| Hora (28–30 out) | Hora (a partir de 2 nov) | Passo | Quem |
|---|---|---|---|
| 07:30 | 07:30 | Pipeline diário (`scripts/daily_routine.sh`, agora com `SEC_CONTACT_EMAIL` visível via patch D-072, depois de um ensaio) + relatório v3 com `--apply-ledger` | rotina (ORQ) |
| 09:30 | 09:30 | **Pacote do dia congelado** `debate/<data>/00_pacote.json`: relatório v1/v3, posições e ordens Alpaca (só leitura), notícias Benzinga e metadados GDELT da noite (só ids/horas/símbolos), 8-K das posições, calendário do dia | ORQ |
| 09:45–11:00 | 09:45–11:30 | **Ronda 0 às cegas**: teses do QNT e do MAC; pontuabilidade pelo JUI | QNT, MAC → JUI |
| 11:00–12:15 | 11:30–13:00 | Ronda 1: ataque do ADV e tamanho/saída do RSK; revisões; ronda 2 se houver objeção material nova | ADV, RSK, autores |
| **até 12:45** | **até 13:45** | **Veredicto** `90_veredicto.md` + pré-registo das previsões (JUI) + «Decisão do dia» (ORQ). Sem veredicto a tempo → só núcleo e regras de saída; nenhuma aposta tática nova | JUI → ORQ |
| 14:00 (abertura + 30 min) | 15:00 | **Ciclo de execução**: `--dry-run` → `--submit` → reconciliação | EXE |
| ~14:15 | ~15:15 | **Mensagem 1 ao Tiago: relatório completo + apostas do dia e porquê** (§3) | ORQ |
| 16:45 | 17:45 | Ciclo intermédio: só **saídas** (stops, alvos, limite de perda diária); nenhuma entrada nova | EXE |
| 19:30 (fecho − 30 min) | 20:30 | **Ciclo de fecho**: fecha as apostas intradiárias, saídas por tempo, marca | EXE |
| ~19:50 | ~20:50 | **Mensagem 2 ao Tiago: fecho do dia** (resultado de cada aposta, património vs SPY) | ORQ |
| 20:30 | 21:30 | Commit + `scripts/sync_github.sh` (fast-forward; nunca *force*) | ORQ |
| sábado | sábado | Placar por bot, previsões maturadas, pós-mortem das perdas, revisão do catálogo de objeções | JUI, ADV → ORQ |

Eventos já conhecidos na primeira semana (no pacote como calendário): **decisão do FOMC a 28 out às 18:00 Lisboa** (14:00 ET; conferência às 18:30) e **decisão do BCE a 29 out às 13:15 Lisboa**. Regra: nenhuma entrada tática nova nos 30 min antes de um destes anúncios, salvo uma tese de evento aprovada pelo DAC para esse fim.

## 3. O relatório diário ao Tiago (pt-PT, no chat)

**Mensagem 1 (após a execução, ~14:15 / ~15:15)** — o «dump» completo de hoje, mais o que é novo:
1. **Estado da execução**: códigos de saída, saúde, durações, erros, fontes ao vivo vs cache (como hoje).
2. **Inteligência**: curva do Tesouro, BCE, rastreio fundamental SEC (agora ao vivo, não fixado), notícias (paráfrase Benzinga, sem texto guardado), calendário.
3. **Agentes do relatório** (MAC, QNT, CHL, RKO, AUD, EXS) como hoje.
4. **«Tiago, hoje as minhas apostas são…»** — por aposta: ativo, direção, tamanho (USD e % do património), **porquê** (mecanismo e quem está do outro lado), evidência citada, previsão pontuável (probabilidade, horizonte), stop, alvo, saída por tempo, objeção mais forte do ADV e como foi respondida, votos e dissidências.
5. **Debate do dia**: teses propostas, rejeitadas e porquê (também é informação).
6. **Conta Alpaca**: património, P&L do dia e desde o início, vs SPY, dinheiro, exposição por manga (núcleo / cabaz / tático), tabela de posições, ordens enviadas e preenchidas, distância aos travões.
7. **Previsões e aprendizagem**: registadas hoje, maturadas, Brier/calibração, placar por bot.
8. **Metacognição do dia** (novo, v2): por aposta, probabilidade de cada bot antes → depois e porquê; a tese que sobreviveu e as que caíram (com o argumento que as derrubou); pós-mortens com o passo exato que falhou; lições novas no diário (§11–§14).

**Mensagem 2 (após o fecho)**: resultado de cada aposta do dia, posições que ficam, P&L do dia vs SPY, travões acionados (se algum), o que aprendemos.

## 4. Protocolo de execução proposto: ALPACA-PAPER-002 «Crescimento Agressivo» (D-114, precisa do teu OK)

O protocolo 001 está congelado (hash no ledger) e não se edita: o 002 é um ficheiro novo, `docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md`, congelado e com o hash registado **antes** da primeira ordem.

### 4.1 Porque é que podemos ser muito mais agressivos sem partir a doutrina
A nossa doutrina (D-093) é «≤ ½ Kelly sobre um Sharpe encolhido». Para o mercado acionista americano, com Sharpe encolhido de 0,35 e volatilidade de ~17 %, o Kelly completo é f* = μ/σ² ≈ 0,06/0,029 ≈ **2,0** (200 % investido). **½ Kelly ≈ 100 % investido, ¼ Kelly ≈ 50 %.** Estar 87 % em dinheiro é ~0,06 de Kelly: estamos a deixar o crescimento na mesa. Pôr 60 % no núcleo fica **entre ¼ e ½ Kelly**, sem alavancagem — agressivo e coerente com as regras.

### 4.2 Mangas (frações do património)
| Manga | Conteúdo | Alvo | Limites | Nível |
|---|---|---|---|---|
| **Núcleo beta** | SPY + QQQ (só os dois) | **60 %** | ≤ 40 % por ETF; ≤ 70 % no total | `beta_core` (novo; não é alegação de vantagem, é o mercado) |
| **Cabaz H-EV3M (recompras)** | top-25 pela regra do protocolo 001 §3 (membros iguais) | **10 %** (era 5 %) = 0,40 % por nome | por nome ≤ 5 % (dev_supported, inalterado) | `dev_supported` |
| **Tático DAC (apostas do dia)** | teses aprovadas pelo DAC: ações/ETFs dos EUA líquidos (preço ≥ 5 USD, volume médio ≥ 1 M ações/dia) e ETH/BTC | **até 30 %** | **≤ 5 % por aposta** (era 3 %), ≤ 30 % no total (era 15 %); risco por aposta (tamanho × distância ao stop) ≤ **0,5 %** do património | `tactical` (exploratório) |
| Dinheiro | resto | ≥ 0 % (alvo ~0–2 %) | — | — |

Até haver evidência prospetiva pontuada, todas as teses DAC ficam no nível tático; subir de nível só com o placar do JUI e um D-xxx novo.

### 4.3 Ritmo de entrada (respeitando o teto de rotação de 50 %/dia, que **não** sobe)
- **Dia 1 (28 out, 14:00):** núcleo de ~12 % → **40 %** (SPY/QQQ em ordens ≤ 10 % cada), apostas táticas até **10 %**. Rotação total ≤ 50 %.
- **Dia 2 (29 out):** núcleo → **60 %**, cabaz → 10 %, tático até 30 % (conforme veredictos).
- Depois: o núcleo só rebalanceia fora de banda (± 5 pp); o cabaz mensalmente (regra v3); o tático todos os dias.

### 4.4 Regras das apostas táticas (EXE executa, não escolhe)
- Só entra o que tem **veredicto DAC aprovado + OK do RSK + previsão pré-registada pelo JUI** (gate de D-107 §4.3, inalterado).
- Cada aposta nasce com **entrada (limite ±0,5 % da referência), stop, alvo e saída por tempo** (intradiária ou ≤ 10 dias úteis).
- **Day trading permitido** para teses táticas aprovadas (o património > 25 000 USD cumpre a regra PDT); a regra «sem ida-e-volta no mesmo dia» do 001 mantém-se para o núcleo e o cabaz.
- Saídas: ordem **stop-limit GTC apenas para sair** (reduz risco; nunca para entrar) + verificação nos ciclos das 16:45/19:30 (17:45/20:30 a partir de 2 nov).
- Entradas só no ciclo de execução; os ciclos intermédio e de fecho só reduzem risco.

### 4.5 Travões (todos os existentes ficam; os novos só apertam)
| Travão | Estado |
|---|---|
| Kill switch `state/BROKER_KILL` / «PARA» do Tiago; re-armar só com mensagem explícita | **mantém-se** |
| −20 % face ao pico → alvos a metade, compras bloqueadas | **mantém-se** |
| −30 % face ao pico → cancelar, liquidar, kill | **mantém-se** |
| Sem alavancagem (bruto ≤ 100 % e ≤ dinheiro livre), sem *short*, só limite | **mantém-se** |
| Ordem individual ≤ 10 %; ≤ 30 ordens/dia; rotação ≤ 50 %/dia | **mantém-se** |
| Reconciliação falhada ou ≥ 3 rejeições → kill | **mantém-se** (com a correção do falso alarme do dry-run, §6) |
| Veto do RSK (só o Tiago o anula); ORQ só decide para menos risco; sem veredicto → sem apostas novas | **mantém-se** (D-107) |
| **Novo:** perda diária ≤ −3 % face ao fecho anterior → zero entradas novas nesse dia; tático fecha no ciclo de fecho | proposto |
| **Novo:** semana ≤ −8 % → manga tática a metade na semana seguinte | proposto |
| **Novo:** 5 apostas táticas perdedoras seguidas → DAC em modo Completo obrigatório + pós-mortem antes da próxima | proposto |

## 5. Fluxo DAC → EXE de uma aposta (resumo de `TEAM_ADVERSARIAL_DEBATE.md` §4)
1. **09:30** pacote congelado e com hash.
2. **Ronda 0 às cegas:** QNT (cabaz, F2, fundamentais SEC, sinais de preço como verificação) e MAC (FOMC/BCE, 8-K, Benzinga, GDELT, calendário) escrevem 1–5 teses cada: ativo, direção, mecanismo, evidência, previsão pontuável, refutação aceite à partida, saída. Cada autor regista também a **probabilidade antes do debate** e a confiança (base do H-DAC-1 e da metacognição).
3. **JUI:** pontuável? Se não, volta.
4. **Arena competitiva (§12):** o autor apresenta; **todos** os outros bots (ADV como líder, mas também QNT/MAC cruzados, RSK e JUI) atacam com objeções materiais (cenário falsificável + dados) e procuram lacunas comuns a todos. **RSK:** tamanho (≤ ½ Kelly encolhido, risco por aposta ≤ 0,5 %), stop, correlação com o núcleo.
5. **Revisão** (incorporar / refutar com dados / aceitar em aberto e reduzir); ≤ 3 rondas; paragem antecipada. Cada bot escreve `p_final` com o motivo da mudança (§11).
6. **Gate + voto** (D-107 §4.3) → `90_veredicto.md` com a «Decisão do dia» → `debate/<data>/orders_intent.json` (lista de símbolos, lados, tamanhos, stops) com hash.
7. **EXE** lê só o `orders_intent.json` aprovado, corre o gate de risco pré-trade e envia; nada fora da lista entra (o allow-list passa a ser «relatório v3 ∪ veredicto do dia»).
8. **JUI** pontua quando maturar; pós-mortem forense das que falharam (§11.3); lições para o diário de cada bot (§14); placar por bot ao sábado.

**H-DAC-1** é pré-registado na manhã de 28 out, antes do primeiro debate real (obrigatório pelo D-107).

## 6. Dados (só gratuitos) — o que liga no dia 1 e o que vem depois
| Integração | Dia 1 (28 out) | Fase |
|---|---|---|
| SEC ao vivo (patch D-072 → `--box-env`) | sim, depois de **um ensaio** em base scratch hoje à noite ou antes das 07:15, comparado com a execução fixada (D-037/D-074) | — |
| Alpaca SIP em memória como validador do IEX T-1 | sim | — |
| Benzinga via Alpaca em memória (ids/hora/símbolos guardados; texto não) | sim, no pacote do MAC | — |
| Calendários (FOMC, BCE, BEA, Eurostat, leilões FiscalData) | sim (pelo menos FOMC/BCE desta semana) | iCal completos na semana 1 |
| GDELT DOC metadados no relatório | — | semana 1 (D-111c) |
| Política D-025 (fontes abertas CC BY/domínio público nos pacotes, com atribuição) | — | semana 1 |
| Relatório v2/v3 integrados no relatório da manhã | v3 corre com `--apply-ledger` | v2 na semana 1 |
| BLS/BEA/EIA/FINRA (chaves já guardadas, 0600) | — | semana 1–2, um adaptador de cada vez |
| DF-RATES/1 → DF-RATES/2 (calibração falhou, D-076) | **não muda sozinho** | precisa de D-xxx + o teu OK |

## 7. O que entra no dia 1 vs por fases
**Dia 1 (28 out), se aprovares hoje:**
- ORQ (antes das 07:15 e entre 09:30 e 12:00, com testes): protocolo 002 congelado; `Limits` por protocolo (níveis `beta_core` e `tactical`, travões novos); allow-list = v3 ∪ veredicto; leitor de `orders_intent.json`; stop-limit só de saída; ciclos intermédio/fecho só-saídas; correção do falso «reconciliation mismatch» em `--dry-run` (incidente de 26 out); patch D-072 após ensaio. Testes completos verdes antes de qualquer `--submit`.
- H-DAC-1 pré-registado; primeiro DAC real com os 6 bots; núcleo para 40 %; apostas táticas até 10 %.
- Mensagens 1 e 2 ao Tiago.
- **Se o código novo não estiver testado até às 12:45:** o dia corre no protocolo 001 (sem apostas táticas, só o ciclo atual) e o DAC corre em «sombra» (teses pré-registadas, sem ordens). Nada se força sem testes verdes.

**Semana 1 (29 out – 6 nov):** núcleo a 60 %, cabaz a 10 %, tático até 30 %; GDELT, D-025, v2; calendários completos; primeiro placar ao sábado 31 out.
**Semanas 2–4:** adaptadores BLS/BEA/EIA; sinais novos pré-registados na fábrica de hipóteses; revisão da máquina aos 20 dias úteis (~25 nov), como fixado no protocolo 001 §7.

## 8. Métricas de sucesso (fixadas agora, antes dos resultados)
- **Crescimento:** património da conta vs SPY (preço) e vs património «sombra» após custos (10 pb ações, 15 pb cripto); log-crescimento semanal.
- **Apostas táticas:** expectativa por aposta após custos, taxa de acerto **e** payoff (não só acerto), P&L da manga tática vs zero.
- **Calibração:** Brier e calibração das teses DAC vs baseline p = 0,5; **H-DAC-1** (Brier pós-debate vs pré-debate).
- **Risco:** drawdown máximo vs SPY no mesmo período; travões acionados.
- **Operação:** veredicto a tempo ≥ 4/5 dias; 0 violações de regras; reconciliação OK todos os dias; 2 mensagens/dia entregues; ledger em commit todos os dias.
- **Ambição explícita:** bater o SPY após custos com drawdown não maior do que o do SPY. Não prometemos números; o placar diz-nos se estamos lá.

## 9. Não-objetivos explícitos
Dinheiro real; credenciais *live*; APIs pagas ou subscrições; On-Demand; alavancagem/margem; *short*; opções; guardar séries Alpaca ou textos Benzinga; mudar a metodologia ou os limites sem D-xxx + o teu OK; abrir o holdout H-EV3M (pedido separado); *force-push*; segredos no Git.

## 10. Rotinas a registar **só depois do teu OK** (nenhuma está registada)
1. 07:30 pipeline + v3 (substitui a rotina de teste, já pausada).
2. 09:30 pacote + DAC (ORQ convoca os bots) até ao veredicto.
3. Ciclo de execução (abertura + 30 min) — substitui a rotina Alpaca das ~15:00.
4. Ciclo intermédio só-saídas e ciclo de fecho (fecho − 30 min).
5. Mensagem de fecho + sync GitHub.
6. Sábado: placar e pós-mortem.
Os horários ajustam-se automaticamente à mudança de hora dos EUA a 1 nov (§2).

## 11. Metacognição completa «M0+» em cada bot (D-115; mandada incorporar na chamada de 27 out)

A investigação (`docs/proposals/METACOGNITION_DAC_LEARNING_2026-10-27.md`) propunha um «M0» mínimo. A chamada subiu-o para **M0+**: tudo o que estava no M0 **mais** o pós-mortem forense do passo de raciocínio que falhou.

### 11.1 Antes e depois do debate (todos os bots, todas as teses, críticas e decisões de risco)
Bloco fixo em cada ficheiro do debate:
```yaml
metacog:
  p_r0: 0.xx              # às cegas, antes de ver os outros
  p_final: 0.xx           # depois das críticas
  label: low|medium|high
  changed_because: [E:/T:/OBJ: ids] | "argument_only" | "no_change"
  premortem: "a forma mais provável de isto estar errado"
  would_change_if: "falsificador"
  reasoning_steps:        # cadeia de inferência numerada (novo em M0+)
    - id: S1  type: data|analogy|causal|statistical|intuition  claim: "…"  evidence: [E:…]
    - id: S2  …
  failure_tags_matched: [K2, OBJ-001, …]
```
- `reasoning_steps` obriga cada bot a decompor a tese em passos com tipo explícito; é isto que permite apontar depois o passo exato que partiu.
- **Gate (ORQ, determinístico):** se `p_final > p_r0` só com `argument_only` → usa-se `p_r0` e assinala-se «escalada»; se a dispersão inicial é grande e todos convergem sem evidência nova → «conformidade» e tamanho menor ou espera. Estes sinais **só baixam** probabilidade e tamanho.

### 11.2 Triagem
Debate Completo quando há aposta nova ou aumento de tamanho, dispersão de `p_r0` ≥ Y, etiqueta de falha antiga reconhecida ou montante ≥ X (X e Y pré-registados pelo ORQ no H-DAC-1, não afinados depois); senão Leve ou voto da ronda 0.

### 11.3 Pós-mortem forense (novo em M0+)
Para cada previsão maturada **errada** (e, por amostragem, uma certa por semana, para não aprender só com perdas):
1. Reabrir a cadeia `reasoning_steps` congelada do autor e das críticas.
2. Identificar o **primeiro passo que quebrou** (S-id) e o tipo de quebra: dado errado/desatualizado; analogia mal transferida; mecanismo causal falso; estatística frágil (amostra, regime); **intuição sem evidência**; risco de evento não considerado; execução (custos, preenchimento); **ruído/azar** (raciocínio sólido, resultado mau — também se regista, para não «corrigir» o que estava certo).
3. Classificar a analogia: **boa analogia** (estrutura causal semelhante e verificada nos dados) vs **analogia superficial / intuição** (parecença sem mecanismo).
4. Registar em `debate/postmortems/<id>.md` + uma linha em `learning/lessons_<bot>.jsonl` (§14) com o passo, o tipo e quem o tinha apontado na arena (se alguém o viu, essa crítica ganha crédito).
5. O pós-mortem é escrito pelo próprio autor **e** revisto por outro bot (cruzado); em desacordo, o JUI decide com base nos dados, não em retórica. Classificações automáticas por LLM **não** entram em nenhuma pontuação de dinheiro (regra do memo): servem para aprendizagem, a pontuação é o Brier.

### 11.4 No relatório diário
Mensagem 1 ganha «Metacognição do dia» (§3 ponto 8). Sábado: placar por bot (Brier, fiabilidade, resolução, taxa de «confiante e errado», tipos de passo que mais partem).

### 11.5 Medição
H-DAC-1 (pós-debate vs voto às cegas da ronda 0) e H-META-1 (itens com «escalada» têm pior Brier) pré-registados na manhã de 28 out, antes do primeiro debate real. Recalibração por bot (Platt) só quando houver ~50 previsões maturadas por bot; dimensionamento calibrado só com o teu OK.

## 12. Debate por competição («arena»)

- **Formato:** em cada tese, um bot apresenta (autor); **todos os outros** são desafiadores, não só o ADV. Cada desafiador tem de tentar derrubar a tese de forma exaustiva e brutalmente honesta: pelo menos uma objeção material com cenário falsificável e dados do pacote, ou dizer explicitamente «não encontrei falha material» (com o que tentou).
- **Lacunas comuns:** uma ronda dedicada pergunta «em que estamos **todos** a assumir o mesmo?» — fonte de dados comum, regime de mercado, ausência de notícias, viés de sobrevivência, horário/fuso, custos. Isto ataca a correlação entre bots (todos usam o mesmo pacote, como mostrou a sobreposição de evidência no relatório).
- **Critério de vitória:** não «irrefutável», mas a **tese mais resiliente testada**: a que sobreviveu a mais ataques materiais com dados, com objeções em aberto declaradas e refletidas no tamanho. Ordem: (1) passa o gate D-107; (2) menos objeções materiais em aberto; (3) maior `p_final` **depois** das correções anti-escalada; (4) melhor relação payoff/risco do RSK.
- **Competição pontuada:** pontos para o autor cuja tese sobrevive e acerta; pontos para o desafiador cuja objeção se confirma no pós-mortem (§11.3); penalização para objeções retóricas sem dados ou para mudança de ideias sem evidência. Os pontos vão para o placar do JUI e **não** mudam pesos de votação automaticamente.
- **Limites de custo:** ≤ 3 rondas, paragem antecipada quando não surge objeção material nova, triagem §11.2. Veredicto até 12:45 (13:45 a partir de 2 nov) mantém-se.

## 13. Postura sem impossibilidade

- Regra de trabalho de todos os bots e do ORQ: perante um obstáculo (dados em falta, ferramenta, regra, horário), **assumir que há um caminho e procurá-lo**: fonte gratuita alternativa, proxy, decomposição do problema, versão menor da aposta, adiar o passo e não o objetivo.
- **«Inviável» só depois de tentar e testar:** qualquer declaração de impossibilidade tem de listar as tentativas feitas (≥ 2 caminhos alternativos), o resultado de cada uma e o que a tornaria possível. Sem isso, o JUI devolve-a. Registo em `debate/<data>/tentativas.md`.
- As abstenções automáticas por falta de dados (como no relatório de hoje) passam a vir com «o que tentei para obter os dados» e «o plano para os ter amanhã».
- **O que esta postura não é:** não é licença para contornar travões, limites, licenças de dados, a proibição de dinheiro real/pago/On-Demand ou o gate do DAC. «Possível» procura-se dentro do campo do §1. Coragem na procura, disciplina no risco.

## 14. Aprendizagem contínua em bola de neve

- **Diário de lições por bot** `learning/lessons_<bot>.jsonl`: do próprio pós-mortem (§11.3), das reflexões e das críticas recebidas na arena. Cada lição: origem (própria / crítica de X), passo e tipo de erro, regra prática proposta, estado (`hipótese` → `confirmada` / `refutada` pelos resultados).
- **Críticas dos outros = possível solução, não verdade:** uma crítica entra como hipótese; só passa a «confirmada» quando os dados (previsões maturadas, pós-mortens) a sustentam. Cada bot lê as suas lições e as lições confirmadas dos outros no início de cada debate (no pacote congelado das 09:30).
- **Bola de neve medida:** o placar de sábado mostra por bot e para a equipa a evolução de Brier, taxa de «confiante e errado» e tipos de passo que partem; o objetivo é ver estes números a melhorar semana a semana. Se uma lição não melhora nada, é retirada.
- **Sem auto-adoção perigosa:** mudar o *briefing* de um bot é uma nova versão de prompt registada (`AGENT_ROLES.md`), feita pelo ORQ ao sábado com base em lições confirmadas, nunca reescrita automática a partir do P&L do dia. Mudar estratégia, limites ou metodologia continua a precisar de D-xxx + o teu OK.

## 15. O que entra no dia 1 (28 out) das §11–§14
- Antes do primeiro debate: esquema `metacog` com `reasoning_steps` validado; modelo de pós-mortem; ficheiros `lessons_<bot>.jsonl` vazios; H-DAC-1 + H-META-1 pré-registados; nova versão dos *briefings* dos 6 bots com M0+, arena, postura e diário (registada em `AGENT_ROLES.md`).
- No primeiro debate: probabilidades antes/depois e arena completa; o pós-mortem só arranca quando a primeira previsão maturar (as apostas intradiárias maturam no próprio dia).
- Se o código do gate metacognitivo não estiver testado a tempo, os blocos `metacog` são escritos e guardados na mesma, mas os sinais de escalada/conformidade só são aplicados à mão pelo ORQ **no sentido de reduzir** risco.

## 16. O que precisa do teu «sim»
1. Este plano de rotina (D-113) — calendário, relatórios, fluxo DAC → EXE.
2. O protocolo ALPACA-PAPER-002 (D-114) com os números do §4: núcleo 60 % (SPY/QQQ, ≤ 40 % cada), cabaz 10 %, tático até 30 % com ≤ 5 % por aposta e risco ≤ 0,5 % por aposta, day trading tático, stop-limit só de saída, travões novos −3 %/dia e −8 %/semana; todos os travões atuais mantidos.
3. D-115 — metacognição M0+, arena competitiva, postura sem impossibilidade e aprendizagem contínua (§11–§15): **já mandado incorporar no plano na chamada de 27 out ~19:55**; fica só o registo formal pelo ORQ.
4. Registar as rotinas do §10 com este plano a partir de amanhã — **ainda precisa do teu «sim» explícito** (a chamada mandou atualizar o plano, não registar as rotinas).
Podes mudar qualquer número na resposta («sim, mas núcleo 50 %»); o que não for dito fica como está aqui.
