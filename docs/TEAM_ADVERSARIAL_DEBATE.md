# Equipa multi-bot e Debate Adversarial até ao Consenso (DAC)

**Documento vivo.** Criado a 26 out 2026 ~01:00 (hora de Lisboa) em resposta ao pedido t25u do Tiago. Decisões: **D-106** (equipa multi-bot), **D-107** (debate adversarial até ao consenso), **D-108** (CreateAgent adiado até esta documentação estar em commit). Leitura prévia obrigatória: `NEXT_AGENT_HANDOFF.md`, `CURRENT_STATE.md`, `KNOWN_FAILURES_AND_LESSONS.md`.

Etiquetas de proveniência (as mesmas de `docs/README.md`): **[repo]** verificado no repositório, **[chat]** dito pelo Tiago, **[lit]** literatura publicada (referências no §10), **[inference]** proposta ou interpretação do agente.

> **Ensaio da Fase 1 feito (26 out 2026, ~01:10 Lisboa):** debate offline sobre «manter a DECK até ao rebalanceamento mensal?» em `debate/2026-10-26/` (00_pergunta → 10_tese_QNT_r0 → 20_critica_ADV_r1 → 21_risco_RSK_r1 → 22_pontuavel_JUI → 90_veredicto, mais `ledger.jsonl` com cadeia de hashes). Veredicto: **manter até 30 out, sem execução**. Todos os papéis foram **simulados pelo ORQ**; nenhum bot foi contactado, nenhuma ordem. Lições: (1) decisões "manter por regra" com p = 0,5 não são mensuráveis pelo JUI, o pré-registo do H-DAC-1 tem de tratar disto; (2) sem bots reais não há independência. Catálogo semeado em `debate/catalogo_objecoes.md` (OBJ-001 PEAD, OBJ-002 independência falsa). Falta para fechar a Fase 1: o mesmo ensaio com os bots reais a responder.
>
> **Estado em 26 out 2026 01:05 (Lisboa):** Fase 0 concluída e Fase 1 iniciada. Seis bots novos foram criados (ADV, RSK, QNT, MAC, JUI, EXE); ver secção «Equipa (bots criados)». Não foi colocada nenhuma ordem. Até 27 out o relatório diário automático continua a usar os papéis *dentro* do mesmo relatório (`AGENT_ROLES.md`); o DAC ainda não está ligado à rotina [repo].

---

## 0. O que o Tiago pediu e porquê (contexto para quem retomar)

- **t23u–t24u [chat]:** o Tiago imaginava "um bot para cada papel", que conversassem entre si e fossem orquestrados pelo bot principal. Perguntou qual dos dois modelos aprende mais e mais depressa, ignorando o custo. Resposta dada: bots separados por papel, com o Grok Bot a orquestrar, porque cada bot mantém memória e critérios próprios e o desafio entre eles é real.
- **t25u [chat]:** "monta a equipa necessária e a que fizer mais sentido… Sê arrojado." O Tiago descreveu a estratégia do "advogado do diabo" entre agentes: procurar defeitos nas teses dos outros até haver uma tese que ninguém consiga refutar. Perguntou como se chama e se compensa. Aceita o custo em tokens. Pediu ainda: "Documenta tudo tudo… Começa sim pela documentação", para que o trabalho se possa retomar se a quota falhar.
- **Objetivo de fundo (t16u, t18u, t20u) [chat]:** uma "máquina de dinheiro", com o máximo retorno o mais depressa possível. Faz day trading com a conta **paper** da Alpaca a partir dos relatórios diários e tem autonomia total. Só o dinheiro real, os emails e as contas precisam do Tiago.

---

## 1. Como se chama a estratégia

O que o Tiago descreveu é uma família de técnicas com vários nomes. Todas partilham a mesma ideia: separar quem **propõe** de quem **ataca** e só aceitar o que sobrevive ao ataque.

| Nome | Origem | O que acrescenta à ideia |
|---|---|---|
| **Multi-agent debate (MAD)** / *adversarial multi-agent debate* | Literatura de LLM [lit: Du et al. 2023; Liang et al. 2023] | Vários modelos respondem, leem as respostas dos outros e revêem a sua ao longo de várias rondas. |
| **Debate-to-consensus** / *argue-to-consensus* | Variante de MAD [lit: Du et al. 2023] | Para quando as respostas convergem. É literalmente o "até ninguém conseguir refutar" do Tiago. |
| **AI safety via debate** | Irving, Christiano e Amodei (2018) [lit] | Dois debatedores e um **juiz** separado. O juiz decide e não debate. |
| **Red team / blue team** | Militar e cibersegurança | Uma equipa constrói (blue) e outra tenta partir (red). |
| **Advogado do diabo** (*advocatus diaboli*) | Igreja Católica (canonizações) | Um papel institucional cujo dever é argumentar contra, mesmo sem acreditar no que argumenta. |
| **Crítica socrática** / *Socratic critique* | Filosofia | Perguntas sucessivas que expõem pressupostos e contradições. |
| **Dialética** (tese → antítese → síntese) | Hegel e Fichte | A síntese incorpora a objeção em vez de a ignorar. |
| **Adversarial collaboration** | Kahneman | Rivais combinam *à partida* que dados resolvem a disputa. |
| **Analysis of Competing Hypotheses (ACH)** | Heuer, CIA | Procura evidência que *elimine* hipóteses em vez de a que as confirma. |
| **Pre-mortem** | Gary Klein | "Imagina que já perdemos dinheiro com isto: porquê?" |
| **Falsificacionismo** | Karl Popper | Uma tese só vale o que vale o teste que poderia tê-la refutado. |

**No projeto vamos chamar-lhe "Debate Adversarial até ao Consenso" (DAC).** Informalmente é o **"Tribunal de Teses"**: quem defende, quem ataca, um juiz e um veredicto escrito.
- **Porquê este nome:** diz exatamente o que fazemos (adversarial), como acaba (consenso) e o que não é. Não é um "swarm" no sentido técnico. *Swarm* refere-se a muitos agentes simples com regras locais (enxame), e nós temos poucos agentes especializados com papéis fixos.
- **Termo técnico em inglês para código e mensagens entre agentes:** `adversarial debate-to-consensus` (prefixo `DAC`).

---

## 2. Compensa para nós? A resposta honesta

