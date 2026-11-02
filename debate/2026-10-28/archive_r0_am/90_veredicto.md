# Veredicto (ORQ): DAC 2026-10-28 — sem apostas táticas

- **As-of:** 2026-10-28 ~09:42 Europe/Lisbon
- **Pacote:** `00_pacote.json` (sha256 `6563038fda6d8cde59269510d197a2c54d227a03c52ecbef1ee868fb8d6faf21`)
- **Modo:** sem tese pontuável → **não Completo**; sem `orders_intent.json` tático

## Decisão: **NENHUMA ordem tática hoje**

O EXE corre apenas as mangas de núcleo / recompras e saídas por regra do protocolo 002 (plano dry-run já no pacote: 28 ordens planeadas; sem táticas). Nenhuma ordem nova nasce deste debate.

## Gate

| Condição | Estado |
|---|---|
| ≥1 tese tática com forecast pontuável | **Não** — QNT e MAC absteveeram-se |
| JUI pontuabilidade | ✔ `22_pontuavel_JUI_none.md` e `22_pontuavel_JUI_sem_tese.md` aceitam as abstenções; sem forecast tático a registar |
| ADV críticas / RSK sizing | **Não aplicável** — 0 teses a atacar ou dimensionar (ronda ADV/RSK dispensada) |
| `rsk_ok` para `orders_intent` | **N/A** — ficheiro não emitido |
| Evidência de preço / notícias / holdings no pacote | Em falta (actionability = none no relatório da manhã) |

## Ronda 0 (bots reais)

| Bot | Ficheiro | Decisão | Hash sha256 |
|---|---|---|---|
| QNT | `10_tese_QNT_none.md` | Sem tese hoje | `33da279134ac02e47345ae3456ddd09dd1c4d83a5894b89ee6f0ea03b255c439` |
| MAC | `10_tese_MAC_sem_tese.md` | Sem tese táctica | `d6bf17b37d1d739330af4fb43eb640930c5bdb55779da9463e7ccb1b95e26f4a` |
| JUI | `22_pontuavel_JUI_none.md` | Abstain QNT aceite | `ed6578a82209bfb16f9df4d49b29074d375c70baaf424eabb1329b923490623f` |
| JUI | `22_pontuavel_JUI_sem_tese.md` | Abstain MAC aceite | `48a91bfd41ad6a20ad65605f4b64232584cafd075b4f4112f6040ba856703108` |

Motivo comum (citado pelos autores, alinhado ao pacote): sem fonte de preço validada não há ref+stop citável; sem notícia/evento com licença não há canal de transmissão; o ranking fundamental e as FC da manhã (`FC:UST10Y:…`, `FC:EURUSD:…`) são learning-loop / qualidade reportada, **não** ordens day-trade.

## Previsões

Nenhuma previsão tática nova pré-registada neste veredicto. As FC da manhã permanecem no learning loop (já no relatório diário).

## O que o EXE deve fazer às ~14:00

1. Correr o ciclo paper 002 com o plano de núcleo/recompras (e venda ETH planeada no dry-run), **sem** ler um `orders_intent.json` tático (não existe).
2. Não inventar apostas na ausência deste ficheiro.
3. Reportar fills / rejeições na mensagem pós-execução.

## Dissidências / pendentes

- Nenhuma dissidência de voto — não houve tese a votar.
- **Pendente de sistema (não bloqueia hoje):** integrar fonte de preços validada e notícias com licença no pacote diário, senão os dias Continuarão a fechar em abstain tático.
- Passagem vivida hist-sim continua em `paused_quota` (retoma 1 nov ou quando o owner liberar).

## Encerramento

Debate do dia **fechado** ~09:42 Lisboa. Ledger actualizado com este ficheiro. ADV e RSK informados de que não há ronda de ataque/sizing.
