# Project master plan: "Crystal Ball" investment agent

**This document holds the vision.** Reality lives in `CURRENT_STATE.md`, experiments in `EXPERIMENT_LEDGER.md`, decisions in `DECISION_LOG.md`, and continuity in `NEXT_AGENT_HANDOFF.md`. It is the ideal target: nothing here is a claim of what works. Provenance tags: **[chat]** = recovered from Tiago's ChatGPT chats "AI Wealth Management 1–3" (`README.md` § Sources). **[handoff]** = `cursor_investment_agent_handoff.zip` (19 Oct). **[repo]** = verified in this repository. **[inference]** = proposal by the agent, not yet agreed. Written 21 Oct 2026.

**Gap analysis and growth math:** `MONEY_MACHINE_GAP_ANALYSIS.md` (21 Oct) — capabilities vs gaps, Kelly/Sharpe/drawdown math, 35 ranked hypotheses, acceptance ladder for real money.

## 1. Vision
- **The "Crystal Ball" / "money machine"** [chat]. Tiago wants an AI wealth manager that does three things: it analyses every asset class globally, it tells him what to buy and sell and why, and it gets measurably better every day ("bola de neve": its errors improve the model, and the model improves Tiago's own analysis, which improves his feedback, and so on). His words include "100 % accuracy", "a acertar todas as tips", "money hack", "máquina de imprimir dinheiro", and "não sejas conservador … custe o que custar".
- **How we keep the ambition without fooling ourselves** [inference, agreed in practice by D-042/D-051 etc.]. The ambition is the *direction*: maximise risk-adjusted, after-cost, out-of-sample edge and calibrated foresight across all markets. 100 % accuracy is not reachable in competitive markets. The measurable proxy for "Crystal Ball" is therefore **calibrated probabilistic forecasts that beat strong baselines prospectively, plus decisions whose realised edge survives costs and multiple testing.** The system must also say "I don't know / WAIT" when it has no edge. That is part of the crystal ball, not a failure of it.
- **The second purpose: teaching Tiago** [chat]. Every report explains the *why* in pt-PT: evidence grades, what would change the view, and what was learned from past errors.
- **Scope of action** [chat, handoff]. Paper / test account first (XTB demo was mentioned), then possibly a small real amount (€100–1000) **only** after the approval gates in §11. No real trades without Tiago.

## 2. Measurable goals
| Level | Goal | Measure | Status |
|---|---|---|---|
| **Aspirational** | "Crystal Ball": decisive, correct calls across all asset classes; money compounds | Prospective, after-cost portfolio return above a passive global benchmark, with Sharpe/DSR significant after all trials counted; calibrated forecasts (Brier/CRPS skill > 0 vs climatology) on every class; drawdown within the limits Tiago sets | not started |
| **Intermediate** | One validated edge, plus a daily report Tiago trusts | ≥ 1 hypothesis passing the dev gates **and** the one-shot holdout **and** ≥ 3 months of prospective paper forecasts with positive skill vs baselines. Daily report on time ≥ 95 % of days, 0 invented numbers (validator), every claim cited | dev passes: 14 `supported_in_development`. Holdout: F2 one-shot (in progress 21 Oct, see CURRENT_STATE). Prospective: forecasts maturing 19/20 Nov |
| **Demonstrated** (today) | Honest research machine | Pre-registration, trial counting, locked holdout, PIT views, licence gates, hash-chained registries, reproducible replays, 300+ unit tests | yes, see CURRENT_STATE |

Learning goal ("bola de neve"): forecast skill and calibration improve **between model versions**, measured on matured prospective forecasts only. Promotion goes through the gate in F9; regressions are monitored and rolled back (F10). Status: blocked until outcomes mature (F11).

## 3. Universe and priorities
- **Target universe** [chat]: global equities (single stocks, ETFs, indices), sovereign bonds/rates, FX, commodities, crypto, and "other assets".
- **Current priority** [repo]: rates (US Treasury), FX (ECB/BIS), US equities via SEC fundamentals (revenue/EPS forecasting F1/F2), and factor portfolios (JKP). These are the classes with legally usable free data.
- **Blocked by data**: single-stock prices and corporate actions (D3/B9), commodity futures curves, crypto venue data, options. Tiago chose a global market, a mix of fundamental + technical + macro analysis, continuous monitoring with a daily report, a €0–20/month data budget, and free-first sources [chat].

## 4. Ideal architecture [handoff + repo `TARGET_ARCHITECTURE.md`, `AGENT_ARCHITECTURE.md`]
Pipeline: licensed ingestion → content-hashed snapshots → normalised observations with availability times → point-in-time views → deterministic analytics (valuation, factors, macro, technical) → **specialist LLM roles** → challenger/red team → risk officer → deterministic forecast gate → immutable forecast registry → maturity and scoring → error diagnosis → pre-registered experiments → promotion gate → active config → daily report (pt-PT, Telegram/ntfy delivery [chat]).
- **Specialist team**: fundamental, quant, technical, macro, geopolitical, news verification, portfolio, risk, executive committee [chat, handoff]. Roles never write numbers. Values come from tool outputs (D-004).
- **Invariants** (TARGET_ARCHITECTURE): PIT everywhere; licence gates on raw *and* derived values; record before outcome; append-only hash chains; abstention is a valid output; human approval for money and external actions.

## 5. Continuous learning without weight updates [chat: Tiago asked this explicitly; handoff; repo `CONTINUOUS_LEARNING.md`]
LLM weights never change. Learning happens in the **system state**, through five mechanisms:
1. Versioned prompts and specs.
2. A memory of matured forecasts, with error diagnoses linked to their causes.
3. Pre-registered experiments that propose new rules or features.
4. A promotion gate (beat the incumbent and simple baselines on held-out matured outcomes).
5. Rollback on degradation.

The "bola de neve" loop = forecasts → outcomes → diagnoses → hypotheses → experiments → promotion. Tiago's feedback enters as labelled human judgements, never as silent edits. Later options [inference]: retrieval over past cases (case-based reasoning) and a bandit over role weights. Both go through the same gate.

## 6. Data and sources
Summary: `DATA_SOURCES_AND_LICENSES.md` (approved / restricted / blocked / investigated / future); detail in `DATA_SOURCES.md`. Principles: free first; pay only when a measured bottleneck justifies it (§10); every source needs a reviewed contract before integration; metadata-only for news (GDELT, RSS); FRED excluded; Tiingo not to be used; AV for technical tests only.

## 7. Competitive and scientific references
For each reference: ideas we can use / its limits / how we test the adaptation here. Repo coverage is in brackets.
| Reference | Usable ideas | Limits | How we test the adaptation |
|---|---|---|---|
| **Qlib** (Microsoft) | Alpha-factor pipelines, a point-in-time data layer, rolling retraining, model zoo | China-equity-centric datasets; heavy infra; its PIT layer assumes your data have vintages | Port one Alpha158-style factor set onto JKP/SEC data as a pre-registered hypothesis family; compare vs our OLS/SRWD forecasts under the same gates |
| **FinRL** | RL environments for allocation; ensemble agents | Notorious backtest overfitting; reward shaping; no PIT data | Only as a challenger allocator in the paper portfolio, with trials counted, DSR/PBO, and a walk-forward holdout; abandon if PBO > 0.5 |
| **zipline-reloaded** | Event-driven simulator conventions, calendars, slippage models | Needs a price bundle (blocked D3) | Cross-check our simulator (B1) on a synthetic and an ECB/Treasury series: identical P&L within 1e-9 |
| **vectorbt** | Fast vectorised parameter sweeps | Makes over-searching easy | Use only inside the hypothesis factory so every sweep point is a counted trial |
| **OpenBB** | Unified data access, terminal-style reports | Each provider's licence still applies | Use as a reference for the report layout; no data path unless the provider is approved |
| **TradingAgents** (multi-agent LLM trading) | Role debate (bull/bear), risk team, trader | Short, in-sample evaluations; LLM look-ahead (model knows the future) | Our role DAG already has challenger + risk. Test: prospective-only forecasts, with abstention rate and Brier vs the deterministic baseline |
| **FinGPT** | Finance-tuned LLMs, sentiment from news | Requires fine-tuning (no weight updates here); news licences | Only via licensed metadata; sentiment as a pre-registered feature (H-GD1 is blocked until a taxonomy exists) |
| **Harvey–Liu–Zhu (factor zoo)** | t > 3 hurdle; multiple-testing haircuts | Hurdle depends on the assumed number of trials | Already enforced: RW/Holm + DSR with all trials counted (B7, B15); keep the trial count honest |
| **Bailey–López de Prado: DSR, PBO** | Deflated Sharpe; probability of backtest overfitting (CSCV) | Needs the full trial set and dependence assumptions | DSR implemented (B7). **PBO/CSCV not yet implemented**: next methodological item, test on batch-1 trials |
| **Gu–Kelly–Xiu (ML in asset pricing)** | Nonlinear models (trees, NNs) on large characteristic sets beat linear | Needs CRSP-scale data; gains concentrate in small/illiquid stocks | When validated prices exist, pre-register a GBM vs linear comparison on SEC fundamentals with size-filtered universes |
| **Jensen–Kelly–Pedersen (replication)** | Most factors replicate; global factor data (CC BY-NC) | Paper-portfolio returns, no costs | In use: J1/S2 batches; quality/value ex-US did not replicate post-2005 here (D-052) |
| **Lopez-Lira (LLMs and returns)** | LLM headline scoring predicts short-horizon returns | Look-ahead risk from the training cutoff; effects decay; full text needed (we have metadata only) | Only prospective tests after the model's training cutoff; blocked by the no-full-text rule unless licensed text is approved |
Also studied [chat, handoff]: DaviddTech videos and the repo `DaviddTech/ai-trading-agent`, oclareza.com, FinRobot, LEAN, Danelfin. Lesson: impressive demos, but no counted trials or prospective records (`research-notes`).

## 8. Evaluation protocols [repo `FORECAST_EVALUATION.md`, `HYPOTHESIS_FACTORY.md`]
- Pre-register plan and specs (commit before results).
- Count every trial.
- Development window, then a **locked 24-month holdout (2024-10..2026-09), opened once**.
- Walk-forward and purged k-fold CV with an embargo.
- Costs at base and 2× stress.
- Gates: RW p < 0.05, DSR ≥ 0.95, Holm where relevant, CI90 lower bound > 0, stress > 0.
- Placebo and falsification tests.
- Forecasts: Brier/CRPS/interval score vs naive baselines; maturity by a predefined rule; abstentions recorded.
- Prospective paper record before any real money.

## 9. Operational autonomy
- **Now** [repo]: daily routine 07:30 Lisbon (test week 21–27 Oct); host-session LLM; resume/idempotency; health checks; append-only manifests.
- **Target**: unattended daily run with self-diagnosis, an automatic issue log, weekly learning review, monthly model-version proposals, and Tiago approving promotions with one click [inference].
- Agents may run research autonomously. They may **not** spend, send, publish, trade, or delete without approval.

## 10. Infrastructure and costs
- **Now**: €0 data, the Cursor/Grok host session, one persistent box. The data budget Tiago set is €0–20/month [chat].
- **Pay only when** (all of these): a measured bottleneck blocks a pre-registered, high-value test (e.g. validated prices + corporate actions for equity backtests, D3/B9); the provider's terms allow storage, AI processing and keeping derived data (the EODHD questions); the cost fits the budget; and Tiago approves in writing.
- Home hardware or WhatsApp delivery was considered and deferred [chat]. A paid LLM API stays disabled until Tiago provides a key, a flag and a spend cap (D-010).

## 11. Security and human control
- Credentials only in approved secret storage.
- No secrets in docs.
- Publication via the sanitised build (`build_publication.py` + gitleaks) to private `TiagoBem/invest-agent` only. **Never** RayaBrand / Raya Culture.
- No push without approval.
- No real trades.
- No paid services, subscriptions or emails without approval.
- No destructive deletes without first showing location and content.
- Real-money gate [inference]: Tiago's written approval **after** the intermediate goal (§2), with a position cap, stop rules, and a kill switch.

## 12. Roadmap phases (detail: `IMPLEMENTATION_ROADMAP.md` M0–M7 + WP waves; summary: `ROADMAP.md`)
| Phase | Content | Depends on | Acceptance |
|---|---|---|---|
| **MVP** (done) | M0–M2: repo safety, agent framework, forecast lifecycle, daily report, hypothesis factory | — | Suite green; pilot + daily rehearsals OK; registries hash-chained |
| **First useful** (now → Dec 2026) | Daily test week passes; first matured prospective forecasts (19/20 Nov); F2 holdout result; report v2 wired after 27 Oct; SEC env in routine | test week, holdout protocol | ≥ 95 % on-time daily runs; matured forecasts scored vs baselines; ≥ 1 candidate passing holdout + placebo |
| **Robust** (2027 H1) | Validated price source (D3/B9) → equity and ETF backtests; PBO; portfolio + risk roles; paper portfolio at XTB demo / internal | price source licence + Tiago approval | 3+ months of prospective paper record with positive skill; drawdown inside limits; PBO < 0.5 on promoted strategies |
| **Ideal** | All asset classes, full specialist committee, continuous learning with automatic proposals, real-money option | the Robust phase + owner gate | Prospective after-cost edge significant with all trials counted; Tiago approves real money |

## 13. Success / failure / abandonment criteria
- **Success** (per strategy or model): passes the dev gates + the holdout + ≥ 3 months prospective with positive after-cost skill.
- **Failure**: rejected in dev or holdout. It is recorded and never re-tuned on the same data.
- **Abandon a line of research** when ≥ 2 independent pre-registered families on it fail, or a placebo matches the signal (e.g. COT: 0/21 and 0/17 → descriptive only).
- **Abandon or rethink the project's money goal** [inference] if, after 12 months of prospective forecasts, no model beats naive baselines on any class. The product then pivots to a learning/teaching and risk tool, which is still valuable to Tiago.

## 14. Future ideas (hypotheses, not plans)
- Case-based retrieval memory.
- Bandit weighting of roles.
- Conformal / shift-robust intervals (D-071).
- Earnings-call text, if licensed.
- Options-implied distributions.
- Crypto on-chain metrics.
- Nowcasting macro from release calendars.
- Regime detection gating strategies.
- Telegram interactive Q&A.
- A teaching mode with quizzes for Tiago.
- An XTB demo API bridge.

## Gaps that need Tiago's exports
The chats were recovered in full via public share links, but images and audio appear only as pointers or transcriptions. Missing: screenshots referenced in the chats (e.g. the routine/usage screenshots), any earlier chats before "AI Wealth Management 1", and the explicit numeric risk limits (max drawdown, position cap) for the real-money gate. These have never been stated.
