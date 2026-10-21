# Relatório diário v2 (protótipo opt-in) — 2026-10-21

Gerado 2026-10-21T09:44+01:00 (Lisboa). Dados do último run diário real: `daily/2026-10-21` (só leitura; corte de informação 2026-10-21T08:32:50+01:00). **Não é aconselhamento financeiro.** Não é usado pela rotina diária durante a semana de teste.

Etiquetas: [FACTO] = dado oficial tal como publicado, [ESTIMATIVA] = saída de modelo com método e incerteza, [HIPÓTESE] = ideia a testar / não demonstrada, [OPINIÃO DO AGENTE] = juízo do agente.

## 0. Estado dos dados (transparência)

| Fonte | Estado | Data/hora dos dados | Nota |
|---|---|---|---|
| ecb_eurofxref:hist90d | ao vivo (obtido neste run) | 2026-10-21 08:32 (Lisboa) | — |
| us_treasury_par_yield:2026 | ao vivo (obtido neste run) | 2026-10-21 08:32 (Lisboa) | — |
| SEC EDGAR (27 ficheiros: companyfacts, frames, submissions) | **em cache** (snapshot fixado) | 2026-10-20 15:45 (Lisboa) a 2026-10-20 15:46 (Lisboa) | blocked_config: SEC_CONTACT_EMAIL not set (SEC requests fail closed) |
| CFTC COT (arquivo local) | em cache | semana 2026-10-13, publicado 2026-10-16 20:30 (Lisboa) | só relatórios publicados antes do corte |
| SEC companyfacts (bulk, modelo F2) | em cache | 2026-10-20 22:13 (Lisboa) | descarregado uma vez; não actualizado pela rotina |

- Falhas de actualização neste run: 0 (nenhuma); fontes indisponíveis: 0; erros no manifesto: 0; saúde do run: ok.
- Estado SEC: `blocked_config: SEC_CONTACT_EMAIL not set (SEC requests fail closed)` — a rotina usa de propósito snapshots fixados durante a semana de teste (D-037).
- Análises afectadas por dados em cache ou incompletos: ranking fundamental R/1 e rácios (dados SEC de 2026-10-20; arquivos posteriores não incluídos); previsões F2 (bulk SEC de 2026-10-20).

## 1. Conclusão [OPINIÃO DO AGENTE]

**Hoje não há nenhuma oportunidade suficientemente suportada.** Nenhuma ideia tem grau A: as que passaram algum teste falharam replicação, custos agravados, só medem exactidão (não retorno) ou não têm preços licenciados para serem implementadas. Não invento recomendações para preencher o relatório.

## 2. Factos de hoje [FACTO]

| Série | Valor | Data | Disponível | Estado |
|---|---|---|---|---|
| Treasury 3Mo | 4.26% | 2026-10-20 | 2026-10-21T00:00:00-04:00 | ao vivo |
| Treasury 2Yr | 4.79% | 2026-10-20 | 2026-10-21T00:00:00-04:00 | ao vivo |
| Treasury 10Yr | 5.12% | 2026-10-20 | 2026-10-21T00:00:00-04:00 | ao vivo |
| Treasury 30Yr | 5.42% | 2026-10-20 | 2026-10-21T00:00:00-04:00 | ao vivo |
| Spread 10A−2A | 0.33% | 2026-10-20 | derivado | — |
| ECB USD por EUR | 1.1215 | 2026-10-20 | ECB (referência, 16:00 CET) | ao vivo |
| ECB GBP por EUR | 0.84028 | 2026-10-20 | ECB (referência, 16:00 CET) | ao vivo |
| ECB JPY por EUR | 177.34 | 2026-10-20 | ECB (referência, 16:00 CET) | ao vivo |
| ECB CHF por EUR | 0.9237 | 2026-10-20 | ECB (referência, 16:00 CET) | ao vivo |

Posicionamento COT (CFTC, domínio público; só relatórios já publicados à hora de corte):