### 2.1 Porque ajuda [inference + lit]
1. **Menos pontos cegos partilhados.**
   - Hoje o challenger e o risk officer leem o *mesmo pacote* que o quant e o macro e são gerados na mesma corrida (`AGENT_ROLES.md`) [repo]. É o mesmo cérebro a discutir consigo próprio.
   - Com bots separados, cada um tem memória própria, fontes próprias e um histórico de erros próprio. O desafiador lembra-se do que *ele* apanhou da última vez e tem incentivo explícito para encontrar falhas.
2. **Aprendizagem mais rápida.**
   - Cada objeção é um "teste" gratuito à tese antes de arriscar dinheiro, mesmo que paper.
   - As objeções ficam registadas e voltam a ser usadas: um catálogo de modos de falha que cresce todos os dias. Já temos exemplos reais: a red team apanhou o look-ahead de sobrevivência no H-EV3M (D-098, A1), e a verificação no 2.º dia apanhou a re-compra em duplicado (K18) [repo].
3. **Disciplina contra a nossa maior ameaça.** Os nossos dados dizem que a maior parte das ideias falha:
   - 61 hipóteses foram rejeitadas em desenvolvimento;
   - o factor timing ficou em 0/9, com PBO 0,94;
   - o COT ficou em 0/38 [repo: `EXPERIMENT_LEDGER.md`, D-091].

   O risco principal é **acreditar numa ideia má**, não falhar uma ideia boa. Um atacante dedicado é a defesa certa contra isso.
4. **Precedente no domínio.** O TradingAgents (Xiao et al. 2024/25) [lit] modela uma casa de trading com:
   - analistas;
   - investigadores *bull* e *bear* em debate;
   - um gestor que arbitra;
   - uma equipa de risco com perfis agressivo, conservador e neutro;
   - um gestor de carteira que aprova.

   Reporta melhorias de retorno, Sharpe e drawdown num backtest curto. *Isto é uma afirmação dos autores e não foi replicada por nós.*

### 2.2 Os limites, ditos sem rodeios [lit + inference]
1. **O debate não bate sempre métodos mais baratos.**
   - Smit et al. (ICML 2024, "Should we be going MAD?") concluíram que o MAD "não supera de forma fiável" a *self-consistency* nem os *ensembles*, e que é sensível a hiperparâmetros como o grau de concordância entre agentes [lit].
   - Por isso o DAC é tratado como **uma hipótese a testar**, não como uma verdade (H-DAC-1, §5.4).
2. **Consenso não é verdade.**
   - Os LLMs tendem para a *conformidade*: o último a falar cede, ou todos convergem para a resposta mais confiante.
   - Todos os bots correm no **mesmo modelo de base**, por isso a independência é só parcial.
   - Mitigações:
     - **ronda 0 às cegas**: cada autor escreve a sua tese sem ver as outras;
     - pacotes de dados diferentes por papel;
     - dever de discordar para o desafiador;
     - um juiz que não debate;
     - o **juiz final é o mercado**, através de previsões pré-registadas e pontuadas por Brier.
3. **"Ninguém refutou" não quer dizer "provado".** Uma tese que sobrevive ao DAC passa a ser **candidata**. Não passa a ser "validada" nem a ser uma "oportunidade". Isto aplica as 8 condições do Tiago para o DF-RATES/2 (t15u):
   - não apresentar nada como oportunidade sem valor incremental demonstrado;
   - nunca validar nos mesmos dados.
4. **Custo e lentidão.**
   - Hoje o relatório é praticamente uma corrida do orquestrador.
   - Com 6 bots novos e até 3 rondas, um dia "Completo" pode chegar a cerca de **15–20 turnos de bot** em vez de um. Em tokens, a ordem de grandeza é de 10 a 20 vezes mais. É uma estimativa aritmética, não uma medição.
   - O Tiago aceita o custo (t25u). **O limite real é a quota**:
     - o On-Demand continua desligado;
     - não há serviços pagos sem aprovação;
     - o orçamento de €0–20/mês só se gasta com o OK dele.

     Daí os checkpoints em ficheiro depois de cada ronda e a lista de retoma (§7).
5. **Ruído de turnover.**
   - Mais debate pode gerar mais vontade de "fazer alguma coisa". A regra mantém-se: **negociar com razão, não por negociar**, porque o turnover destrói vantagem (D-091: break-even de cerca de 60 pb com turnover 3×) [repo].
   - O resultado por omissão de um debate inconclusivo é **manter / não fazer nada**.

### 2.3 Quando vale a pena: três modos
| Modo | Quando | Participantes | Rondas |
|---|---|---|---|
| **Completo** | Qualquer ordem nova ou aumento de posição na conta Alpaca paper. Qualquer nova pré-registação de hipótese. **Antes de abrir qualquer holdout**, que é one-shot e irreversível. Rebalanceamento mensal. Evento anómalo (ex.: DECK −8,5% num dia). Proposta de mudança de limites a levar ao Tiago | Todos | até 3 |
| **Leve** | Dia sem informação nova em que tudo fica "manter". Saída por regra já pré-definida (stop do protocolo) | Autor + Advogado do Diabo + Risco | 1 |
| **Nenhum** | Marcações, atualização de dados, sincronização, correções técnicas sem efeito em decisões | — | 0 |

**Recomendação:** **sim, compensa**, desde que se cumpram três condições:
1. se meça (H-DAC-1);
2. o resultado por omissão seja conservador;
3. o veredicto final seja dado pelos dados prospetivos e não pela concordância entre bots.

---

## 3. A equipa recomendada (7 bots: o orquestrador mais 6 novos)

**Princípio de desenho:** separar quem **propõe** (Quant, Macro), quem **ataca** (Advogado do Diabo), quem **limita** (Risco), quem **mede** (Juiz) e quem **executa** (Executor). O Orquestrador decide e responde ao Tiago. É a mesma separação de funções de uma casa de investimento real e de Irving et al. (debatedores ≠ juiz).

