# Agent roles (specs v1.0.0, prompt p1)

Source of truth: `agent/agents/specs/<role>.json` (scope, allowed tools, evidence kinds, required evidence, prohibited behaviour, abstention conditions, metrics, prompt). This page summarises them; on any disagreement the JSON wins. Order of execution: FA → RED → RSK → AUD → COO; each later role sees earlier outputs.

| Role (prefix) | Scope | Tools | Required evidence (else system abstention, no LLM call) | Metrics (defined in spec; none measured over time yet) |
|---|---|---|---|---|
| Fundamental Analyst (FAN) | Latest-FY economics from SEC filings: scale, margins, cash, growth, share count | fundamentals, balance_sheet, data_quality | `T:fundamentals:revenue:…`, `E:filing:latest_10k` | claims_accepted_ratio, abstention_rate, uncited_claim_rejections |
| Red Team (RED) | Challenge assumptions and sensitivity; what would make the case wrong | fundamentals, dcf, dcf_sensitivity, data_quality, market_price* | `T:dcf:base:per_share` | contradictions_raised, contradictions_upheld_by_coordinator |
| Risk Manager (RSK) | Model, data, rate and provenance risk; invalidation conditions | dcf, dcf_sensitivity, data_quality, market_price*, balance_sheet, risk_free | `T:dcf:base:per_share`, `T:risk_free` | risks_flagged, risks_later_materialised (not measurable yet) |
| Forecast Auditor (AUD) | Is a proposed forecast fully defined and scorable? Cannot override the deterministic gate | market_price*, data_quality | none (gate result is in the packet) | forecasts_registered, forecasts_abstained, later_unscorable_rate |
| Coordinator (COO) | Synthesis; surface every conflict; research next steps only | all | none | conflicts_surfaced_ratio (must be 1.0), conclusion_confidence_calibration (needs scored history) |

Prohibited for every role: digits in statements (quantities only via `value_refs`); outside knowledge presented as fact; trade instructions, price targets, position sizes or guarantees; citing items not in the packet or excluded; hiding disagreement (use `contradicts`). `recommendation` claims are coordinator-only.

\* market_price outputs come from Yahoo and are excluded from packets by the licence gate unless Tiago records an override.

## Daily roles (specs 1.0.0, p1, added 20 Oct)
| Role | Prefix | Needs | Today |
|---|---|---|---|
| macro_analyst | MAC | `T:rates:obs:` | runs (ECB outputs excluded by licence) |
| quant_analyst | QNT | `T:rank:` | runs |
| technical_analyst | TEC | `T:price:validated:` | runs when the bundle has an IEX close; otherwise system abstention |
| geopolitical_analyst | GEO | `E:news:` | runs when the bundle has `E:news:`; otherwise system abstention |
| news_verifier | NWV | `E:news:` | runs when the bundle has `E:news:`; otherwise system abstention |
| portfolio_analyst | PRT | `E:portfolio:holdings` | runs when the paper book is in the bundle; otherwise system abstention |
| challenger | CHL | after macro + quant | runs; must challenge |
| risk_officer | RKO | after macro + quant | runs |
| forecast_auditor | AUD (shared) | after risk_officer; per-proposal decisions | runs; may veto, not force |
| executive_synthesis | EXS | after all; may recommend *research actions* only; must surface every conflict | runs |

DAG layers: [macro, quant, technical, geopolitical, news, portfolio] → [challenger, risk_officer] → [forecast_auditor] → [executive_synthesis].

## Separate bots (since 26 Oct, D-106)
The roles above run *inside* one report on one shared packet. On top of them, a team of separate Grok Bot teammates (ORQ, ADV, RSK, QNT, MAC, JUI, EXE) debates the decisions that come out of the report: `TEAM_ADVERSARIAL_DEBATE.md`. Bot prefixes refer to bots; the prefixes above refer to the JSON specs.

## Abstention reasons
provider_unavailable, provider_timeout, insufficient_evidence, required_evidence_missing, licence_excluded_evidence, out_of_scope, invalid_output_after_retry.

## Versioning
Changing a prompt or rule bumps `prompt_version` or `spec_version`; both are recorded in every request, run and registry record (`agent_specs`). Old versions are not edited in place once a run has used them (git history is the archive).