| Mercado | Semana (terça) | Publicado | Categoria | Net/OI | Δ1 sem. | Percentil 3a | z 3a | Extremo |
|---|---|---|---|---|---|---|---|---|
| EUR | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | lev_money | -7.8% | -2.7% | 0.02 | -2.19 | baixo |
| EUR | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | asset_mgr | 22.9% | 1.0% | 0.03 | -2.11 | baixo |
| JPY | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | lev_money | -9.0% | -2.2% | 0.70 | 0.47 | — |
| JPY | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | asset_mgr | 17.6% | -0.8% | 0.74 | 0.86 | — |
| GBP | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | lev_money | 3.8% | -0.8% | 0.10 | -1.41 | baixo |
| GBP | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | asset_mgr | -54.3% | 0.4% | 0.01 | -1.85 | baixo |
| UST 10A | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | lev_money | -37.9% | -0.6% | 0.42 | -0.35 | — |
| UST 10A | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | asset_mgr | 49.8% | 0.6% | 1.00 | 1.94 | alto |
| UST 2A | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | lev_money | -30.0% | -2.0% | 0.95 | 2.07 | alto |
| UST 2A | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | asset_mgr | 39.4% | 2.0% | 0.24 | -0.73 | — |
| WTI | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | m_money | 2.1% | -0.7% | 0.14 | -1.03 | — |
| WTI | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | prod_merc | 18.6% | 0.9% | 0.96 | 1.56 | alto |
| Gás natural (Henry Hub) | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | m_money | -7.3% | 0.7% | 0.13 | -1.10 | — |
| Gás natural (Henry Hub) | 2026-10-13 | 2026-10-16 20:30 (Lisboa) | prod_merc | -0.6% | -0.2% | 0.83 | 0.82 | — |

[OPINIÃO DO AGENTE] Os extremos de posicionamento são factos descritivos. Os testes pré-registados (COT1–COT8, COTEQ) não encontraram valor preditivo suficiente; não assumo que os grandes operadores acertam na direcção.

## 3. Candidatos ordenados por grau de evidência (não por pontuação)

| Grau | Significado |
|---|---|
| A | replicado, sobreviveu ao red team, após custos, implementável |
| B | passou o gate pré-registado (só exactidão ou ainda sem replicação) |
| C | frágil: falhou replicação, custos agravados ou escolha de benchmark |
| D | pré-registado e não suportado |
| X | não avaliável (dados em falta ou sem licença) |

### T6 — Previsão da receita do próximo trimestre (F2, OLS) como ferramenta de análise — grau **B**

- Tese [HIPÓTESE]: Previsão da receita do próximo trimestre (F2, OLS) como ferramenta de análise. Mecanismo proposto: a receita tem persistência e sazonalidade; um modelo simples aproveita o crescimento homólogo recente
- Evidência [FACTO] (testes registados): desenvolvimento 2012–2023: MAE relativo 0,62 vs passeio aleatório sazonal, 12/12 anos; holdout único 2024-10..2026-09 (PASSOU): 0,657 (IC95 0,641–0,673), 7/7 trimestres; vs crescimento homólogo ingénuo 0,912
- Valuation: não aplicável: prevê receita, não preço nem retorno
- Catalisadores: cada 10-Q/10-K (verifica a previsão)
- Riscos / contra-argumentos: ganho sobre o método ingénuo é pequeno (~9%); exactidão de receita não implica retorno
- Invalidação: MAE relativo ≥ 1 em previsões novas (origens ≥ 2026-10)
- Horizonte: 1 trimestre
- Incerteza [OPINIÃO DO AGENTE]: intervalo 80% com cobertura 82% no holdout
- Fontes: SEC EDGAR XBRL (domínio público); reports/F2_holdout_2026-10-21.md

### T7 — Pedidos de adiamento (NT 10-Q/10-K) como sinal de risco na receita seguinte — grau **B**

- Tese [HIPÓTESE]: Pedidos de adiamento (NT 10-Q/10-K) como sinal de risco na receita seguinte. Mecanismo proposto: atraso no reporte associa-se a problemas operacionais/contabilísticos
- Evidência [FACTO] (testes registados): H-NT2 (2009–2023): crescimento seguinte da receita −5,1 p.p. (t −4,5) vs pares; sobrevive a controlo de tamanho e placebo; em EPS ≈ placebo
- Valuation: não feita
- Catalisadores: novos NT no índice EDGAR
- Riscos / contra-argumentos: só desenvolvimento (sem holdout); sinal raro; adicionar ao F2 não melhorou o erro (F1v2: 0,9999)
- Invalidação: efeito ≥ 0 em NT novos
- Horizonte: 1–4 trimestres
- Incerteza [OPINIÃO DO AGENTE]: média
- Fontes: EDGAR full-index; reports/study_CAL_NT_2026-10-21.md, reports/nt_redteam_2026-10-21.md

### T1 — Tilt de valor fora dos EUA (factor JKP world ex-US) — grau **C**

