# Metacognition for the DAC and the learning loop: proposal (27 Oct 2026)

**Status:** proposal, not adopted. Written 27 Oct 2026 ~19:40 (Lisbon) by an executor session for ORQ, in answer to Tiago's question (t65u): "Do you know what metacognition is? Shouldn't it be applied to our agent layers, from the DAC to continuous learning? Wouldn't it improve the system exponentially?"
**Decision needed:** Tiago / ORQ. A draft decision entry is in §9 (drafted as «D-113»; **renumbered D-115** because D-113/D-114 went to the routine plan). D-115 is now in `DECISION_LOG.md` § «Propostas a aguardar o Tiago».
**Update 27 Oct ~20:00 (Lisbon):** on the voice call of 27 Oct ~19:55 Tiago directed that metacognition be incorporated into the 28 Oct execution plan, upgraded from M0 to **M0+** (see §12).
**Provenance tags** (as in `docs/README.md`): **[repo]** verified in this repository today, **[lit]** published literature (§11; I note which sources I re-opened today), **[inference]** my reasoning, not measured.

---

## 0. Answer in five lines
1. **Yes, it would help, but only a specific, measurable kind.** That kind is calibrated confidence, belief-update audits, process triage and deterministic per-bot scoreboards, all judged against market outcomes. Free-form "agents reflecting on their own thinking" is not it [lit + inference].
2. **No, it will not improve the system exponentially.** No published result shows that, and our learning rate is capped by how fast forecasts mature (0 of 12 open forecasts have matured; first formal experiment look is around late 2027) [repo]. See §6.
3. **Where it really connects to "explode the portfolio":** compounding depends on log-growth, and log-growth is destroyed by **overconfident sizing**. Sizing on a 2× overstated edge gives zero growth (`MONEY_MACHINE_GAP_ANALYSIS.md` §1, D-093) [repo]. Metacognition protects the growth rate; it does not multiply it.
4. Much of it **already exists implicitly** (abstention, `unknown` claims, forecast gate, Brier/ECE, evidence Jaccard, stop rules, H-DAC-1 design). What is missing is the **numbers**: per-bot probabilities before and after debate, a scoreboard, and confidence-change checks. `debate/placar.json` does not exist yet [repo].
5. **Recommendation: phased yes.** A minimal layer "M0" (§8) can run from 28 Oct. It needs almost no extra tokens (most of it is deterministic Python plus one small JSON block per bot) and is likely to save tokens through triage.

---

