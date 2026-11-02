# Money-machine gap analysis (21 Oct 2026)

Tiago's goal, in his words, is a "crystal ball / money machine". This document turns that into something measurable. It lists what the system has, what is missing, the fastest *legal* way to close each gap, and the experiments ranked by how much they could change a decision. Evidence tags: **[repo]** = measured in this repo (path/commit given), **[lit]** = published literature, **[math]** = derivation below, **[est]** = estimate/judgement. Linked from `PROJECT_MASTER_PLAN.md`.

## 0. The honest target

**100% accuracy does not exist in liquid markets.** If a predictable pattern can be traded, trading it removes it. What does exist: small, noisy, decaying edges. They pay off only when you size them correctly, keep costs low, and stay out of the game the rest of the time. So "money machine" is translated into this objective:

> Maximise **out-of-sample, after-cost, risk-adjusted log growth** of capital, with a hard ruin constraint. The decision engine may answer **"wait / no position"**, and that is the default whenever the estimated edge is not distinguishable from zero.

Operational metrics, in order:
1. prospective (registered-before-outcome) after-cost Sharpe and log growth;
2. maximum drawdown and the probability of a 50% drawdown;
3. calibration of probabilities and intervals;
4. stability across regimes and regions;
5. turnover and capacity.

## 1. Growth math [math]

**Continuous-time core.** Take an excess return with mean μ and volatility σ, a risk-free rate r, and leverage (fraction) f. Expected log growth is

g(f) = r + f·μ − ½·f²·σ².

It is maximised at the **Kelly fraction** f\* = μ/σ², where g\* = r + ½·SR² (SR = μ/σ, annualised). At fraction c of Kelly (f = c·f\*), excess growth is (c − c²/2)·SR² and portfolio volatility is c·SR.
- Half-Kelly keeps **75% of the growth with 50% of the volatility**.
- **2× Kelly has zero growth**: you pay all the risk for nothing.

**Estimated edge is not true edge.** Suppose you size on an estimated Sharpe SR_hat while the true Sharpe is SR. You are then effectively at c = SR_hat/SR. Example with true SR 0.5 (growth 12.5%/yr at full Kelly):

| sized for SR_hat | effective c | excess log growth /yr |
|---|---|---|
| 0.5 (correct) | 1.0 | +12.5% |
| 0.7 | 1.4 | +10.5% |
| 1.0 (backtest optimism ×2) | 2.0 | **0.0%** |
| 1.5 | 3.0 | **−37.5%** (ruin path) |

Backtest Sharpes are routinely overstated by ×1.5–2. Our own studies show it: DSR, PBO 0.94 in the FT study. **Therefore: size at ≤ ½ Kelly on a shrunk, prospective SR, and on the lower confidence bound when it is uncertain.**

**Required Sharpe for a multiple M in T years.** This is the median outcome, excess over cash, continuous rebalancing, no costs: ln M / T = (c − c²/2)·SR².

| Target | Full Kelly SR needed | Half Kelly SR needed |
|---|---|---|
| 2× in 1 yr | 1.18 | 1.36 |
| 2× in 3 yrs | 0.68 | 0.78 |
| 2× in 5 yrs | 0.53 | 0.61 |
| 10× in 1 yr | 2.15 | 2.48 |
| 10× in 3 yrs | 1.24 | 1.43 |
| 10× in 5 yrs | 0.96 | 1.11 |

These are *medians*. log W_T ~ N((c − c²/2)·SR²·T, c²·SR²·T). Probability of reaching the target:

| true SR | ½K: 2× in 3y | ½K: 2× in 5y | ½K: 10× in 5y | full K: 2× in 3y | full K: 2× in 5y | full K: 10× in 5y |
|---|---|---|---|---|---|---|
| 0.3 | 1% | 6% | 0% | 14% | 24% | 0.1% |
| 0.5 | 17% | 34% | 0.1% | 36% | 48% | 7% |
| 0.7 | 41% | 61% | 4% | 51% | 63% | 25% |
| 1.0 | 69% | 86% | 35% | 68% | 79% | 54% |
| 1.5 | 92% | 98% | 87% | 85% | 93% | 84% |