- Tese [HIPÓTESE]: Tilt de valor fora dos EUA (factor JKP world ex-US). Mecanismo proposto: prémio de risco/erro de expectativas em acções baratas; replicado na literatura, mas com custos de implementação
- Evidência [FACTO] (testes registados): H-J8: alpha vs qualidade+mercado +3,71%/ano (t 3,89, 2005–2023, Holm p 0,001); H-J8R pré-2005 replicou: world_ex_us:value; custos 2x: +1,32% (t 1,39); contra todos os 12 temas: −0,80% (t −2,51)
- Valuation: não feita: carteira factorial em papel, sem preços licenciados de um veículo concreto
- Catalisadores: nenhum datado; factores não têm catalisador
- Riscos / contra-argumentos: desaparece com custos a dobrar e quando se controla pelos outros factores; carteiras long-short em papel; sem veículo implementável com preços licenciados
- Invalidação: alpha ≤ 0 numa janela nova pós-2024
- Horizonte: anos
- Incerteza [OPINIÃO DO AGENTE]: alta: t cai de 3,9 para 1,4 com custos realistas
- Fontes: JKP global factors (CC BY-NC 4.0); reports/jkp_batch_S2_2026-10-21.md, reports/jkp_redteam_S2_2026-10-21.md

### T2 — Valor em mercados emergentes (factor JKP) — grau **C**

- Tese [HIPÓTESE]: Valor em mercados emergentes (factor JKP). Mecanismo proposto: idem T1; maior dispersão de preços nos emergentes
- Evidência [FACTO] (testes registados): H-J8 +4,18%/ano (t 3,80); pré-2005 +3,33% (t 2,01) mas Holm p 0,133 → não replicou; custos 2x t 1,95
- Valuation: não feita (idem T1)
- Catalisadores: nenhum
- Riscos / contra-argumentos: não replicou com o gate pré-registado; custos de empréstimo de títulos nos emergentes
- Invalidação: já invalidado no gate de replicação
- Horizonte: anos
- Incerteza [OPINIÃO DO AGENTE]: alta
- Fontes: idem T1

### T5 — Empresas do topo do screen fundamental (R/1) — grau **X**

- Tese [HIPÓTESE]: Empresas do topo do screen fundamental (R/1). Mecanismo proposto: qualidade/crescimento reportados
- Evidência [FACTO] (testes registados): sem preços licenciados → sem valuation nem retorno
- Valuation: impossível sem preços licenciados
- Catalisadores: resultados trimestrais (10-Q)
- Riscos / contra-argumentos: o ranking não mede preço; boa empresa ≠ bom investimento
- Invalidação: —
- Horizonte: —
- Incerteza [OPINIÃO DO AGENTE]: não quantificada
- Fontes: SEC companyfacts (snapshot em cache, ver secção 0)

Outras hipóteses testadas (não suportadas ou frágeis):

| Id | Hipótese | Grau | Resultado registado |
|---|---|---|---|
| T3 | Duração em Treasuries via COT (COT6R) | D | +1,13%/ano WF (IC90 −0,45 a +2,82), RW p 0,72 |
| T4 | COT em FX (COT1–COT7) | D | 0/21 elegíveis; melhor +0,12%/ano |
| T8 | COT em índices de acções (COTEQ) | D | 0/17; melhor +1,50%/ano (t 0,98), placebo p 0,29 |
| T9 | Leilões do Tesouro fracos/fortes (AUC) | D | −0,01 bp (t −0,02) |
| T10 | Reexpressões 10-K/A (RST) | C | gate passou (t 5,7) mas placebo maior → marca o tipo de empresa, não o evento |
| T11 | 10-K/A alarga intervalos (CAL1) | C | passou em F1-rev/F2, efeito pequeno; F1-eps falhou |
| T12 | F1 v2 (NT como variável + quantis condicionais) | D | 0/3; cobertura 72,8% |

## 4. Estimativas [ESTIMATIVA]

Previsões F2 de crescimento homólogo da receita do próximo trimestre (OLS pré-registado; MAE relativo 0,62 vs passeio aleatório sazonal em 2012–2023 e 0,657 no holdout único 2024-10..2026-09, cobertura do intervalo 80% = 82% no holdout). Regra de reajuste validada: treino com resultados arquivados antes de 2026-01-01. **É uma previsão de receita, não de retorno da acção.**

