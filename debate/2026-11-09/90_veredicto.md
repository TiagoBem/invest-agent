# Decisão do dia — 2026-11-09 (DAC completo, 3 rondas)

Pacote congelado: `00_pacote.json` sha256 `ded48ebe34d053f9542463348d67e3445942f5747ba038a219a8522b030372fb` (bundle `a8b9a6f7681ee7f51ed2b4df992eed4f5d3fea216c98d8c0c1393ce63526afee`, cutoff 2026-11-09T09:10:21+00:00).

**Aposta:** UUP long intradiário (sleeve único QNT+MAC). p pré 0.54 (MAC) → pós 0.5108 (taxa-base PIT de `24_base_rate_intraday.json`). M0: confiança desceu, dimensiona pela pós; sem anti-escalada.

**RSK:** `RSK qty 6 stop 29.04 max_loss_usd 0.63 daily_loss_used_usd 0.63` — peso 0.00179, tier mínimo (direção à taxa-base, D-144), meio-Kelly encolhido permite 64.19 USD de risco; usado 0.63 USD.

**Porquê:** payroll forte (surpresa z +0.985) e Polymarket Fed dez. hike25 0.757 dão contexto, mas nenhum canal com BSS>0 prevê a direção do USD num dia; por isso p = taxa-base. QNT retirou o IEF long depois de o ADV mostrar a base recente 0.3896 (n=77).

**Dissidência:** ADV mantém em aberto: erro-padrão da base 0.042 (aposta de protocolo, não skill), ECB 0.849 vs Fed 0.757, posicionamento curto em EUR (CFTC) = risco de squeeze.

**Execução:** EXE 15:00 Lisboa (open+30), dry-run → submit; saltar se cotação >15 min ou gap ≥1×ATR20 contra.