For scale [lit]:
- a broad equity index has SR ≈ 0.3–0.5;
- the best documented diversified factor portfolios have about 0.6–1.0 gross, before decay;
- a prospective after-cost **SR > 1 sustained for years is rare even for professional funds**.

**10× in 5 years is therefore not a realistic plan target. 2× in 5 years at SR ≈ 0.6 with ½ Kelly is** an ambitious but sane target.

**Drawdowns.** At fraction c of Kelly (GBM), the probability of *ever* falling to a fraction x of the running peak is x^(2/c − 1):

| sizing | P(−20% from peak) | P(−50%) | P(−80%) |
|---|---|---|---|
| ¼ Kelly | 21% | 0.8% | ~0 |
| ½ Kelly | 51% | 12.5% | 0.8% |
| full Kelly | 80% | 50% | 20% |
| 2× Kelly | 100% | 100% | 100% |

Full Kelly means a coin-flip chance of a −50% drawdown. With fat tails and an uncertain edge it is worse. **Default sizing: ¼–½ Kelly with a hard −20% portfolio drawdown brake** (de-risk to cash and re-validate).

**Hit rate and payoff.** For a bet that wins b per unit with probability p and otherwise loses 1:
- f\* = p − (1−p)/b
- g = p·ln(1+f\*·b) + (1−p)·ln(1−f\*).

Examples:
- p = 0.55, b = 1: f\* = 10%, g = 0.5% per bet;
- p = 0.40, b = 2: f\* = 10%, g = 0.97% per bet.

**A low hit rate with a high payoff can beat a high hit rate.** Accuracy alone is the wrong objective. For symmetric ±1 bets, SR_ann ≈ (2p − 1)·√N for N independent bets per year:
- 52% on 252 independent daily bets → SR 0.63;
- 55% → SR 1.59.

Independence is the hard part: correlated bets give much less.

**Costs.** SR_net = (μ − turnover × cost)/σ. A strategy with gross SR 0.8 at 10% vol:

| turnover/yr | cost 5 bp | cost 30 bp |
|---|---|---|
| 1× | 0.80 | 0.77 |
| 4× | 0.78 | 0.68 |
| 12× | 0.74 | 0.44 |
| 50× | 0.55 | −0.70 |

[repo] FT red team: the ML factor-selection signal had gross IR ≈ 0.5, but turnover cut its break-even cost to ~60 bp, and after cost it failed (`reports/ft_redteam_2026-10-21.md`). **Low-turnover signals and banding are worth more than more clever forecasts.**

**Implications for design.**
1. Diversify across *independent* weak edges: combined SR ≈ SR·√(N/(1+(N−1)ρ)). Ten edges of SR 0.3 at ρ = 0.1 → SR ≈ 0.72.
2. Shrink every estimate.
3. Size on prospective evidence.
4. Default to cash or the market when the edge is unproven.

## 2. Capability gaps
> **Update 21 Oct ~18:00 (t18u, D-095..D-099):** the price gap is partly closed for free with IEX HIST (US stocks/ETFs 2016-12+, incl. delisted names; no dividends). This unblocked PX1 and PX2: 25 trials, plus 4 more in amendment A1. Only H-EV3M (buybacks) survived development and the red team; its holdout is sealed. Momentum, reversal, revenue surprise, insiders, NT filings, net issuance and trend timing failed.

> **Update 2 Nov late (D-141):** the lived hist-sim gains the free PIT channels that have 2005–2026 history (Treasury curve, ECB FX crosses, NY Fed EFFR and FOMC target, CFTC TFF) and the live fan-in and role-schema discipline, for new days only. This improves the operational experience the DAC roles receive; it is not a return signal, and every host day keeps `parametric_leakage_risk`. Still OUT for the lived window: Polymarket, X narrative, Time Machine pool, historical release calendars, SEC 8-K tags; GDELT corpus absent.
>
> **Update 2 Nov (D-134..D-140):** daily intelligence path hardened: X drops assembled from the MCP connector, GDELT and X with labelled stale fallbacks, BEA release calendar, Polymarket snapshotted before the slow sources, DAC fan-in closing real days. Still missing for the money goal: the Time Machine pool (G-22), routine wiring of the fan-in and X drop (G-23), a GDELT egress that is not rate-limited (G-21). None of these is a return signal; the conclusions below are unchanged.