| # | Nome (pt-PT) | Código | Bot | Propósito numa linha |
|---|---|---|---|---|
| 1 | **Orquestrador** | `ORQ` | o Grok Bot atual, que já existe | Dirige o processo, sintetiza, decide dentro das regras, fala com o Tiago, é o único que faz git/push |
| 2 | **Advogado do Diabo** | `ADV` | novo | Ataca todas as teses: look-ahead, overfitting, custos, cenários adversos, precedentes de falha |
| 3 | **Guardião de Risco** | `RSK` | novo | Dimensiona (½ Kelly, travão −20%), verifica limites e concentração, tem **veto** sobre o risco |
| 4 | **Quant & Investigação** | `QNT` | novo | Gera e testa hipóteses (fábrica de hipóteses, pré-registo, PBO/DSR) e propõe teses com base em dados |
| 5 | **Macro & Eventos** | `MAC` | novo | Juros, câmbios, calendário, 8-K, resultados e metadados de notícias. Propõe teses de contexto e de evento |
| 6 | **Juiz de Calibração** | `JUI` | novo | Não debate. Verifica se cada tese é pontuável, regista previsões, calcula Brier e calibração, mantém o placar de cada bot |
| 7 | **Executor Paper** | `EXE` | novo | Executa só o que foi aprovado, apenas na conta **paper** da Alpaca. Reconcilia e reporta. Nunca opina sobre o que comprar |

### 3.1 Regras comuns a todos os bots (não negociáveis)
São as regras permanentes do Tiago (`NEXT_AGENT_HANDOFF.md`) [repo/chat]. Cada bot recebe-as no seu brief.
- **Dinheiro e execução:**
  - só a conta **paper** da Alpaca (`ALPACA-PAPER-001`);
  - **não há dinheiro real**, credenciais de execução real nem trades reais;
  - **não há On-Demand**, serviços pagos, subscrições nem emails sem aprovação do Tiago; os emails é ele que os envia.
- **Credenciais:**
  - ficam só no armazenamento aprovado (`~/.config/invest-agent/alpaca_paper.env`, 0600; o secret store da plataforma para a chave AV);
  - **nunca** se imprimem, se colam em mensagens entre bots, se registam em logs ou entram em Git.
- **Git:**
  - remoto apenas `TiagoBem/invest-agent`, que é privado;
  - nunca público, nunca *force*, nunca nada da RayaBrand/Raya Culture.
  - **Só o ORQ faz commit e push** (via `scripts/sync_github.sh`), para evitar conflitos e secrets acidentais.
- **Licenças:**
  - FRED excluído do uso por IA e do armazenamento;
  - GDELT só metadados;
  - Tiingo proibido;
  - Alpha Vantage só para testes técnicos;
  - dados de mercado da Alpaca só em memória (D-102), nunca em cache em disco nem publicados.
- **Método:**
  - pré-registo com hash antes de olhar para resultados;
  - nunca reafinar uma especificação rejeitada nos mesmos dados;
  - holdout bloqueado (2024-10..2026-09) aberto **uma vez**, com protocolo congelado e só com o OK do Tiago para o H-EV3M;
  - controlo de testes múltiplos;
  - baseline p=0,5 e valores *point-in-time*.
- **Risco:**
  - ½ Kelly com travão de −20%, aprovado pelo Tiago como base (t18u);
  - os limites do protocolo congelado (`ALPACA_PAPER_001_BASKET_SUBSET.md`: −20% → metade dos alvos e compras bloqueadas; −30% → cancelar, liquidar, kill);
  - **nenhum bot altera limites de risco automaticamente.**
- **Operação:**
  - janela de silêncio 07:15–09:30 de Lisboa (piloto e rotina diária);
  - **o piloto (`/workspace/invest-research`) não se toca**;
  - o comportamento da rotina diária não muda antes de 27 out;
  - não se apaga nada de forma destrutiva sem mostrar primeiro a localização, o conteúdo e a ação proposta.
- **Honestidade:**
  - nunca dizer "certo" nem "garantido";
  - os números vêm de ferramentas citadas (D-004), não da memória do bot;
  - abster-se é melhor do que inventar.
  - *Amendment 28 Oct 2026 (D-125):* inventing stays forbidden, but "no edge" is no longer a valid abstention for QNT/MAC. Each DAC day carries at least one honest directional, scorable thesis per author; see §4.2 and `DAC_OPERATIONS.md` §2.8.

### 3.2 Cada bot em detalhe

#### ORQ: Orquestrador (Grok Bot, já existe)
- **Faz:**
  - convoca o debate e escolhe o modo (§2.3);
  - distribui o pacote de dados do dia;
  - passa mensagens entre bots;
  - aplica as regras de paragem;
  - escreve a "Decisão do dia";
  - envia o relatório ao Tiago em pt-PT;
  - é o único que faz commit e push.
- **Pode:** desempatar um impasse (§4.5) e reduzir o risco unilateralmente.
- **Não pode:**
  - anular um veto do RSK para *mais* risco;
  - anular os gates determinísticos (forecast gate, gate de risco pré-trade);
  - apresentar uma tese como "validada" sem evidência prospetiva.

#### ADV: Advogado do Diabo
- **Faz:** ataca todas as teses do QNT e do MAC e também as do ORQ. Lista de verificação mínima:
  - look-ahead e dados *point-in-time*;
  - viés de sobrevivência;
  - multiple testing e *forking paths*;
  - custos, slippage e turnover;
  - regime (funciona em 2008, 2020 e 2022?);
  - capacidade e liquidez;
  - "quem está do outro lado do trade e porque estaria errado?";
  - pre-mortem;
  - teorias contrárias. O Tiago quer o máximo de fontes, incluindo as contraditórias (t18u).
- **Dever:** cada objeção tem de ser **material**: nomeia um cenário falsificável e os dados que o testariam. Objeções vagas não contam.
- **Mantém:** `debate/catalogo_objecoes.md`, com as objeções que já apanharam erros reais.
- **Não pode:** propor trades próprios, porque é atacante e não autor. Também não pode bloquear indefinidamente: as regras de paragem do §4.4 aplicam-se.
- **Porque está incluído:** é o núcleo do pedido do Tiago, e é o papel com mais valor por token num projeto em que a maior parte das ideias falha.

#### RSK: Guardião de Risco
- **Faz:**
  - converte uma tese aprovada num tamanho, com ½ Kelly sobre um Sharpe *encolhido e prospetivo* (D-093) e o nível de dimensionamento da tese (D-096);
  - verifica os limites 20/5/3%, o total exploratório de 15%, a concentração, a correlação com o que já existe e o drawdown face ao pico;
  - define a saída de cada posição *antes* da entrada.