## 1. Definition (what we mean, operationally)
- **Psychology:** metacognition is "cognition about cognition" (Flavell 1979). Nelson & Narens (1990) split it into **monitoring** (judging one's own knowledge or performance, e.g. "how sure am I?") and **control** (acting on that judgment, e.g. "stop, look for more evidence, abstain, bet less") [lit].
- **Measurement:** what matters is not whether a system says it is unsure but whether its confidence **discriminates** between right and wrong (resolution, meta-d′) and is **calibrated** (stated 70% comes true about 70% of the time). Brier decomposition (Murphy 1973) separates reliability from resolution [lit].
- **For us** a mechanism counts as metacognitive only if it:
  - **(a)** produces a confidence or process judgment;
  - **(b)** changes an action (debate depth, abstention, size, stop);
  - **(c)** is later **scored against an external outcome**.

  Anything that fails (c) is decoration ("overconfidence theatre").

## 2. What the literature says (short, high-signal)
| Finding | Source (year) | Implication for us |
|---|---|---|
| LLMs **cannot reliably self-correct reasoning without external feedback**; intrinsic self-correction can make answers worse | Huang et al., ICLR 2024; Kamoi et al., TACL 2024 (survey) [lit, re-checked today] | Reflection loops are only worth it where an **external check** exists: our validator, PIT gate, forecast gate and market outcomes. No "think again" loops on judgment calls |
| Verbalized confidence is **overconfident**, clustered at 80–100%; sampling/consistency helps failure prediction more than asking | Xiong et al., ICLR 2024 [lit, re-checked]; Tian et al., EMNLP 2023; Kadavath et al. 2022 | Never weight votes by raw self-reported confidence. Calibrate labels on outcomes first. Dispersion across independent bots is a better uncertainty signal than any one bot's stated confidence |
| In debates, LLMs **start overconfident (≈73% vs a rational 50%) and become more confident over rounds (≈83%)**; in 61.7% of debates both sides claimed ≥ 75%; a "consider why you could lose" prompt cut the escalation to ≈ 3 pp | Prasad & Nguyen, arXiv 2505.19184 (2025) [lit, read today] | Directly relevant to the DAC. Add an **anti-escalation rule** and a pre-mortem line for every author (§5, M3) |
| **Majority voting explains most of multi-agent-debate gains**; debate alone induces a martingale in expected correctness; targeted interventions that bias updates toward correction help | Choi, Zhu, Li, arXiv 2508.17536 (2025) [lit, re-checked]; consistent with Smit et al., ICML 2024 (already cited in our DAC doc) | Treat the **blind round-0 vote** as the baseline the DAC must beat (H-DAC-1). Spend debate rounds only where round 0 disagrees or the stakes are high |
| Debate can **reduce** accuracy over rounds: stronger agents flip from correct to wrong under peer pressure (sycophancy, conformity) | Wynn, Satija, Hadfield, arXiv 2509.05396 (2025) [lit, re-checked]; Sharma et al. 2023 (sycophancy) | Log every belief change with its cause. A change with no new cited evidence is flagged (M3) |
| **Calibrated** confidence expression inside debate improves it; Platt scaling was the most robust calibrator | Lin & Hooi, Findings of EMNLP 2025 (ConfMAD) [lit, abstract read today] | Phase 2: once enough outcomes exist, pass calibrated (not raw) probabilities between bots |
| Multi-agent systems fail mostly through **specification, inter-agent misalignment and missing or incorrect verification** (14 failure modes, 1,600+ traces) | Cemri et al., NeurIPS 2025 D&B (MAST) [lit, re-checked] | Process monitoring has more value than "smarter" agents. Our K1–K19 ledger is already a human-run version of this |
| LLMs show essential metacognitive deficits: they rarely recognise unanswerable questions (best model 3.7% before prompting); explicit "unknown" options and instructions raised this to about 44–52% | Griot et al., Nature Communications 2025 [lit, re-checked] | Our **structural** abstentions (system abstains when evidence is missing, before any LLM call) are the right design. Keep making "unknown" a first-class option in every bot output |
| People over-trust LLM explanations, and longer explanations raise trust without raising accuracy | Steyvers et al., Nature Machine Intelligence 2025 [lit, re-checked] | Reports to Tiago should show **calibrated** confidence and track records, not longer reasoning |
| LLMs have **memorised** pre-cutoff economic and market data, so "historical" LLM forecasting skill is not identifiable | Lopez-Lira, Tang, Zhu, arXiv 2504.14765 (2025, rev. 2026) [lit, re-checked] | Metacognitive skill (calibration) must be measured **prospectively only**, which is our pre-registration design. Never backtest bot judgment |
| Trading agents with "reflection" (FinMem 2023; FinAgent 2024; FinCon, NeurIPS 2024, which updates prompts from P&L episodes; TradingAgents 2024/25) report gains on short backtests | Yu et al. 2023/2024; Zhang et al. 2024; Xiao et al. 2024/25 [lit; FinCon re-checked] | Interesting as designs, but the evidence is short backtests exposed to the memorisation problem above. Auto prompt updates from P&L break our invariant "no automatic adoption" (TARGET_ARCHITECTURE inv. 6). **Not adopted** |
| Wise AI needs metacognition (intellectual humility, perspective-taking, context adaptation); self-improving agents need to judge their own capability and plan their learning | Johnson, Karimi, Bengio et al., Trends Cogn. Sci. 2026 (arXiv 2024) [lit, re-checked]; Liu & van der Schaar, ICML 2025 position [lit, re-checked] | Supports the direction. These are position papers, not evidence of size of gains |
| Human forecasting: training, teaming, tracking and **aggregation with extremising** improve Brier; feedback on scored forecasts is the core | Tetlock & Gardner 2015; Mellers et al. 2014/2015; Baron et al. 2014 [lit, from memory, not re-opened today] | The best-evidenced "metacognitive training" in forecasting is **scored feedback per forecaster**, which is the JUI scoreboard |
| LLM forecasting near crowd level came from retrieval plus ensembling (trimmed mean); post-hoc binning/isotonic did not help after ensembling | Halawi et al., NeurIPS 2024 [lit, re-checked] | Ensembling the bots' independent probabilities is a cheap first step. Recalibration only with enough data |
| LLM judges prefer their own generations | Panickssery et al., NeurIPS 2024 [lit, from memory] | Do not let an LLM grade "reasoning quality" as the learning signal; the outcome is the grader |

**Net reading [inference]:** metacognition helps when it is (1) tied to an external signal, (2) cheap and deterministic where possible, and (3) used to *control* effort and risk. It hurts when it is unbounded self-talk, self-graded, or allowed to rewrite the method from small samples.

## 3. What we already have (implicit metacognition), checked in the repo today
| Mechanism | Where | Metacognitive function | Gap |
|---|---|---|---|
| System abstention before any LLM call when required evidence is missing; abstention reasons | `agent/agents/` pipeline, `AGENT_ROLES.md` [repo] | Knowing what we cannot know (structural, not introspective) | none; keep it |
| Claim types incl. `unknown` + `unknown_reason`; confidence enum `low/medium/high` on every claim | `agent/agents/claims.py` [repo] | Monitoring | The confidence labels have **never been scored**. Nobody knows whether "high" means 60% or 95% |
| Validator + one retry with errors, citation and no-digit rules | `validate.py` [repo] | Self-correction **with external feedback**, the kind that works (Kamoi 2024) | none |
| Deterministic forecast gate; JUI "pontuabilidade" check | D-006, DAC §4.2–4.3 [repo] | Control: no debate on what cannot be measured | Rehearsal found that "hold by rule" decisions at p = 0.5 are unmeasurable (`debate/2026-10-26/90_veredicto.md`) [repo] |
| Pre-registered forecasts; Brier, log loss, calibration bins + ECE, Wilson CIs, baselines | `agent/evaluation/metrics.py`, `agent/learning/` [repo] | Outcome-based metacognitive scoring | 12 open forecasts, **0 matured**; experiments need 12 non-overlapping cases (≈ late 2027) [repo] |
| `diagnose_one` error categories: `confident_wrong`, `wrong`, `confident_right`, `right_hedged` | `agent/learning/maturity.py` [repo] | Post-hoc confidence-vs-outcome classification | Only for the report pipeline's forecasts, not for DAC bots; fixed 0.7 threshold |
| Evidence-overlap (Jaccard) and dependency graph: "agreement between agents is not independent evidence" | `AGENT_ARCHITECTURE.md` [repo] | Awareness of non-independence | Not applied to the DAC bots yet |
| Stop rules: ≤ 3 rounds, early stop on no new material objection, circularity marking, 14:15 deadline, default = hold | DAC §4.4 [repo] | Process control (anti-infinite-debate) | none; good |
| Blind round 0 | DAC §4.2 [repo] | Protects independence | Round-0 **probabilities** are not recorded per bot, so no vote baseline |
| H-DAC-1 (pre- vs post-debate Brier) | DAC §4.7 [repo] | Meta-evaluation of the debate itself | Designed, **not pre-registered**; pre-debate probability is ORQ's alone, and the vote baseline is not captured |
| Objection catalogue, K1–K19 failure ledger | `debate/catalogo_objecoes.md`, `KNOWN_FAILURES_AND_LESSONS.md` [repo] | Organisational metamemory ("we have failed like this before") | Not retrieved automatically by tag into theses |
| No automatic adoption; promotion gate; rollback as new record | TARGET_ARCHITECTURE inv. 6; `agent/learning/experiments.py` [repo] | Guards against learning from noise | none; keep it |
| Per-bot scoreboard (JUI) | DAC §3.2, §4.1 | Tracking each forecaster's skill | **Designed only**; `debate/placar.json` does not exist [repo] |

So the honest summary is that **we already have the control side** (abstain, stop, gate, don't adopt automatically). **We lack the monitoring data** (numeric, per bot, before and after, scored).

## 4. Classification of candidate mechanisms
### (a) Present implicitly: keep, don't rebuild
Abstention, `unknown`, validator retry, forecast gate, stop rules, blind round 0, Jaccard, no automatic adoption, failure ledgers.

### (b) High ROI under our constraints: add
| # | Mechanism | Plugs into | What it does | LLM token cost [inference] |
|---|---|---|---|---|
| **M1** | **Blind probability ledger**: every author and critic writes a numeric `p_r0` (blind) and `p_final` for each thesis, plus `changed_because` (cited evidence id or "argument only") | QNT/MAC `10_tese`, ADV `20_critica`, RSK `21_risco`, JUI collects | Gives the vote baseline (Choi 2025), H-DAC-1 data, per-bot calibration, escalation detection | about one 10-line JSON block per bot per round, roughly ≤ 5% more |
| **M2** | **JUI scoreboard** `debate/placar.json`: per bot Brier, reliability/resolution, calibration of the `low/medium/high` labels, `confident_wrong` rate, mean update toward truth vs toward the majority | JUI, reusing `agent/evaluation/metrics.py` | Scored feedback per forecaster, the best-evidenced lever in forecasting | 0 (deterministic) |
| **M3** | **Belief-update audit and anti-escalation rule**: (i) a confidence rise after critique with no newly cited evidence is flagged and the gate uses the lower value; (ii) every author adds a one-line pre-mortem, "why I could be wrong"; (iii) if round-0 dispersion was high and everyone converges without new evidence, a "conformity" flag goes into the verdict | ORQ gate (`90_veredicto.md`), §4.3 | Counters the escalation (Prasad & Nguyen 2025) and conformity (Wynn 2025) | small (one line per author) |
| **M4** | **Metacognitive triage (value of debate)**: ORQ chooses Completo/Leve/vote from round-0 dispersion, € at stake, novelty and failure-tag match, by a **pre-registered rule** instead of judgment | DAC §2.3 modes, ORQ | Spends rounds where they can change the decision; vote elsewhere | **negative** (saves rounds) |
| **M5** | **Failure-memory retrieval**: deterministic lookup of K-ids and OBJ-ids by tag (PIT, survivorship, costs, duplicates…) into each thesis packet; the author must answer each matched tag | packet `00_pacote.json`, ADV checklist | Metamemory without free-form reflection | small |
| **M6** | **Decision journal for non-forecast decisions** (hold, size, exit): record the alternative and the rule-based counterfactual so process decisions become scorable (P&L vs the rule, avoided loss) | `90_veredicto.md` + JUI | Fixes the measurability hole found in the 26 Oct rehearsal | 0 to small |

### (c) Hype or low ROI, or harmful under our constraints: reject or defer
| Mechanism | Why not (now) |
|---|---|
| Self-Refine / "reflect and try again" loops on judgment without an external check | No reliable gain without external feedback (Huang 2024; Kamoi 2024); costs tokens; can degrade answers |
| Reflexion-style or FinCon-style **automatic prompt or strategy rewriting from P&L** | Violates invariant 6 (no automatic adoption), overfits on tiny n, and paper P&L is "never evidence of edge" (D-103). Lessons may only become **new pre-registered hypotheses** |
| Weighting votes by **self-reported** confidence | Raw verbal confidence is overconfident (Xiong 2024; Prasad & Nguyen 2025). Only calibrated weights, and only after enough outcomes |
| A separate "Meta-agent" bot supervising the others | One more hop and voice, same base model, and it would be self-graded. The function belongs to JUI (scores) + ORQ (control), as code |
| LLM-as-judge scoring of "reasoning quality" as the learning signal | Self-preference bias (Panickssery 2024); Goodhart. The market outcome is the judge |
| Process reward models / fine-tuned verifiers | Need training access we don't have (no API key, no On-Demand) |
| Backtesting bot judgment or calibration on history | Memorisation makes it non-identifiable (Lopez-Lira 2025) |
| Rewarding metacognitive metrics directly (e.g. abstention rate, number of objections, "I'm unsure" counts) | Goodhart (Manheim & Garrabrant 2018): bots would learn to hedge or object by default. Metrics are diagnostics, never targets |
| Automatic post-hoc recalibration *now* | n = 0 matured. Pre-register the rule now and activate it only after n is large enough, with Tiago's approval (Phase 2) |

## 5. Mapping per layer (who does what)
| Layer | Monitoring (what it judges about itself) | Control (what it then does) | New in M0? |
|---|---|---|---|
| **ORQ** | Round-0 dispersion; stakes; failure-tag matches; quota left | Triage mode (M4); applies the anti-escalation and conformity flags (M3); default hold | M3, M4 |
| **QNT / MAC** (authors) | `p_r0`, `p_final`, confidence label, pre-mortem line, "would change my mind if…" (already required) | Revise, refute with data, or accept that the point stays open → smaller size | M1, M3 (pre-mortem), M5 |
| **ADV** | Own `p` that the thesis fails; which catalogue objections apply | Object only materially; repeated objections don't count (already) | M1, M5 |
| **RSK** | Uses the **lower** of calibrated or shrunk probability for sizing (Phase 2) | Veto; size cut when the conformity or escalation flag is on | M1 now; sizing link Phase 3 (needs Tiago) |
| **JUI** | Scoreboard: Brier, reliability, resolution, label calibration, update quality | Reports only; no veto beyond the existing gates | **M2**, M6 |
| **EXE** | Execution-vs-plan deviations (already reconciles) | Kill switch, report (already) | none |
| **Learning loop** | Per-bot and per-mode skill vs baselines (vote, ORQ-alone, p = 0.5) | Promotion only through pre-registered experiments + Tiago (already) | H-DAC-1 v1 pre-registration (§8) |

## 6. "Exponential"? A rigorous no, and what is true instead
1. **No mechanism for compounding.** Calibration and Brier are bounded: Brier ≥ 0, and a perfectly calibrated forecaster can still have zero resolution. Improvements show diminishing returns. None of the sources in §2 reports exponential gains. The empirical debate papers report **modest, conditional** gains, and sometimes losses [lit].
2. **Feedback rate caps the learning rate.** Learning needs matured outcomes, and the uncertainty of a skill estimate shrinks like 1/√n.
   - Example [inference]: suppose post-debate is better than pre-debate by 0.02 Brier, and the paired per-forecast differences have an SD of about 0.10. Detecting that at 95% with 80% power needs about (2.8 × 0.10 / 0.02)² ≈ **196 independent paired forecasts**.
   - Today: 12 open daily forecasts, all overlapping, 0 matured, first formal look ≈ late 2027 [repo].
   - The fastest real lever on "learn faster" is **more independent, shorter-horizon scorable forecasts** (e.g. 5–10 trading days per DAC thesis), not more reflection.
3. **Same base model.** Bots share blind spots, so the effective number of independent opinions is below 6 (DAC §2.2) [repo]. Metacognition cannot create independence that is not there; it can only measure the lack of it (dispersion, Jaccard).
4. **Markets adapt.** Edges decay and are competed away (our ledger: FT 0/9, COT 0/38, 61 rejected hypotheses) [repo]. Better self-knowledge mostly helps us **reject bad ideas faster and bet less on weak ones**.
5. **What can be exponential is capital**, through log-growth, and that is exactly where metacognition matters. With Kelly-style sizing, overestimating the edge by 2× drives growth to zero (D-093, `MONEY_MACHINE_GAP_ANALYSIS.md` §1) [repo]. Calibrated probabilities are therefore a **precondition** for compounding, not a multiplier on it. That is the honest answer to "make the portfolio explode": metacognition protects the exponent; it does not raise it by itself.

## 7. Expected gains vs costs, and risks
### Gains [inference; to be measured]
- **Measurability:** H-DAC-1 becomes testable, with the vote baseline, the ORQ-alone baseline and per-bot skill. Without M1/M2 we can never know whether the DAC is worth its 10–20× token cost (DAC §2.2).
- **Fewer overconfident trades:** the anti-escalation rule and conformity flag lower the probability, and therefore the size, exactly when debate inflated confidence without new evidence.
- **Token savings:** triage routes agreeing, low-stakes days to vote or Leve. This is likely **net-negative token cost** for the whole M0.
- **Faster detection of broken processes:** for example, one bot always `confident_wrong`, or labels where "high" ≈ coin flip.

### Costs
- **Code:** about 1–2 days of ORQ/agent work, all deterministic Python:
  - the `placar.json` builder;
  - the metacog block schema;
  - the update-audit check;
  - the triage rule;
  - the tag lookup.
- **Tokens:** one small JSON block per bot per round, offset by triage.
- **Attention:** one extra section in Tiago's report, kept to 3 lines.

### Risks and mitigations
| Risk | Mitigation |
|---|---|
| **Overconfidence theatre**: numbers that look rigorous but are never scored | Every metacognitive number is either scored by JUI on outcomes or not shown to Tiago |
| **Infinite debate / reflection** | Existing stop rules stay; M4 can only **reduce** rounds; no new loop is added |
| **Token blow-up** | Fixed-size JSON blocks; triage; no reflection loops |
| **Goodhart on metacognitive metrics** | Metrics are diagnostics, never targets or rewards; no bot sees its own scoreboard as a goal to optimise in Phase 1; only Brier vs baseline counts for promotion |
| **Small-n false learning** | Inconclusive below n ≈ 30 per type (FORECAST_EVALUATION §3); recalibration pre-registered but inactive until n is large enough; every change goes through Tiago |
| **Conformity disguised as consensus** | Blind `p_r0` + dispersion + flag "converged without evidence" |
| **Same-model correlation** | Report dispersion and Jaccard next to every consensus; never count agreement as confirmation |
| **Digits rule clash**: report-pipeline agents may not write digits | DAC bot probabilities are judgments stored in DAC files and the forecast registry, not values in report claims. The report renders them from the registry, like other numbers |

## 8. Recommendation: phased **yes**, with a minimal layer "M0" from 28 Oct
**M0 (from 28 Oct, with DAC Phase 2):**
1. **Metacog block** in every thesis, critique and risk file (fixed schema):
   ```yaml
   metacog:
     p_r0: 0.xx            # blind, written before seeing others
     p_final: 0.xx         # after critique
     label: low|medium|high
     changed_because: [E:/T:/OBJ: ids] | "argument_only" | "no_change"
     premortem: "one line: the most likely way this is wrong"
     would_change_if: "falsifier (already required by DAC §4.2)"
     failure_tags_matched: [K2, K5, OBJ-001, ...]   # filled by M5 lookup
   ```
2. **Gate additions (ORQ, deterministic):**
   - `p_final > p_r0` with `changed_because = argument_only` → **use `p_r0`** for the gate and sizing, and flag "escalation";
   - round-0 dispersion (max − min of `p_r0`) ≥ a **pre-registered threshold** and all `p_final` on one side without new evidence → flag "conformity" and **downgrade to the smaller size or hold**.
3. **Triage rule (pre-registered):** run Completo only if one of these holds; otherwise run Leve, or record the round-0 vote median as the decision:
   - € at stake ≥ X;
   - round-0 dispersion ≥ Y;
   - a failure tag matched;
   - the decision is a new entry or a size increase.

   X and Y are to be proposed by ORQ and fixed in the pre-registration, not tuned later.
4. **JUI `placar.json`** builder: per bot n, Brier, reliability, resolution, label calibration, `confident_wrong` rate, update-toward-outcome. It runs on matured items only and stays empty until then (that is fine).
5. **Decision journal** for hold/size/exit decisions: the alternative plus the rule-based counterfactual, scored at the horizon.
6. **Pre-register H-DAC-1 v1 before the first real debate.** The primary comparison is post-debate median vs **blind round-0 median (vote)**; the secondary is vs ORQ-alone and vs p = 0.5. N is fixed in advance, one look, paired bootstrap CI. Also pre-register H-META-1: escalation-flagged items have worse Brier than unflagged ones (it validates the M3 rule).
7. **Short horizons:** each DAC thesis carries at least one independent forecast with a 5–10 trading-day horizon, to raise the feedback rate.

**Phase 2 (when n ≥ about 50 matured per bot; registered now, inactive):**
- Platt/isotonic recalibration of each bot's probabilities (ConfMAD found Platt the most robust);
- pass calibrated probabilities between bots;
- label → probability mapping.

Activation is Tiago's decision via ADR.

**Phase 3 (needs Tiago, touches risk):**
- RSK sizes on `min(calibrated p, shrunk p)`, with an overconfidence penalty taken from JUI reliability;
- the second ADV only if the scoreboard shows that ADV adds resolution (DAC §3.3).

**Explicitly not doing:** self-rewriting prompts, a meta-agent bot, LLM-graded reasoning scores, historical backtests of bot judgment, confidence-weighted votes from raw self-reports.

**Note on "custe o que custar" (t65u):** metacognition pushes in the opposite direction to "at any cost". Its main job is to say *when not to bet and how much less to bet*. The frozen risk limits (20/5/3%, 15%, −20% brake) are untouched by this proposal. They change only with Tiago.

## 9. Draft decision entry (for ORQ to add after Tiago's OK; not added)
> **D-115 (draft; originally numbered D-113)** | 27 Oct | **Minimal metacognitive layer M0 for the DAC**: blind per-bot `p_r0`/`p_final` with change cause and pre-mortem; deterministic anti-escalation and conformity flags in the ORQ gate (flags only lower probability and size); pre-registered triage rule for Completo/Leve/vote; JUI `debate/placar.json` (Brier, reliability, resolution, label calibration); decision journal for hold/size/exit; H-DAC-1 v1 (post-debate vs blind round-0 vote) and H-META-1 pre-registered before the first real debate. Recalibration (Phase 2) and calibrated sizing (Phase 3) registered but inactive pending n and Tiago. Rejected: auto prompt rewriting, meta-agent bot, LLM-graded reasoning, raw-confidence-weighted votes | agent proposal / Tiago | Alternatives: no metacognitive layer (rejected: H-DAC-1 unmeasurable, overconfidence unchecked); full reflective self-improvement à la FinCon/Reflexion (rejected: violates no-automatic-adoption, small n, memorisation) |

## 10. Implementation checklist (ORQ, deterministic, no new services)
- [ ] `debate/schema/metacog.json` + validation in the debate ledger writer.
- [ ] `scripts/dac_gate_metacog.py`: escalation and conformity flags, dispersion, triage decision → written into `90_veredicto.md`.
- [ ] `scripts/jui_placar.py` → `debate/placar.json` (reuse `agent/evaluation/metrics.py`).
- [ ] Tag lookup: map K1–K19 / OBJ-xxx to tags (`pit`, `survivorship`, `costs`, `duplicate_order`, `licence`, `timezone`, …).
- [ ] Pre-registration file for H-DAC-1 v1 + H-META-1 with hash, before the first real debate.
- [ ] Update the bot briefs (`TEAM_ADVERSARIAL_DEBATE.md` §3.4) with the metacog block. This changes the prompt version, so record it under the `AGENT_ROLES.md` versioning rule.
- [ ] Tests: synthetic cases for the flags and the scoreboard (plumbing only, not evidence).

## 11. References
Re-opened or abstract checked on 27 Oct 2026 unless marked *(from memory)*.
- Flavell, J. H. (1979). Metacognition and cognitive monitoring. *American Psychologist* *(from memory)*.
- Nelson, T. O., & Narens, L. (1990). Metamemory: a theoretical framework and new findings *(from memory)*.
- Murphy, A. H. (1973). A new vector partition of the probability score. *J. Applied Meteorology* *(from memory)*.
- Kadavath et al. (2022). Language Models (Mostly) Know What They Know. arXiv:2207.05221 *(from memory)*.
- Tian et al. (2023). Just Ask for Calibration. EMNLP 2023 *(from memory)*.
- Xiong et al. (2024). Can LLMs Express Their Uncertainty? ICLR 2024. arXiv:2306.13063.
- Huang et al. (2024). Large Language Models Cannot Self-Correct Reasoning Yet. ICLR 2024. arXiv:2310.01798.
- Kamoi et al. (2024). When Can LLMs Actually Correct Their Own Mistakes? TACL 2024.
- Shinn et al. (2023). Reflexion. NeurIPS 2023; Madaan et al. (2023). Self-Refine. NeurIPS 2023 *(from memory)*.
- Smit et al. (2024). Should we be going MAD? ICML 2024. arXiv:2311.17371.
- Choi, Zhu, Li (2025). Debate or Vote: Which Yields Better Decisions in Multi-Agent LLMs? arXiv:2508.17536.
- Wynn, Satija, Hadfield (2025). Talk Isn't Always Cheap: Failure Modes in Multi-Agent Debate. arXiv:2509.05396.
- Prasad & Nguyen (2025). When Two LLMs Debate, Both Think They'll Win. arXiv:2505.19184.
- Lin & Hooi (2025). Enhancing Multi-Agent Debate System Performance via Confidence Expression (ConfMAD). Findings of EMNLP 2025.
- Cemri et al. (2025). Why Do Multi-Agent LLM Systems Fail? NeurIPS 2025 D&B. arXiv:2503.13657.
- Griot et al. (2025). LLMs lack essential metacognition for reliable medical reasoning. *Nature Communications* 16:642.
- Steyvers et al. (2025). What large language models know and what people think they know. *Nature Machine Intelligence*.
- Johnson, Karimi, Bengio et al. (2024/2026). Imagining and building wise machines: the centrality of AI metacognition. arXiv:2411.02478; *Trends in Cognitive Sciences* 2026.
- Liu & van der Schaar (2025). Position: Truly Self-Improving Agents Require Intrinsic Metacognitive Learning. ICML 2025.
- Lopez-Lira, Tang, Zhu (2025, rev. 2026). The Memorization Problem: Can We Trust LLMs' Economic Forecasts? arXiv:2504.14765.
- Yu et al. (2024). FinCon. NeurIPS 2024. arXiv:2407.06567. Yu et al. (2023) FinMem; Xiao et al. (2024/25) TradingAgents arXiv:2412.20138 *(FinMem from memory)*.
- Halawi et al. (2024). Approaching Human-Level Forecasting with Language Models. NeurIPS 2024. arXiv:2402.18563.
- Sharma et al. (2023). Towards Understanding Sycophancy in Language Models; Panickssery et al. (2024). LLM Evaluators Recognize and Favor Their Own Generations *(from memory)*.
- Tetlock & Gardner (2015). *Superforecasting*; Mellers et al. (2014, 2015); Baron et al. (2014). Two reasons to make aggregated probability forecasts more extreme *(from memory)*.
- Manheim & Garrabrant (2018). Categorizing Variants of Goodhart's Law. arXiv:1803.04585 *(from memory)*.


## 12. Addendum (27 Oct ~20:00 Lisbon): voice call upgraded M0 → M0+
On the voice call of 27 Oct 2026 ~19:55 (Lisbon; `voice:call-0dd09541-…`) Tiago directed: «Metacognição completa em cada agente/LLM: cada bot escreve probabilidade numérica antes e depois do debate, com o motivo da mudança; no pós-debate, voltar ao raciocínio que falhou e apontar o step exato que quebrou a inferência (não só o resultado errado), distinguindo raciocínio analógico bom de intuição/inferência errada.» Same call also added a competitive debate arena, a no-impossibility posture and snowball continuous learning.

What M0+ adds to §8 M0:
- `reasoning_steps` (numbered, typed: data / analogy / causal / statistical / intuition) in every metacog block, so the broken step can be located later;
- **forensic post-mortem** per wrong matured forecast (plus one sampled correct one per week): first broken step, break type (incl. «noise/bad luck» so sound reasoning is not 'fixed'), sound vs superficial analogy, author + cross-reviewer, JUI arbitration on data;
- lessons into per-bot `learning/lessons_<bot>.jsonl` as hypotheses, confirmed only by outcomes.

Guardrail kept from §7/§8: LLM-written post-mortem classifications are used for learning only, never as a scoring input for money decisions (Brier stays the score). Plan text: `PLAN_DAILY_ROUTINE_FROM_2026-10-28.md` §11–§15. Decision: D-115.