Levels follow the `CURRENT_STATE.md` ladder. "IV" = expected information value for the money goal (H/M/L).

| Capability | What we have (evidence) | Missing | Blocker | Fastest legal path | IV | Acceptance metric |
|---|---|---|---|---|---|---|
| **Data: fundamentals/filings** | SEC companyfacts bulk (11,569 firms, vintage 21 Oct), submissions, full-index, 8-K EX-99.1 with acceptance time, Form 4 insider, NT filings — validated real data [repo] | text features at scale; PIT vintages before 2026 | none (free, public) | daily vintage snapshots (free); 8-K/10-K text via EDGAR (public domain) | H | PIT audit 0 violations; vintages hash-recorded |
| **Data: prices + corporate actions** | provider-neutral layer + EODHD adapter + total-return builder + survivorship map, technically tested; live demo contract OK (`reports/prices_demo_smoke_2026-10-21.json`) [repo] | licensed US history incl. delisted | **paid plan needs Tiago** (EODHD EOD All-World €19.99/mo, 1-month min, 30+ yrs, splits/divs, delisted) | approve 1 month → bulk-download → private storage only | **H (unblocks ~10 hypotheses)** | ≥ 95% event→symbol coverage; split-jump flags < 0.1% |
| **Data: macro/rates/FX** | Treasury, ECB, BIS, BLS, Eurostat, CFTC, EIA validated [repo]; FRED banned | auction results history, central-bank text | none | TreasuryDirect auction API (public), ECB/Fed RSS + speeches (metadata) | M | snapshot + licence gate pass |
| **Data: factors** | JKP 153 factors × 93 countries (CC BY-NC) [repo] | none for research | Ken French blocked (licence) | stay on JKP | L (now mined) | — |
| **Signals** | 127+ registered hypotheses; 14 supported-in-dev, 0 prospective [repo] | price-based event signals; text signals | prices | B4 pipeline + approval | H | pre-registered gates + red team |
| **Forecasting** | F2 revenue model **validated OOS** (rel MAE 0.657, 7/7 quarters); **2,830 prospective forecasts** registered 21 Oct (`studies/forecasts/f2_prospective.jsonl`) [repo]; DF-FX/1 calibrated, DF-RATES/1 fails (D-076) | link from forecast accuracy to *returns* | prices | F2 surprise → returns once prices exist (H-F2R) | H | prospective MAE ratio vs seasonal RW < 1 with CI upper bound < 1 (registered gate); return spread t > 2 |
| **Portfolio construction** | P1–P4 code; Kelly/vol targeting in backtest lib [repo] | shrinkage of edges; multi-edge combiner | no proven edge | build combiner now on paper; feed only prospective edges | M | paper portfolio realised vol within ±20% of target |
| **Risk** | drawdown/vol metrics, DSR, Romano-Wolf, PBO (**new, `agent/hypotheses/pbo.py`**) [repo] | live drawdown brake; numeric limits | Tiago must set limits | propose ¼-Kelly + −20% brake (D-093) | M | brake triggers in simulation as specified |
| **Execution readiness / paper trading** | paper-trading code only [repo] | a running paper book with prospective P&L | no edge validated; daily freeze until 27 Oct | start a paper book after 27 Oct with validated-only signals (F2-based once prices) | M | 6+ months prospective after-cost P&L recorded |
| **Learning loop** | registry, trial counting, holdout, F6–F10 [repo] | outcomes (forecasts mature Nov–Dec 2026) | time | automatic scoring (`scripts/f2_prospective_score.py`) | H | scorer run on each new SEC vintage |
| **Reporting** | daily report v1 live; v2 opt-in [repo] | prospective scoreboard in report | daily freeze | add after 27 Oct | L | Tiago reads it |

**Top conclusions.**
1. The largest single unlock is **licensed prices**: €19.99 for one month would let roughly 10 queued hypotheses run end-to-end.
2. The only *validated OOS* skill so far is **forecasting fundamentals (F2), not returns**. Turning it into returns is the most promising path.
3. **Macro/factor timing is mined out** in our data: FT 0/9, COT 0/38, rates/FX 0. Stop spending effort there unless the approach is genuinely new.
4. Costs and turnover decide outcomes more than model sophistication.
5. The honest realistic ceiling is an SR of about 0.5–0.8 after costs from a diversified basket of weak, independent edges. That means roughly a 2× multiple in about 5 years at ½ Kelly, with a ~12% chance of a 50% drawdown. This is not a crystal ball.