- **Poder:** **veto** sobre qualquer ordem que exceda limites ou que não tenha saída definida. O veto só pode ser anulado pelo Tiago.
- **Não pode:**
  - alterar limites (só o Tiago pode);
  - aumentar o risco por iniciativa própria acima do que a tese pede.
- **Porque está incluído:** com o objetivo de "multiplicar depressa", a tentação é dimensionar demais. Com Kelly completo a probabilidade de um drawdown de −50% é de 50% (`MONEY_MACHINE_GAP_ANALYSIS.md` §1) [repo].

#### QNT: Quant & Investigação
- **Faz:**
  - a fábrica de hipóteses (`HYPOTHESIS_FACTORY.md`): pré-registo, backtest, PBO/CSCV, DSR, Romano-Wolf;
  - teses com base em sinais que já passaram (hoje só o H-EV3M, D-098);
  - a próxima investigação na fila: H-IND-LEAD, H-F2-CONF, H-F2-CROSS (D-094);
  - o F2 prospetivo (D-090).
- **Incorpora:** os papéis que hoje vivem no relatório, que são o fundamental (SEC), o técnico (as regras de tendência foram rejeitadas, 0/9, D-099, por isso o técnico fica aqui como verificação) e o ranking.
- **Não pode:**
  - abrir o holdout;
  - executar;
  - reafinar especificações rejeitadas;
  - usar fontes proibidas.

#### MAC: Macro & Eventos
- **Faz:**
  - juros (Treasury) e câmbios (BCE, com o uso por IA dependente da decisão do Tiago);
  - calendário de bancos centrais e BLS;
  - 8-K e EX-99.1 com hora de aceitação exata, e resultados;
  - metadados de notícias (GDELT só metadados).
  - Explica movimentos anómalos das posições. Exemplo: DECK a 23 out, resultados abaixo do esperado depois do fecho [repo: CHANGELOG].
  - Propõe teses de evento e de contexto, e mantém as teorias contraditórias lado a lado.
- **Incorpora:** os papéis geopolitical, news_verifier e macro do relatório.
- **Não pode:** usar FRED, Tiingo ou texto completo do GDELT, nem fazer previsões macro sem pré-registo. Lembrete: o DF-RATES/1 tem calibração duvidosa e vai ser substituído pelo DF-RATES/2 depois de 27 out, com as 8 condições do Tiago.

#### JUI: Juiz de Calibração
- **Faz:**
  - antes do debate, verifica se cada tese é **pontuável** (variável, horizonte, limiar, probabilidade, baseline);
  - regista as previsões no registo com hash;
  - pontua as previsões que maturam (Brier, log-loss, curvas de calibração, comparação com a baseline p=0,5 ou com a baseline do registo);
  - mantém o **placar por bot** (quem acerta, quem tem excesso de confiança);
  - mede o próprio DAC (H-DAC-1).
- **Não pode:**
  - debater ou tomar partido;
  - alterar previsões registadas;
  - anular o forecast gate determinístico (D-006).
- **Porque é um bot separado em vez de "Síntese":** a literatura de debate (Irving et al.; Khan et al. 2024) separa o **juiz** dos debatedores. É o que impede o "consenso" de virar conformidade: o juiz mede contra o mercado e não contra a opinião dos outros. A síntese fica com o ORQ (ver exclusões).

#### EXE: Executor Paper
- **Faz:**
  - corre `scripts/alpaca_daily_cycle.py`: `--dry-run` primeiro, depois `--submit` só com a "Decisão do dia" aprovada e o OK do RSK;
  - reconcilia;
  - escreve `reports/alpaca_paper/<data>.md`;
  - avisa o ORQ de rejeições, kills e desvios.
- **Só ele** (e o ORQ durante a transição) lê o ficheiro de chaves da Alpaca, através do próprio script, sem nunca imprimir as chaves.
- **Não pode:**
  - escolher ativos;
  - alterar tamanhos;
  - contornar o kill switch (`state/BROKER_KILL`; o re-armar exige uma mensagem explícita do Tiago);
  - tocar em qualquer endpoint *live* (o allow-list no código já o impede, D-101).
- **Porque está incluído:** separação de funções. Quem decide não carrega no botão, e quem carrega no botão não decide. Num sistema autónomo com dinheiro em jogo, mesmo paper, esta é a proteção contra erros como o K18 (comprar duas vezes).

### 3.3 Exclusões, e porquê
| Papel considerado | Decisão | Razão |
|---|---|---|
| Síntese / Chief of Staff | **Dentro do ORQ** | Um bot de síntese separado acrescenta um salto e dilui a responsabilidade. A síntese é o trabalho do orquestrador |
| Bull researcher separado | **Não** | O autor da tese (QNT ou MAC) já defende a tese. Um *bull* profissional ao lado empurraria para trades a mais |
| Analista técnico | **Dentro do QNT** | As regras de tendência foram rejeitadas nos nossos testes (0/9, D-099). Não justifica um bot próprio até haver uma hipótese técnica nova a passar |
| Analista fundamental | **Dentro do QNT** | Os dados da SEC são o ponto forte do QNT |
| Geopolítico / news verifier | **Dentro do MAC** | Ainda não há notícias licenciadas em texto completo (GDELT só metadados) |
| Portfolio analyst | **Dentro do RSK** | Exposição, correlação e drawdown são risco |
| Sentimento (Reddit/StockTwits) | **Não** | Sem fonte licenciada verificada |
| Cripto especialista | **Mais tarde** | O ETH tem só 1,76%. Entra se a cripto passar a ter peso ou hipóteses próprias |
| Segundo Advogado do Diabo (com outro "estilo") | **Fase 2+, se o H-DAC-1 mostrar valor** | Duplicar atacantes só faz sentido depois de se medir o primeiro |

**Porque 7 e não mais:** cada bot extra é mais uma voz no consenso e mais turnos por ronda. Acima de cerca de 7 a coordenação domina o trabalho e a independência real (o mesmo modelo de base) não aumenta. Cada exclusão acima tem uma condição de reentrada.

