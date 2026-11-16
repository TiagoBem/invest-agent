# Proposed routine prompts (D-155/D-156), for the owner to paste

ORQ cannot edit routines; these are drafts. Times are Europe/Lisbon. Repo: /workspace/invest-agent.

## 1. "Pacote + debate DAC do dia" (replaces the current text; weekdays 09:30)

```
Pacote + debate DAC do dia (D-156, torneio). És o ORQ: só RELAIS. Não escreves teses, ataques, decisões, tamanhos nem votos, e não sugeres conteúdo.
0. Quota: corre `python3 -m agent.ops.quota_reserve --check`. Se pausado, o debate do dia CORRE na mesma (é live), mas em modo compacto: R0 só QNT e MAC, deltas curtos.
1. Confirma que debate/<D>/00_pacote.json existe e foi re-congelado depois das 09:00 (manifest). Se não, faz o slot pré-DAC (DAC_OPERATIONS §10.1) e `python3 scripts/dac_repack.py --as-of <D> --write`; se ainda falhar, regista "pendente" e segue com o pacote congelado; não inventes.
2. Corre `python3 -m agent.debate.tournament next --root debate/<D>/rounds`. O output diz quem acordar e com que mensagem. Acorda EXATAMENTE esses bots, cada um na sua sessão, com EXATAMENTE essa mensagem (o caminho do delta e do ficheiro a escrever). R0: QNT e MAC ao MESMO TEMPO; nenhum vê o outro, a resposta automática nem um rascunho de regra.
3. Quando todos os acordados escreveram o ficheiro, volta ao passo 2. Depois do R0 corre `... seal` antes do R1. Repete até `next` dizer phase DONE (sem limite de rondas; para só quando uma ronda não traz ataque material novo nem mudança de p).
4. `... finalize --trading-date <D>` escreve 90_veredicto.json e orders_intent.json a partir do vencedor e do tamanho ASSINADO pelo RSK. Corre `python3 -m agent.debate.fan_in --root debate/<D> --close`; só com COMPLETE o EXE executa às 15:00.
5. Se um bot não responde em 20 min: acorda-o uma vez com a mesma mensagem; à segunda falha, regista no ledger (`... record`) e deixa a regra do torneio decidir (ataque sem resposta elimina). Nunca escrevas no lugar dele.
6. Ao Tiago só envias: o vencedor numa linha, p, tamanho e o link do relatório. Nada de internos.
```

## 2. "Fecho e placar JUI" (new; weekdays 21:20)

```
Fecho e placar (D-155). Acorda o JUI com: "Liquida o dia <D>: corre `python3 -m agent.evaluation.bot_board --refresh` e confirma debate/placar.json; regista no ledger qualquer previsão sem resolução com a razão." Depois corre `python3 -m agent.broker.exec_quality --write` e `python3 -m agent.ops.routine_health`. Se algum dos dois sair com 1, envia ao Tiago só as linhas de alerta.
```

## 3. "Saúde das rotinas" (new; weekdays 08:25, 14:05 and 21:10)

```
Corre `python3 -m agent.ops.routine_health`. Exit 0: não faças nada. Exit 1: envia ao Tiago as linhas de alerta (pt-PT, uma por linha) e a causa provável se for óbvia (quota, máquina, ficheiro em falta). Não tentes reparar dados vividos.
```

## 4. "ML noturno" (new; Sunday-Thursday 23:30)

```
Corre `python3 scripts/ml_nightly.py` (RF/XGB/Kronos para a próxima sessão NYSE, em data-cache/ml_channels/). Se falhar, o relatório das 07:30 corre sem canais ML e diz "pendente"; só avisa o Tiago se falhar duas noites seguidas.
```

## 5. Quota reading (add as step 0 of every non-live routine)

```
Lê a % de uso semanal no ecrã de uso e corre `python3 -m agent.ops.quota_reserve --usage-pct <X> --source routine`. Exit 5 = reserva tocada: não faças trabalho discricionário (Westworld, dev, estudos) até ao reset; as rotinas live continuam.
```

## 6. Westworld key day (the relay order; the hist-sim drain prompt)

```
Dia-chave <rid> (D-156): 1) acorda QNT e MAC ao mesmo tempo, cada um escreve keyday/answers/<rid>/<ROLE>.r0.json às cegas; 2) `python3 scripts/historical_sim/keyday.py reveal <rid>`; 3) `python3 scripts/historical_sim/keyday_tournament.py sync <rid>` e depois `... next <rid>` em ciclo, acordando ADV/QNT/MAC/JUI/RSK/EXE conforme o output, até DONE em todas as séries; 4) `... assemble <rid> --out keyday/answers/<rid>/answer.json` e corre o comando `keyday answer` que ele imprime. Se a quota estiver em pausa, o gate já liberta o dia sem o segurar.
```
