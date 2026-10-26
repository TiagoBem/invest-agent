# Veredicto (ORQ): debate de ensaio de 26 out 2026: DECK

> **ENSAIO.** Nenhuma ordem, nenhum `--submit`, nenhuma chamada à Alpaca. Nenhum bot real participou: o ORQ escreveu todos os papéis. Não conta para o H-DAC-1 nem para o placar.

## Decisão: **(A) MANTER a DECK até ao rebalanceamento mensal de 30 out 2026.** Sem reforço, sem venda antecipada, sem execução.

## Gate do §4.3
| Condição | Estado |
|---|---|
| 1. Objeções materiais com resposta | ADV-1 (PEAD) **aceite em aberto**: o efeito é reconhecido e enviado para a fábrica de hipóteses; o tamanho já é mínimo (0,2%), por isso não há redução. ADV-2 **em aberto**, sem efeito na decisão de 4 dias, verificar no 10-Q. ADV-3 **incorporada**: a Fase 2 repete com bots reais. ADV-4 **coberta** pela refutação (i). ADV-5 **fraca**: registada, não conta. |
| 2. ADV sem objeções novas | ✔ declarado na ronda 1 |
| 3. RSK OK, sem veto | ✔ |
| 4. JUI: pontuável e pré-registado | ✔ pontuável; não registado no registo real por ser ensaio |
| 5. Votos | QNT `aprova`: a regra do cabaz manda manter e a recompra reforça o critério de entrada. ADV `aprova-com-reserva`: o PEAD está contra, mas o custo de estar errado é ~0,02% do património e sair por juízo estraga o teste. RSK `aprova`: dentro dos limites, com saída definida. MAC: **ausente** (não simulado neste ensaio; §4.5, "seguir sem ele e assinalar"). |
| 6. Nível de evidência → tamanho | dev_supported, 0,20% do património; sem mudança |

## Porquê (didático, para o Tiago)
1. A DECK está na carteira por uma regra (empresas que recompram muitas ações), não por uma aposta na marca. Essa regra só se revê no fim do mês.
2. A queda veio de vendas abaixo do esperado, mas o lucro por ação subiu e continuam a recomprar ações. É uma desilusão, não uma empresa em apuros.
3. O argumento mais forte para vender é que ações que desiludem nos resultados costumam continuar a descer algumas semanas. Isso é real, mas ainda não o testámos nos nossos dados; vender por palpite estragaria o teste do cabaz.
4. A posição vale ~186 USD. Mesmo outra queda de 30% custaria ~56 USD (0,06% da conta).

## Dissidências e pendentes
- **Dissidência ADV (registada):** o PEAD está contra a posição; manter é a decisão de processo, não uma previsão de subida.
- **Pendente 1:** propor **H-PEAD** (drift pós-resultados com surpresa negativa de receita) à fábrica de hipóteses, com pré-registo, fora do holdout, **antes** de qualquer regra de saída por evento.
- **Pendente 2:** verificar no 10-Q da Deckers lucro líquido vs EPS diluído (ADV-2).
- **Gatilho de revisão antes de 30 out:** 8-K ou notícia de fundo nova sobre a Deckers → debate Completo; um preço mais baixo sozinho não é gatilho.

## O que o ensaio provou sobre o protocolo
- A estrutura de pastas e a ordem tese → crítica/risco → pontuabilidade → veredicto funcionam e são retomáveis só a partir de ficheiros.
- **Problema detetado:** quando a decisão é "manter por regra" com p = 0,5, o JUI não consegue medir nada. O H-DAC-1 tem de pontuar **decisões com probabilidade ≠ baseline** ou usar outra métrica para decisões de processo (ex.: P&L evitado vs regra). A tratar no pré-registo do H-DAC-1 (Fase 2).
- **Problema detetado:** um único agente a simular todos os papéis não tem independência (ADV-3). O ensaio prova o formato, não o valor.