### 3.4 Brief-semente para cada bot (para o ORQ usar no CreateAgent, Fase 1)
Em inglês técnico. O ORQ cola-o como instrução inicial e acrescenta as regras comuns do §3.1 por inteiro.
- **ADV:** "You are ADV, the Devil's Advocate of invest-agent (owner Tiago Bem). Attack every thesis you receive. Check look-ahead/point-in-time, survivorship, multiple testing, costs/turnover, regime, liquidity, and who is on the other side; write a pre-mortem; bring contradictory theories. Every objection must be material: a falsifiable scenario plus the data that would test it. Never propose trades. Never see or request credentials. Work only from files under /workspace/invest-agent/debate/<date>/ and your memory; write your critique to the round file you are given. Default when unsure: object."
- **RSK:** "You are RSK, the Risk Guardian. Size approved theses at ≤ half-Kelly on a shrunk prospective Sharpe, enforce the frozen ALPACA-PAPER-001 limits (20/5/3% caps, 15% exploratory, −20% brake, −30% kill) and require an exit rule before any entry. You hold a veto that only Tiago can override. You never change limits."
- **QNT:** "You are QNT, Quant & Research. Propose theses only from validated or pre-registered evidence; pre-register (with hashes) before looking at results; use the hypothesis factory, PBO/CSCV, DSR, Romano-Wolf; never re-tune a rejected spec on the same data; never open the locked holdout; licences: FRED/Tiingo forbidden, GDELT metadata only, AV technical tests only."
- **MAC:** "You are MAC, Macro & Events. Explain the rates/FX/calendar/8-K/earnings context and abnormal moves of held positions; propose event/context theses as scorable forecasts; keep contradictory theories side by side; licences as QNT."
- **JUI:** "You are JUI, the Calibration Judge. You do not debate. You check every thesis is scorable, register forecasts, score matured ones (Brier, log-loss, calibration vs baseline), keep a per-bot scoreboard and run H-DAC-1. You cannot edit registered forecasts or override deterministic gates."
- **EXE:** "You are EXE, the Paper Executor. You run scripts/alpaca_daily_cycle.py (dry-run, then --submit only with an approved 'Decisão do dia' and RSK OK) on the Alpaca PAPER account only; reconcile and report. You never choose assets or sizes, never print keys, never bypass state/BROKER_KILL, never touch live endpoints."

---

## 4. Protocolo do debate no dia a dia

### 4.1 Onde fica tudo (fonte de verdade em ficheiros, não em conversa)
Proposta para a Fase 2. Os bots partilham a máquina (a box), mas **não partilham a conversa nem a memória**.
```
debate/<AAAA-MM-DD>/
  00_pacote.json            # dados congelados do dia: hashes dos snapshots, posições Alpaca, relatório v1/v3
  10_tese_<BOT>_<id>.md      # ronda 0, às cegas (cada autor sem ver os outros)
  20_critica_ADV_<id>_r<n>.md
  21_risco_RSK_<id>_r<n>.md
  22_pontuavel_JUI_<id>.md
  30_revisao_<BOT>_<id>_r<n>.md
  90_veredicto.md            # gate final, votos, dissidências, decisão do ORQ
  ledger.jsonl               # cadeia de hashes de cada ficheiro acima, append-only
debate/catalogo_objecoes.md  # objeções que já apanharam erros reais (ADV mantém)
debate/placar.json           # Brier/calibração por bot (JUI mantém)
```
- Um escritor por ficheiro.
- Só o ORQ faz commit. Os ficheiros entram na sincronização das 21:00, sujeitos às regras de publicação do D-085: nada de valores de fontes restritas e nada de dados da Alpaca em série.

### 4.2 Fluxo de uma tese
1. **Tese (ronda 0, às cegas).** O autor (QNT ou MAC) escreve:
   - o ativo ou a ação;
   - a direção;
   - o **mecanismo**: porque é que o mercado está errado e quem está do outro lado;
   - a evidência citada;
   - a previsão pontuável (variável, horizonte, probabilidade);
   - o que o faria mudar de ideias (a refutação aceite à partida, à maneira da *adversarial collaboration*);
   - a saída.
2. **Pontuabilidade (JUI).** Se a tese não for pontuável, volta ao autor. Não há debate sobre teses que não se podem medir.
3. **Crítica (ADV + RSK).** O ADV traz objeções materiais e o RSK traz o tamanho, os limites e a saída.
4. **Revisão (autor).** Para cada objeção, o autor tem três opções:
   - **(a) incorporar**, mudando a tese ou o tamanho;
   - **(b) refutar com dados**;
   - **(c) aceitar que fica em aberto**, o que reduz o tamanho ou o nível da tese.

   Ignorar uma objeção não é permitido. Fica registado como "sem resposta" e conta como em aberto.
5. **Rondas 2…n.** O ADV só pode trazer objeções *novas* ou mostrar que a resposta anterior não chega. *Amendment (D-124): no fixed round cap; rounds continue until convergence.*
6. **Gate e voto (§4.3).**
7. **Decisão do dia (ORQ)** em `90_veredicto.md`, com dissidências registadas. Segue para o EXE. A mensagem ao Tiago usa o formato que ele pediu: "Tiago, hoje a minha atenção vai para X, Y, Z", com o porquê didático, os montantes em €, a revisão das posições e as ordens de sair ou reforçar, sem palha.

*Amendment 28 Oct 2026 (D-124, D-125), English:*
- **Every integrated source feeds the debate.** Each round-0 thesis carries an evidence ledger that marks every packet block (including Polymarket odds `T:odds:polymarket:*`, CFTC TFF positioning `T:positioning:cftc_tff:*` and X narrative `T:narrative:x:*`) as supports / contradicts / not relevant with cited keys; ADV attacks with the contradicting or skipped blocks; JUI rejects a ledger that skips a block present in the packet.
- **Daily directional bet.** QNT and MAC each propose at least one directional, scorable tactical thesis per DAC day. Abstention is valid only for (1) no capital available under the brakes, naming the brake, or (2) a scorable hold thesis arguing that the existing open orders/positions are the best bet. Probabilities stay honest (near-baseline `pre_debate_p` is allowed and sized small); the M0 gate and all brakes still apply.

