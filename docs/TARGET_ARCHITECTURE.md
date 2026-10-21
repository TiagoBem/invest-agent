# Target architecture (t9u, 20 Oct 2026)

Research and decision-support only: **no orders, no broker connections, no real money**. The owner (Tiago) makes every decision. Status of each part: `CAPABILITY_MATRIX.md`. Build order: `IMPLEMENTATION_ROADMAP.md`.

```
 ┌─────────────── Sources (licence contracts gate every call) ───────────────┐
 │ SEC EDGAR · US Treasury · ECB · [prices: blocked] · [news: blocked] · …    │
 └───────────┬───────────────────────────────────────────────────────────────┘
             ▼
 1 Ingestion → snapshots (content hash, manifest chain) → quality checks
 2 Normalisation → Instrument / Observation (units, currency, observed vs estimate)
 3 Point-in-time store (available_at; LeakageError) ── every consumer reads via view(cutoff)
             ▼
 4 Deterministic analytics: fundamentals, valuation (DCF / reverse DCF / sensitivity), rates curve,
   FX, screening, ranking, scenarios, portfolio exposure + constraints (research only), backtests
             ▼
 5 Agent layer: role contracts (versioned) → evidence packets (licence + PIT) → providers
   (null / replay / host-session / external, disabled) → validation → abstention
   Roles: fundamental, quant, macro, technical*, geopolitical*, news-verification*, portfolio,
   red team, risk, forecast auditor, coordinator, executive synthesis   (*blocked by data)
   Orchestration: DAG; independent roles in parallel; dependencies + evidence overlap recorded
             ▼
 6 Forecast + learning loop: register before outcome (cutoff, versions, sources, assumptions)
   → maturity rule → outcome record (observed / missing / ambiguous) → scores vs baselines
   → error diagnosis → memory (PIT-filtered) → chronological OOS experiments (pre-registered)
   → incumbent vs candidate comparison → promotion gate (predefined) → active-config records
   → degradation monitor → rollback by a new record (never by rewriting)
             ▼
 7 Outputs: daily intelligence report (ranked items, theses, valuation ranges, scenarios,
   catalysts, risks, counterarguments, horizon, invalidation evidence, "not actionable"),
   run manifests, health checks, audit trails, sanitised publication
```

## Invariants (enforced in code, tested)
1. Licence: a source enters storage, agents or publication only if its contract allows it; FRED never.
2. Time: nothing published after a run's cutoff can reach a computation or a packet.
3. Numbers: agents never write digits; values come from cited deterministic outputs.
4. Append-only: forecasts, outcomes, evaluations, promotions and rollbacks are new hash-chained records.
5. Abstention over invention: missing data, licence exclusions or provider failure produce explicit abstentions / "not actionable".
6. No automatic adoption: a promotion is recorded only if predefined criteria pass, and activation of anything that changes behaviour in production runs is an owner decision.
7. Reproducibility: every report has a core hash reproducible offline (replay fixtures).

## Module map (target → package)
| Layer | Package |
|---|---|
| Sources, contracts, snapshots | `agent/sources.py`, `agent/adapters/`, `agent/core/contracts.py`, `agent/snapshots.py` |
| Model, PIT, validation | `agent/core/` |
| Fundamentals, valuation | `agent/facts.py`, `agent/metrics.py`, `agent/valuation.py`, `agent/pipeline.py` |
| Screening, ranking, macro snapshot | `agent/analytics/` |
| Portfolio research | `agent/portfolio/` |
| Backtesting | `agent/backtest/` |
| Agents | `agent/agents/` |
| Learning loop | `agent/learning/` (+ `agent/evaluation/`) |
| Daily report, health, recovery | `agent/daily/` |
| Registries | `agent/registry.py`, `registry/`, `experiments/`, `learning/` |
