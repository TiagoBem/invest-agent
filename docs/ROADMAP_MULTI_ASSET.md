# Multi-asset roadmap (from 19 Oct 2026)

Ordering principle (from the brief): correctness and legality first, then evaluation infrastructure, then coverage. Each milestone needs a measurable acceptance criterion **and** a passing full test suite. The pilot repo is untouched until 26 Oct, and any pilot change after that needs approval.

| # | Milestone | Depends on | Acceptance criteria (measurable) | Status |
|---|---|---|---|---|
| M0 | Core model, licence-enforced contracts, PIT store, Treasury/ECB adapters, forecast/2, metrics, backtest v0 | — | The relevant tests pass. FRED never fetched (test). A leakage test raises | **Done 19 Oct** |
| M1 | Migrate SEC facts into `Observation`s (publication = filed date) and serve them through the PIT store; ESEF exploratory adapter | M0 | AAPL pipeline output identical (core hash) through the PIT path. ESEF: ≥ 2 fiscal years of revenue, net income, OCF and equity for one PT/EU issuer with provenance, **or** a documented failure | Not started |
| M2 | Price provenance: `user_supplied` price observations (value, time, source, screenshot hash) + cross-check policy; decision memo on Yahoo | Tiago (supplies quotes) | A disagreement > 1% between sources is flagged (test). The report shows the cross-check status from a real second source | Not started; **blocked on a validated price source** |
| M3 | Forecast evaluation runner: due forecasts → evaluation records; scoring per method; missing-outcome reasons | M2 | Fixture forecasts scored and hand-checked. The real placeholder stays unscored with a reason | Not started |
| M4 | Backtest v1: block bootstrap, cash-rate accrual from the Treasury bills curve, multi-currency via ECB rates, a benchmark built from the same data | M0, M1 | Synthetic tests with known answers. FX conversion is checked by hand | Not started |
| M5 | Crypto: read the Kraken (or another exchange) data terms; adapter only if storage is permitted | Terms reading | Contract filled with `terms_status=read`. Adapter tests on a stored fixture | Not started |
| M6 | Controlled version comparison (baseline vs candidate on frozen cases) | M3 | Pre-registered rule. Report with CIs. No automatic switch (test) | Not started |
| M7 | Optional LLM research layer, gated by `allowed_ai_use` and evaluated against the deterministic baseline | M3, M6 | Only sources with `allowed_ai_use=True` are passed (test). The rubric is pre-registered | Not started; needs a cost/quota decision |

## External dependencies and blockers
- **Prices:** there is no validated, redistributable free source for equities, ETFs or indices (Yahoo unvalidated, Stooq bot-blocked, Nasdaq timeout; Alpha Vantage and FMP need sign-up).
- **Bonds and commodities:** no free legal price data identified.
- **FRED:** history cleanup needs Tiago's decision (ADR-0001).
- **GitHub:** auth and repo creation are with Tiago (`PUBLISH_PLAN.md`).