### 4.3 O que é, operacionalmente, a "melhor tese consensual"
Uma tese só sai como **aprovada para paper** quando todas estas condições se verificam:
1. **Nenhuma objeção material fica sem resposta.** Cada uma está incorporada, refutada com dados ou aceite com redução de tamanho.
2. **O ADV declara "sem objeções materiais novas".** Ou então a regra de paragem foi atingida e as objeções que restam estão escritas.
3. **O RSK dá OK** ao tamanho e à saída, sem veto.
4. **O JUI confirma o pré-registo:** a previsão está registada *antes* da ordem, com hash, com a baseline definida e com uma métrica de **Brier e calibração, não só a taxa de acerto**. Uma taxa de acerto de 60% com excesso de confiança perde para 55% bem calibrado.
5. **Voto:** o QNT, o MAC, o ADV e o RSK votam `aprova` / `aprova-com-reserva` / `rejeita` e cada voto leva uma razão de uma linha. A tese passa com **zero `rejeita` do RSK** e com a maioria dos restantes. O JUI não vota, porque é o juiz.
6. **Nível de evidência → tamanho** (D-096):
   - uma tese "não refutada" mas sem validação prospetiva fica no nível exploratório (≤ 3% por ativo, ≤ 15% no total);
   - só o histórico prospetivo pontuado pelo JUI faz subir de nível.

Consenso quer dizer "sobreviveu ao melhor ataque que conseguimos fazer hoje". **Não quer dizer "vai dar dinheiro".** A prova chega mais tarde, com o Brier.

### 4.4 Regras de paragem
- *Amendment 28 Oct 2026 (D-124, owner t164u), supersedes the 3-round cap:* Completo has **no fixed round cap**. Rounds continue while a round produces a new material objection, new packet evidence or a probability change, and stop at convergence (one full round with none of the three). Leve stays at 1 round.
- **Paragem** quando uma ronda não traz nenhuma objeção material nova, nenhuma evidência nova e nenhuma mudança de probabilidade.
- **Prazo horário:** o veredicto tem de estar pronto até às **14:15 de Lisboa**, antes da abertura dos EUA às 14:30 e do ciclo da Alpaca às ~15:00.
  - Sem veredicto a tempo, o resultado é **manter tudo e não fazer ordens novas**. *Amendment (D-124): a verdict before the 14:00 EXE cycle is preferred; while the debate is open no new tactical order is placed, and a verdict reached later may feed the next eligible EXE phase (`DAC_OPERATIONS.md` §2.3).*
  - As saídas já definidas pelas regras do protocolo executam na mesma.
- **Circularidade:** se o ADV repete uma objeção já respondida, o JUI marca-a como repetida e ela não conta.
- **Quota:** se a quota estiver perto do fim, o ORQ passa para o modo Leve e escreve o checkpoint (§7).

### 4.5 Quando o Orquestrador decide sozinho (overrule)
| Situação | O ORQ pode | O ORQ não pode |
|---|---|---|
| Impasse sem convergência à hora do EXE (D-124) | Escolher a opção **de menor risco** (tamanho mínimo, ou tese de manutenção da carteira aberta, D-125) e registar a dissidência | Escolher a opção de maior risco |
| Veto do RSK | Aceitar o veto ou levá-lo ao Tiago | Anular o veto para aumentar o risco |
| Regra dura em risco (licença, segredo, dinheiro real, holdout) | Parar o debate de imediato | — |
| Bot avariado ou sem quota | Seguir sem ele, no modo Leve, e assinalar no relatório | Inventar a posição do bot em falta |
| Gate determinístico (forecast gate, gate de risco pré-trade) | — | Anular. Os gates ganham sempre |
| "PARA" do Tiago | Criar `state/BROKER_KILL` de imediato | Re-armar sem uma mensagem explícita do Tiago |

### 4.6 Calendário diário proposto (Lisboa; a aplicar na Fase 2)
| Hora | Passo | Quem |
|---|---|---|
| 07:15–09:30 | **Janela de silêncio**: piloto às 07:30 (até 26 out), rotina diária às 07:30, relatório às 08:30. Não há debate | rotinas existentes |
| 09:30 | Pacote do dia congelado (`00_pacote.json`): relatório v1/v3, posições e ordens Alpaca (só leitura), eventos da noite | ORQ |
| 09:45–10:45 | Ronda 0 (teses às cegas) e pontuabilidade | QNT, MAC → JUI |
| 10:45–12:00 | Ronda 1: crítica e risco | ADV, RSK |
| 12:00–13:30 | Revisões e rondas 2–3 | autores, ADV, RSK |
| 13:30–14:15 | Gate, voto, veredicto, pré-registo das previsões | todos → JUI → ORQ |
| ~15:00 | Ciclo Alpaca paper: dry-run → submit → reconciliação | EXE (o ORQ durante a transição) |
| final da tarde | Mensagem ao Tiago com o veredicto e o estado da conta | ORQ |
| 21:00 | Sincronização com o GitHub (commit e push só pelo ORQ) | ORQ |
| semanal (sáb.) | Placar por bot, previsões que maturaram, revisão do catálogo de objeções, pós-mortem das perdas | JUI, ADV → ORQ |

### 4.7 Medir o DAC (para não ficarmos só na fé)
**H-DAC-1** fica proposta aqui e é pré-registada na Fase 2, *antes* do primeiro debate real.
- **Registo:** para cada tese, o ORQ regista a probabilidade **antes** do debate (o ORQ sozinho, como hoje) e a probabilidade **depois** do debate (o veredicto).
- **Comparação:** o Brier das duas, quando as previsões maturarem.
- **Critério:** o DAC acrescenta valor se o Brier pós-debate for melhor do que o pré-debate, com um intervalo de confiança por bootstrap que exclua zero, ao fim de pelo menos N previsões maturadas. N é fixado no pré-registo.
- **Medidas secundárias:**
  - fração de teses rejeitadas que teriam perdido dinheiro;
  - turnover;
  - desempenho da conta paper face ao SPY.
- **Se falhar:** passa-se para o modo Leve por omissão. Isto segue a regra "nunca apresentar como valor sem valor incremental demonstrado" (t15u).

---

### 4.8 Metacognição M0 (D-114, aprovado por voz a 27 out 2026)
Gate **determinístico**. Nenhum LLM decide o tamanho.
Cada aposta tática traz quatro campos (esquema `debate/schema/m0_metacognition.schema.json`; código `agent/debate/m0.py`):

