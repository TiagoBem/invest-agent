# Project status (2026-10-19, Europe/Lisbon)

## Audit summary
| Repo | Role | State | Assessment |
|---|---|---|---|
| `/workspace/invest-research` (pilot) | 7-day unattended data-collection pilot (SEC/FRED/ECB → hash-chained ledger); routine 07:30 Lisbon, 20–26 Oct | HEAD `4223a50`, 5 commits, 40 tracked files, clean tree, no remote. **Inspected read-only; untouched** | Fit for its narrow purpose. **Stores FRED snapshots, which the FRED terms forbid.** Remediation is proposed for after 26 Oct (`docs/proposals/PILOT_FRED_REMEDIATION.md`) |
| `/workspace/invest-agent` (this) | Product development | 25+ commits, no remote, own venv. Python stdlib only | m0.1: SEC company pipeline (AAPL example). m0.2: multi-asset core, licence controls, Treasury/ECB adapters, forecast/2, evaluation metrics, backtest v0. 88 tests passing |

Weaknesses found in the m0.1 code:
- It stored FRED and Yahoo data without any licence gate. Fixed: the licence controls are enforced in code.
- The risk-free source was FRED. Fixed: Treasury.
- There was no time model beyond `filed ≤ as_of`. Fixed: `Observation` + PIT store; SEC facts are not yet migrated.
- There was no evaluation or backtesting. Fixed: v0 on synthetic data.
- Real-data artifacts sit in the same git history as code. Handled: a sanitised export for publication.

## Status per asset class
| Class | Data (licence-cleared) | Model | Adapter | Evaluation-ready? |
|---|---|---|---|---|
| Equity, US | Fundamentals ✅ (SEC); prices ❌ (Yahoo unvalidated) | ✅ | SEC ✅, Yahoo (flagged) | No (prices) |
| Equity, EU | ESEF terms ✅, mapping untested | ✅ | — | No |
| ETF | ❌ | ✅ | — | No |
| Index | ❌ | ✅ | — | No |
| Govt bond | Rates ✅ (Treasury par curve); prices ❌ | ✅ (instrument + rate series) | Treasury ✅ | Rates only |
| Corp bond | ❌ | ✅ | — | No |
| FX | ✅ ECB reference rates (information-only) | ✅ | ECB ✅ | Partly (daily reference, EUR base) |
| Commodity | ❌ | ✅ | — | No |
| Crypto | ❓ (Kraken terms not read) | ✅ | — | No |
| Cash | ✅ T-bill points as proxy rate | ✅ | Treasury ✅ | Not wired |

## Done this session (m0.2.0)
- Commits `d88257a` through `7c79090` and later. See `git log`.
- Licence controls are enforced, and FRED is replaced (ADR-0001).
- Publication tooling (`scripts/build_publication.py`) and `PUBLISH_PLAN.md`.

## Open decisions for Tiago
1. **FRED history:** for invest-agent, ADR-0001 options A/B/C. For the pilot, the proposal (1a/2a/3b recommended).
2. **GitHub:** create `TiagoBem/invest-agent` (private recommended), authorise a push method, and approve publishing the sanitised orphan commit. Choose a code licence.
3. **Prices:** supply quotes manually (M2), or accept a sign-up-based free API (Alpha Vantage/FMP). The second breaks the "no sign-ups" rule unless he approves it.
4. **Crypto:** whether to read the Kraken terms and add an adapter if they permit storage.
5. **Review of the AAPL draft assumptions** (still `v1`, unreviewed).

## Next milestone
**M1** (`docs/ROADMAP_MULTI_ASSET.md`): SEC facts as `Observation`s through the PIT store, with the AAPL core hash unchanged, plus an ESEF exploratory adapter for one EU issuer.