| Empresa (rank R/1) | Trimestre base | Arquivado | Último YoY | Previsão YoY próximo trim. | Intervalo 80% | Estado |
|---|---|---|---|---|---|---|
| GENERAL MOTORS COMPANY (1) | 2026-06-30 | 2026-07-21 | 1.9% | 1.2% | -16.2% a 19.7% | nova, não registada |
| Meta Platforms, Inc. (2) | 2026-06-30 | 2026-07-30 | 24.7% | 17.8% | 0.4% a 36.4% | nova, não registada |
| Alphabet Inc. (3) | 2026-06-30 | 2026-07-23 | 21.7% | 15.6% | -1.8% a 34.1% | nova, não registada |
| Apple Inc. (4) | 2026-06-27 | 2026-07-31 | 15.1% | 9.3% | -8.1% a 27.9% | nova, não registada |
| McKESSON CORPORATION (5) | 2026-06-30 | 2026-08-05 | 7.4% | 4.6% | -12.8% a 23.2% | nova, não registada |
| UnitedHealth Group Incorporated (6) | 2026-06-30 | 2026-08-10 | 0.4% | 1.4% | -16.0% a 19.9% | nova, não registada |
| Cencora, Inc. (7) | 2026-06-30 | 2026-08-05 | 4.9% | 3.5% | -13.9% a 22.0% | nova, não registada |
| MICROSOFT CORPORATION (8) | 2026-06-30 | 2026-07-29 | 16.3% | 13.8% | -3.6% a 32.3% | nova, não registada |

(n treino 157437; valores em log-crescimento (≈ % para valores pequenos); estas previsões NÃO estão no registo de previsões.)

Retorno esperado / risco: **não estimado** — não existe método defensável sem preços licenciados e sem um modelo com historial calibrado.

## 5. Cenários [HIPÓTESE] (sem probabilidades: nenhum modelo calibrado as suporta)

- Juros sobem mais (curva mais inclinada): penaliza duração longa; o cash a 3M continua a render o seu yield conhecido.
- Juros descem (abrandamento): duração beneficia; factores de valor historicamente sofrem em recessões curtas.
- Estabilidade: o cash/T-bills são a referência a bater após custos por qualquer ideia.

## 6. Comparação com alternativas

- [FACTO] Cash / T-bill 3M: 4.26% ao ano, conhecido hoje. Qualquer candidato tem de bater isto **após custos e risco**.
- [FACTO] Treasury 2A: 4.79%; 10A: 5.12% (yields, não retornos esperados).
- [OPINIÃO DO AGENTE] Nenhum candidato tem evidência suficiente para preferir a estas alternativas.

## 7. Como ler uma tese (pedagógico)

Cada candidato da secção 3 segue a mesma estrutura:
1. **Tese** — a afirmação concreta, tratada como hipótese até ser testada.
2. **Evidência** — testes registados *antes* de ver os resultados, fora da amostra, com custos e correcção para múltiplos testes.
3. **Valuation** — preço vs fundamentos; sem preços licenciados não é feita (e digo-o).
4. **Catalisadores** — eventos datados que podem revelar se a tese está certa.
5. **Riscos** — o melhor argumento contra.
6. **Invalidação** — o que, se acontecer, me obriga a abandonar a tese.
7. **Horizonte** — prazo em que a tese deve funcionar.
8. **Incerteza** — quão largo é o intervalo de resultados plausíveis.
9. **Fontes** — de onde vêm os números (ficheiros e dados públicos).
Só o grau A pode virar oportunidade; hoje nenhum chega lá.

## 8. Previsões registadas

Novas neste run (2026-10-21): 2
- `FC:UST10Y:above_latest:2026-10-21:v1` — registada 2026-10-21; avaliação 2026-11-20; probabilidade registada 0.76 (sem evidência de calibração).
- `FC:EURUSD:interval80:2026-10-21:v1` — registada 2026-10-21; avaliação 2026-11-20; intervalo 1.1018, 1.1415.

Registadas anteriormente: 3
- `FC:AAPL:12m_total_return_vs_SPY:2026-10-16:v1` — registada 2026-10-19; avaliação 2027-10-16; sem número.
- `FC:UST10Y:above_latest:2026-10-20:v1` — registada 2026-10-20; avaliação 2026-11-19; probabilidade registada 0.76 (sem evidência de calibração).
- `FC:EURUSD:interval80:2026-10-20:v1` — registada 2026-10-20; avaliação 2026-11-19; intervalo 1.1018, 1.1415.

Nenhuma previsão venceu ainda (a primeira avalia-se em 2026-11-19).

## Limitações

- Sem preços de acções/ETFs licenciados: não há valuation, retorno esperado nem timing para títulos individuais.
- Factores JKP são carteiras long-short em papel (CC BY-NC 4.0, uso não comercial).
- Proxies de preço COT: FX do ECB, Treasuries sintéticos a partir de yields (proxy), spot EIA (sem roll).
- Dados SEC: fonte SEC EDGAR (dados públicos); este relatório não é afiliado nem aprovado pela SEC.