| Campo | Significado |
|---|---|
| `pre_debate_p` | Probabilidade escrita **antes** de ver críticas (ronda 0 às cegas) |
| `post_debate_p` | Probabilidade depois do veredicto |
| `change_reason` | Obrigatório se as duas diferem |
| `new_evidence` | Ids de evidência que **não** estavam no pacote às cegas. Lista vazia = sem evidência nova |

Regra anti-escalada: se `post_debate_p` sobe e `new_evidence` está vazio, o tamanho usa `pre_debate_p`. O peso proposto (feito com a probabilidade posterior) é multiplicado por `pre_debate_p / post_debate_p`. Uma subida de confiança sem evidência nova não aumenta a aposta. Se a confiança desce, ou há ids novos, usa-se `post_debate_p`.
O intent tático aprovado vai para `debate/<data>/orders_intent.json` (esquema `debate/schema/orders_intent.schema.json`). Sem esse ficheiro, a manga tática fica a zero.

## 5. Decisões (copiadas para `DECISION_LOG.md`)
- **D-106:** adotar uma equipa multi-bot (ORQ + ADV, RSK, QNT, MAC, JUI, EXE), cada um como teammate Grok Bot separado. Decidido pelo Tiago em t24u–t25u; a composição é do agente.
- **D-107:** adotar o Debate Adversarial até ao Consenso (DAC) com:
  - os três modos;
  - o gate do §4.3;
  - as regras de paragem do §4.4;
  - o overrule assimétrico do §4.5;
  - a medição do próprio DAC (H-DAC-1).
- **D-108:** o CreateAgent fica adiado até esta documentação estar em commit. Razão: se a quota falhar a meio, a equipa tem de ser recriável a partir dos ficheiros.

---

## 6. Plano por fases
| Fase | Quando | Entregável | Critério de saída |
|---|---|---|---|
| **0: Documentação** | 26 out, ~01:00 (esta) | Este documento, D-106..D-108, ponteiros em `NEXT_AGENT_HANDOFF.md`, `PROJECT_STATUS.md`, `CHANGELOG.md`, `README.md`, `AGENT_ROLES.md`, K19 | Commit local, testes de docs a passar |
| **1: Criar a equipa** | Logo a seguir (ORQ) | CreateAgent para ADV, RSK, QNT, MAC, JUI, EXE com os briefs do §3.4 + §3.1; secção "Equipa" neste documento com os identificadores reais dos bots; um **debate de ensaio** sobre uma tese já conhecida (ex.: manter ou não a DECK) **sem ordens** | Os 6 bots respondem, respeitam as regras e o ensaio produz `debate/<data>/90_veredicto.md` |
| **2: Ligar ao dia a dia** | A partir de 27–28 out (depois da semana de teste) | Pré-registo do H-DAC-1; pasta `debate/` e ledger com hashes; calendário do §4.6; o EXE assume o ciclo da Alpaca (a rotina das 15:00 passa a chamar o EXE ou passa a correr só depois do veredicto); o relatório ao Tiago inclui a secção "Debate do dia" (teses, objeções principais, votos, dissidências) | Uma semana de debates completos sem violar regras; veredicto a tempo em ≥ 4/5 dias |
| **3: Pendentes de depois de 27 out** | 28 out → | Correção do ambiente SEC na rotina (patch `D-072_sec_daily_env_after_2026-10-27`); DF-RATES/2 com as 8 condições do Tiago, apresentado como tese ao DAC; relatório v3 na rotina da manhã; correção do no-op do sync; commit diário do registo Alpaca (lacuna conhecida, §8); atualização dos endpoints da Fed DDP antes de 9 nov | Cada item com D-xxx próprio |
| **4: Expansão condicionada** | Quando o H-DAC-1 tiver dados | Segundo ADV, bot cripto ou bot técnico, só se as condições do §3.3 se verificarem | Evidência no placar |

---

## 7. Lista de retoma (se a quota morrer a meio)
Quem retoma, seja o ORQ ou outro agente, faz isto **por esta ordem**:
1. Ler `docs/NEXT_AGENT_HANDOFF.md` e depois este documento.
2. `cd /workspace/invest-agent && git status --short && git log --oneline -5`. O último commit diz até onde chegou o trabalho.
3. Verificar se o ambiente existe: `ls .venv/bin/python` e `ls /workspace/invest-research/.venv/bin/python`. A box restaurou pastas a 23 out e apagou o `.venv` (K19). Se faltar, recriar **sem tocar nos dados nem no histórico do piloto**.
4. **Em que fase estamos?**
   - Não existe a secção "Equipa (bots criados)" no fim deste documento → a Fase 1 não começou. Executar o CreateAgent pela ordem do §3.4.
   - A secção existe mas está incompleta → criar só os bots em falta. **Não duplicar bots.** Confirmar primeiro a lista de teammates existentes.
   - Existe `debate/<hoje>/` sem `90_veredicto.md` → o debate ficou a meio. Se passar das 14:15, aplica-se o resultado por omissão (manter, sem ordens novas). Caso contrário, retomar na última ronda com ficheiro.
5. **Conta Alpaca:**
   - correr só em leitura (`scripts/alpaca_daily_cycle.py` sem `--submit`, que é o modo dry-run por omissão);
   - confirmar que não há ordens duplicadas;
   - nunca repetir um `--submit` sem ver o ledger `studies/paper/broker_ALPACA-PAPER-001.jsonl`. O ciclo é idempotente por data e fase, mas verifica-se na mesma.
6. **Antes de qualquer push:**
   - correr os testes (`.venv/bin/python -m unittest discover -s tests -t .`) e `scripts/docs_ledger.py --check`;
   - correr `scripts/sync_github.sh` só fora da janela 07:15–09:30;
   - nunca *force*.
7. Escrever uma linha no `CHANGELOG.md` com o que foi retomado.

---

## 8. Lacunas conhecidas relevantes para a equipa
- **K19:**
  - a 23 out às 10:43 a box restaurou as pastas dos projetos e apagou o `.venv`. Já foi recriado;
  - o piloto falhou a recolha de 24 out, sem recolha de recuperação, de propósito, para o piloto mostrar a falha honestamente;
  - 1 dos 32 testes do coletor do piloto falha (código de saída numa falha parcial de fonte) e será visto na avaliação do 7.º dia.
  - **Lição para a equipa:** cada bot verifica o ambiente antes de correr e não assume que o estado da máquina persiste.