## 3. Ranked hypotheses (35)

The score is the sum of four 1–3 ratings: **D** = decision-changing potential, **A** = data available now, **C** = cost/time (3 = cheap/fast), **V** = independent validation possible. Status: *now* = can run with current data; *prices* = needs an approved price provider; *time* = needs prospective outcomes.

| # | Hypothesis | D | A | C | V | Σ | Status |
|---|---|---|---|---|---|---|---|
| 1 | **H-F2R**: F2 revenue surprise (actual vs our frozen forecast, scaled by interval) predicts post-filing 1–3-month returns (analyst-free surprise) | 3 | 2 | 3 | 3 | 11 | prices |
| 2 | **H-F2P**: prospective F2 accuracy holds (registered gate: MAE ratio vs seasonal RW < 1 with CI upper bound < 1; holdout gave 0.657) on 2,830 forecasts registered 21 Oct | 3 | 3 | 3 | 2 | 11 | time (Nov–Jan) |
| 3 | **H-EV1**: officer/director open-market buy clusters → +CAR 1–6 months (Form 4) | 2 | 2 | 3 | 3 | 10 | prices |
| 4 | **H-NT-R**: NT 10-K/10-Q filers underperform after filing (distress) | 2 | 2 | 3 | 3 | 10 | prices |
| 5 | **H-EV4**: high net share issuance → underperformance (dilution anomaly) | 2 | 2 | 3 | 3 | 10 | prices |
| 6 | **H-EV3**: buyback intensity → outperformance | 2 | 2 | 3 | 3 | 10 | prices |
| 7 | **H-ACC**: SEC acceptance time (after 16:00 / Friday evening / pre-holiday) → negative drift (bad-news timing) | 2 | 2 | 3 | 3 | 10 | prices |
| 8 | **H-10KA**: 10-K/A restatement filings → negative drift | 2 | 2 | 3 | 2 | 9 | prices |
| 9 | **H-LATE**: filing later than the firm's own historical lag (days after period end) → negative surprise and returns | 2 | 3 | 3 | 2 | 10 | now (surprise), prices (returns) |
| 10 | **H-MULTI**: diversified combiner of #1, #3–#9 with ½-Kelly shrinkage beats each component on SR | 3 | 1 | 2 | 3 | 9 | prices |
| 11 | **H-TXT1**: LLM-read 8-K EX-99.1 guidance tone (raise/cut/maintain), as a feature for F2 and returns; public-domain SEC text, processed in-session | 3 | 2 | 1 | 3 | 9 | now (F2), prices (returns) |
| 12 | **H-TXT2**: 10-K risk-factor section change (similarity to prior year) → lower returns ("lazy prices") | 2 | 2 | 1 | 3 | 8 | prices |
| 13 | **H-F2-CONF**: conformal (split, per-industry) intervals for F2 give exact 80% coverage vs the quantile method | 2 | 3 | 3 | 2 | 10 | now |
| 14 | **H-META**: meta-labelling: a second model decides *whether* to act on F2 surprises (precision ↑ at fixed recall) | 2 | 1 | 2 | 2 | 7 | prices |
| 15 | **H-FT-BAND**: turnover-banded ML factor selection (develop on ex-US/EM, confirm once on USA 2024–25 holdout) | 2 | 3 | 3 | 3 | 11 | now |
| 16 | **H-FT-REG**: cross-country factor momentum (MOM replicates ex-US t 2.1–2.5, EM t 3.5–4.1) as a low-turnover tilt | 1 | 3 | 3 | 3 | 10 | now |
| 17 | **H-SEAS**: earnings-month seasonality: firms' historical announcement-month returns persist | 2 | 1 | 3 | 3 | 9 | prices |
| 18 | **H-AUC2**: Treasury auction tail (high yield vs when-issued proxy) → next-day curve move (TreasuryDirect, public) | 1 | 2 | 2 | 2 | 7 | now (partly) |
| 19 | **H-COTxREG**: COT positioning conditioned on macro regime (inflation/growth state); COT alone already failed 0/38 | 1 | 3 | 3 | 2 | 9 | now |
| 20 | **H-CB**: central-bank communication metadata (speech counts, unscheduled releases, minutes timing) → rate/FX vol next day | 1 | 2 | 2 | 2 | 7 | now |
| 21 | **H-INS-SELL**: absence of insider selling in usual windows (abnormal silence) → positive drift | 1 | 2 | 3 | 2 | 8 | prices |
| 22 | **H-DIL-ATM**: S-3/424B5 at-the-market shelf filings → short-term underperformance | 2 | 2 | 2 | 3 | 9 | prices |
| 23 | **H-ENS**: prediction-market-style ensemble: log-score-weighted pool of all registered daily forecasters beats the best single one | 2 | 1 | 2 | 2 | 7 | time |
| 24 | **H-REV-ACC**: revenue-growth acceleration (2nd difference of F2 actuals) → returns | 2 | 2 | 3 | 3 | 10 | prices |
| 25 | **H-F2-CROSS**: F2 error is predictable from firm traits (size, volatility of growth); used as a confidence weight | 2 | 3 | 3 | 2 | 10 | now |
| 26 | **H-GUID-GAP**: guidance in 8-K vs our F2 forecast disagreement → which is right (resolves at filing) | 2 | 2 | 2 | 3 | 9 | now + time |
| 27 | **H-EARN-VOL**: our interval width predicts realised post-filing absolute return (vol forecasting, no direction) | 2 | 2 | 3 | 3 | 10 | prices |
| 28 | **H-IND-LEAD**: early filers' revenue surprise in an industry predicts late filers' (intra-quarter information diffusion) | 2 | 3 | 3 | 3 | 11 | now |
| 29 | **H-DF-FX2**: DF-FX/1 low-vol under-coverage fixed by a vol-floor (pre-registered, dev only) | 1 | 3 | 3 | 2 | 9 | now |
| 30 | **H-DF-RATES2**: replace DF-RATES/1 with climatology baseline; prospective Brier ≤ 0.25 | 1 | 3 | 3 | 2 | 9 | time |
| 31 | **H-MKT-WAIT**: "wait" rule: trade only when the shrunk edge's lower CI bound > cost; measure growth vs always-on | 3 | 1 | 2 | 2 | 8 | prices |
| 32 | **H-KELLY-SH**: Bayesian-shrunk Kelly beats fixed ½ Kelly on simulated + real edges (ruin probability ↓) | 2 | 3 | 3 | 2 | 10 | now (sim) |
| 33 | **H-DIV**: dividend initiations/cuts (from EODHD dividends or 8-K) → drift | 1 | 1 | 3 | 3 | 8 | prices |
| 34 | **H-SPLIT**: split announcements → drift (classic, likely decayed; control) | 1 | 1 | 3 | 3 | 8 | prices |
| 35 | **H-JKP-ML-CS**: JKP 153×93 as a *cross-country* panel: predict which country's factor works next year (country-level timing) | 1 | 3 | 2 | 3 | 9 | now |

**Runnable now, in order:**
1. **H-IND-LEAD (#28)** — pure SEC data, independent of everything mined so far.
2. **H-FT-BAND (#15)** — dev ex-US, single USA holdout confirmation.
3. **H-F2-CONF (#13)** and **H-F2-CROSS (#25)** — improve the one validated model.
4. **H-KELLY-SH (#32)** — sizing.

**Waiting on prices:** #1, #3–#7 (one month of EODHD Historian runs them all). **Waiting on time:** #2 (first maturities 9–16 Nov 2026; verdict on the 2027-01-15 SEC vintage).

## 4. Acceptance ladder for "use real money"

Nothing reaches real money without all of the following:
1. a pre-registered dev pass (Romano-Wolf p < 0.05, DSR > 0.95, PBO < 0.5);
2. a one-shot holdout pass;
3. ≥ 6 months of prospective, registered-before-outcome after-cost SR > 0.5, with its CI lower bound > 0;
4. a paper book tracking error within expectations;
5. Tiago's explicit numeric risk limits and approval.

Current position: **F2 is at step 2 (accuracy, not returns). No return signal is past step 1.**
