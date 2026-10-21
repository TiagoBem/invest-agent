# Implementation roadmap and plan (M0–M7; updated 2026-10-20 ~15:30 Lisbon)

This file is both the roadmap (milestones, gates) and the dependency-aware implementation plan requested in t9u (merged here instead of a separate `IMPLEMENTATION_PLAN.md`; DECISION_LOG D-014). Capability status: `CAPABILITY_MATRIX.md`.

Supersedes and merges the earlier `ROADMAP_MULTI_ASSET.md` (renamed with `git mv`; history kept). The numbering changed with Tiago's t7u directive; the mapping is in `DECISION_LOG.md` (D-007).

Ordering principle: correctness and legality first, then evaluation, then coverage. Every gate needs a measurable criterion **and** a passing full suite. The pilot repo stays untouched until 26 Oct, and any pilot change needs approval.

| # | Milestone | Gate (measurable acceptance) | Status |
|---|---|---|---|
| M0 | Foundation and consolidation: multi-asset core, licence contracts, PIT store, Treasury/ECB adapters, forecast/2, metrics, backtest v0, sanitised publication | Full suite green. FRED never fetched (test). Leakage raises. local `main` vs `publish/main` diff = excluded files only | **Done** (re-verified 19 Oct 23:3x; see `PROJECT_STATUS.md`) |
| M1 | Agent research layer, vertical slice: versioned role contracts, claim types, deterministic tools, five agents, sequential orchestration, validation, abstention, providers (null/replay/host-session/OpenAI-compatible-disabled), source-linked report, forecast gate | Malformed output rejected; hidden conflict rejected; leakage raises; failed or timed-out LLM call → abstention; replay reproduces the core hash; **one real run end to end** | **Slice done**: `RUN-20261019-host` (AAPL), `RES:AAPL:agent_research:v1`, `FCA:AAPL:agent_research:v1`. Not done: more roles (macro, technical), parallel/independent runs, prompt-version evaluation |
| M2 | Forecast lifecycle and learning loop: maturity, scoring vs pre-registered baseline, error diagnosis, temporal-filtered memory | Synthetic forecasts scored and hand-checked; missing outcome recorded, never dropped; memory never returns records available after the cutoff (test) | **Started** (see `CONTINUOUS_LEARNING.md` for exactly what exists). No real forecast is scorable yet (blocked by M3) |
| M3 | Price provenance: `user_supplied` quotes or an approved source; cross-check policy; Yahoo decision memo | Disagreement > 1% flagged (test); report shows cross-check status from a real second source | Not started; **blocked on Tiago** (price source decision) |
| M4 | SEC facts as `Observation`s through the PIT store; ESEF exploratory adapter (one PT/EU issuer) | AAPL core hash identical through the PIT path; ESEF ≥ 2 FYs with provenance, or a documented failure | Not started (was "M1" in the old roadmap) |
| M5 | Backtest v1: block bootstrap, cash accrual from T-bills, multi-currency via ECB, same-data benchmark | Synthetic known answers; FX conversion hand-checked | Not started |
| M6 | Controlled version comparison, including agent prompt/spec versions vs the deterministic baseline | Pre-registered rule; report with CIs; no automatic switch (test) | Not started |
| M7 | Coverage and optional external LLM provider: crypto (after reading exchange terms), other classes; enabling `OpenAICompatibleProvider` | Contract `terms_status=read`; provider only with Tiago-approved key, flag and spend cap (test exists for the refusal path) | Not started; **needs Tiago** (cost/quota decision) |

## External dependencies and blockers
- **Prices:** no validated, redistributable free source for equities, ETFs or indices (Yahoo unvalidated; Stooq bot-blocked; Nasdaq timeout; Alpha Vantage and FMP need sign-up).
- **Agents and prices:** Yahoo's AI-use terms are unverified, so price evidence is excluded from agent packets unless Tiago records an override (`--allow-ai-use yahoo_chart=REASON`).
- **Bonds and commodities:** no free legal price data identified.
- **FRED:** history clean-up awaits Tiago (ADR-0001); the pilot remediation proposal is unchanged.
- **LLM automation:** no provider key; host-session mode needs an interactive Grok Bot session (see `AGENT_ARCHITECTURE.md` § Existing Grok Bot access).

## Implementation plan (t9u, dependency-aware)
Work packages (WP) in dependency order. **∥** = can run in parallel with the other ∥ items of the same wave once its dependencies are met.

| Wave | WP | Depends on | Parallel | Capabilities |
|---|---|---|---|---|
| 1 | WP1 Learning-loop core: outcomes (observed/missing/ambiguous), maturity, scoring incl. interval/pinball/CRPS, diagnosis records, learning registry | M2 lifecycle | ∥ | F3–F6, M1 |
| 1 | WP2 Backtest correctness: block bootstrap, accounting invariants, execution-timing tests, benchmark constructor, cost/turnover checks | backtest v0 | ∥ | B2, B4–B6, M2 |
| 1 | WP3 Gate citable + memory into packets | M1 slice, WP1 memory | ∥ | F2, O1 |
| 2 | WP4 Experiments for forecast methods (chronological OOS, pre-registration), incumbent comparison, promotion gate, active-config + rollback records, degradation monitor | WP1 | ∥ | F7–F10 |
| 2 | WP5 Portfolio research: exposures, constraints, sizing research (no orders) | WP2 | ∥ | P1–P4 |
| 2 | WP6 Screening/ranking on SEC fundamentals + macro snapshot (Treasury curve, ECB FX) | D1, D2 | ∥ | A1, A2, A5, A6 |
| 3 | WP7 New agent roles + parallel DAG orchestration | WP6 | — | R6–R12, L3 |
| 4 | WP8 Daily intelligence report: deterministic pipeline + host-session queue, run manifest, health check, recovery | WP6, WP7 | — | I1, I2, O5–O7 |
| any | WP9 Source-terms investigation (read-only) | — | ∥ | D3–D5 |
| blocked | Real prices, news, unattended runs, paid LLM, scheduling | owner decisions | — | D3, D4, L4, L5, O4, B9, F11 |
