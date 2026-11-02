# Veredicto (ORQ): DAC 2026-10-28 r1 (redo D-111) — sem apostas táticas

- **As-of:** 2026-10-28 ~10:35 Europe/Lisbon
- **Pacote:** `00_pacote.json` (sha256 `8c341a26d067857ad81ec58566b53c0759471d6789c7792292ec3aa073af1afb`, bundle `ed165bd620bed02a6309b0caa21fcf598b7e39a53bd251f3ad53d3ecea71899c`, cutoff 10:25:38 Lisbon)
- **Modo:** sem tese pontuável → **não Completo**; sem `orders_intent.json` tático
- **Contexto:** r0 da manhã (~09:42) arquivada em `archive_r0_am/` (abstenção por pacote vazio). r1 correu após wiring D-111 (PR #4).

## Decisão: **NENHUMA ordem tática hoje**

O EXE corre apenas núcleo / recompras e saídas por regra do protocolo 002. Nenhuma ordem nova nasce deste debate.

## Gate

| Condição | Estado |
|---|---|
| ≥1 tese tática com forecast pontuável | **Não** — QNT e MAC absteveeram-se outra vez |
| JUI pontuabilidade | ✔ ambos `accepted none` |
| ADV / RSK | **Não aplicável** — 0 teses (ronda dispensada) |
| `orders_intent` | **Não emitido** |
| Preço / notícias / holdings no pacote | **Presentes** (27 IEX + SIP 27/27 pass; Benzinga 30 meta; 28 holdings; BLS+FOMC+ECB calendar). GDELT ainda em `gaps`. |

## Ronda r1 (bots reais)

| Bot | Ficheiro | Decisão | Hash sha256 |
|---|---|---|---|
| QNT | `10_tese_QNT_none.md` | Sem tese | `92ebcf7dd568335b1692ac6971b8727f579410996e061a174e544b12b35ab886` |
| MAC | `10_tese_MAC_sem_tese.md` | Sem tese | `95537405610f8f7d4dc093db98435bf771a2061aba32abd0508abd4e8333a5c3` |
| JUI | `22_pontuavel_JUI_none.md` | accepted none | `a52901f282688d90c5d6f05a4fa81730a604d6e5ce81a3e7c012d3654bc5b1a6` |
| JUI | `22_pontuavel_JUI_sem_tese.md` | accepted none | `40149e0671e4e5bf661e5f138a095e92dc24f77f577dc6063093362198764507` |

### Motivos (honestos, pós-wiring)

1. **QNT:** 27 fechos IEX = **1 print/símbolo** — sem série para momentum / 2.º canal; Benzinga só metadados sem direção; FOMC no calendário sem sinal quant.
2. **MAC:** FOMC hoje 18:00 Lisboa no pacote, mas **sem yields / FX / texto de política / odds**; atravessar o anúncio com buy+stop seria calendário sem mecanismo. Holdings e DECK/FICO vs custo descrevem estado, não catalisador de hoje (`earnings_8k` vazio na janela).

Conclusão ORQ: o wiring D-111 **desbloqueou o input**; a abstenção r1 é **qualidade de evidência**, não falha de protocolo. Próximos gaps úteis (não táticas de hoje): série multi-dia IEX no pacote; Treasury/ECB FX no freeze; GDELT estável; collector 8-K fresco.

## Previsões

Nenhuma previsão tática nova. FC da manhã (se ainda no learning loop do report r0) não são ordens.

## O que o EXE deve fazer às ~14:00

1. Ciclo paper 002: núcleo/recompras (+ saídas por regra), **sem** `orders_intent.json` tático.
2. Não inventar apostas.
3. Reportar fills / rejeições.

## Aprendizagem do dia (sistema)

| Run | Pacote | Resultado |
|---|---|---|
| r0 AM | sem preço/news/holdings | dual abstain (correct) |
| r1 | D-111 wired | dual abstain (correct; missing transmission / multi-print) |