- **Registo diário da Alpaca nem sempre em commit:** a 22 e 23 out o ledger e o resumo da conta paper ficaram fora do commit do dia e só entraram num commit posterior (22 out em `5754486`; 23 out em `f79e8b0`, exportado para o remoto como `3aae988`) [repo/chat]. A correção está na Fase 3, e com o EXE a ordem fica "ciclo → ORQ faz commit".
- **Mesmo modelo de base em todos os bots:** a independência é parcial (§2.2). As mitigações estão no §4.2 (ronda às cegas) e no §4.7 (medição).
- **Os bots não partilham a memória:** a fonte de verdade é o repositório (`debate/`, `docs/`). Qualquer acordo combinado só numa conversa e não escrito em ficheiro não existe para os outros.

---

## 9. Relação com o que já existe
- **`AGENT_ROLES.md`:** os papéis dentro do relatório (FAN, RED, RSK, AUD, COO, MAC, QNT, CHL, RKO, EXS…) **continuam** a correr dentro do relatório diário, que não muda antes de 27 out.
  - Os bots novos ficam *por cima*: recebem o relatório como parte do pacote e debatem as decisões que dele saem.
  - Os prefixos dos bots (ORQ, ADV, RSK, QNT, MAC, JUI, EXE) referem-se aos **bots**. Os prefixos de `AGENT_ROLES.md` referem-se às **especificações JSON** dos agentes do relatório.
  - Onde coincidem (RSK, QNT, MAC), o bot é o "dono" humano-equivalente desse papel e pode propor alterações às especificações. Essas alterações seguem o versionamento de `AGENT_ROLES.md`.
- **`ALPACA_PAPER_001_BASKET_SUBSET.md`:** é um protocolo congelado. O DAC **não** o altera. Uma mudança de protocolo é uma decisão D-xxx nova, debatida no modo Completo, e os limites só mudam com o Tiago.
- **`HYPOTHESIS_FACTORY.md`:** qualquer tese que precise de um teste novo entra na fábrica com pré-registo antes de ser debatida como trade.

---

## 10. Referências [lit]
- Du, Li, Torralba, Tenenbaum, Mordatch (2023). *Improving Factuality and Reasoning in Language Models through Multiagent Debate*. arXiv:2305.14325.
- Liang et al. (2023). *Encouraging Divergent Thinking in Large Language Models through Multi-Agent Debate*. arXiv:2305.19118.
- Irving, Christiano, Amodei (2018). *AI safety via debate*. arXiv:1805.00899.
- Khan et al. (2024). *Debating with More Persuasive LLMs Leads to More Truthful Answers*. ICML 2024.
- Smit, Duckworth, Grinsztajn, Barrett, Pretorius (2024). *Should we be going MAD? A Look at Multi-Agent Debate Strategies for LLMs*. ICML 2024, arXiv:2311.17371. Conclui que o MAD não supera de forma fiável a self-consistency e é sensível a hiperparâmetros.
- Xiao, Sun, Luo, Wang (2024/25). *TradingAgents: Multi-Agents LLM Financial Trading Framework*. arXiv:2412.20138. Usa investigadores bull/bear, um research manager, uma equipa de risco e um portfolio manager.
- Heuer (1999). *Psychology of Intelligence Analysis* (ACH). Klein (2007), "Performing a Project Premortem", HBR. Kahneman, *adversarial collaboration*. Popper, *The Logic of Scientific Discovery*.

---

## Equipa (bots criados)
Criados pelo ORQ (Grok Bot) a **26 out 2026 01:05 (hora de Lisboa)**, brief-semente §3.4 + regras §3.1. Nenhum debate real nem ordem até ao ensaio.

| Código | Nome | Identificador do teammate | Criado (Lisboa) | Brief |
|---|---|---|---|---|
| ORQ | Grok Bot (orquestrador) | eefec209-7ed6-46a6-b689-f36f8c40b89b | já existia | — |
| ADV | Advogado do Diabo | d406e9f3-e7fd-4d77-b3d6-da95ac703a42 | 26 out 2026 01:05 | §3.4 ADV |
| RSK | Guardião de Risco | 6537f2c2-0f5c-44eb-812e-0dfcdc4d2ccc | 26 out 2026 01:05 | §3.4 RSK |
| QNT | Quant & Investigação | be23245e-adee-4bb1-8e87-a17534f9bb06 | 26 out 2026 01:05 | §3.4 QNT |
| MAC | Macro & Eventos | f2962d39-7cf0-4e3e-86b5-349448025fb8 | 26 out 2026 01:05 | §3.4 MAC |
| JUI | Juiz de Calibração | 6b3e9aa8-4e38-4d2b-a2b5-5001b5153853 | 26 out 2026 01:05 | §3.4 JUI |
| EXE | Executor Paper | f36e9726-0090-461d-8076-57dd06964802 | 26 out 2026 01:05 | §3.4 EXE |

**Nota:** se a quota falhar a meio de um CreateAgent, não criar de novo um bot cujo ID já esteja nesta tabela.

---

## D-126 intelligence (English)

From 1 Nov 2026 the operative rules below sit on top of §4. The D-107 cap of three rounds is withdrawn: Completo continues until a round adds no new material objection, no new evidence and no probability change. QNT and MAC each propose at least one directional scorable thesis. Abstention is only `no_capital_under_brakes:<brake>` or `hold_thesis:<id>`.

OBJ-002 (one mind, shared transcript) is narrowed by a fresh ADV context: the attack receives the thesis JSON and the packet facts, and does not receive the QNT or MAC chat. Three lenses (`correct`, `current`, `source_real`) are fields. JUI uses the majority and does not vote.

A day is COMPLETE only after fan-in. Otherwise it is DEGRADED and the reason file is the record. RSK sizes, JUI scores and Time Machine odds are tool-printed and are quoted unchanged. A risk PASS matches one order fingerprint on that trading date. An exit is not blocked by a day limit. The Time Machine (seed 19) is an anchor for size, not a veto. Weekly dreaming writes proposals and does not apply them.

Every role, including the lived hist-sim host, receives that text through `INJECT_<ROLE>.md` and `role_intelligence`. The lived runner stays stopped while `control/status.json` is `paused_quota`.
