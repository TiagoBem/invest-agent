# DAC operations: the adversarial team in practice

Part of the onboarding set; hub: [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md). Written 27 Oct 2026, late evening (Europe/Lisbon). The design rationale, literature and seed briefs live in `TEAM_ADVERSARIAL_DEBATE.md` (pt-PT, D-106..D-109); the day-by-day plan from 28 Oct lives in `proposals/PLAN_DAILY_ROUTINE_FROM_2026-10-28.md` (pt-PT). This page explains how the pieces fit together operationally and records what has happened so far.

---

## 1. Why a team of separate bots

Before 26 Oct 2026 every role in the daily report (macro, quant, challenger, risk officer, auditor, synthesis) was generated in one run from one packet (`AGENT_ROLES.md`). That is one mind arguing with itself: shared blind spots, no memory of whose objections were right last time, and no incentive for the challenger to win. The owner asked for "one bot per role", debating each other in the spirit of the devil's advocate until a thesis remains that nobody can refute, with the cost in tokens explicitly accepted.

The project adopted this as **DAC — Debate Adversarial até ao Consenso** (adversarial debate-to-consensus; informally the "Tribunal de Teses"). The design separates the functions a real investment house separates, and that the AI-safety debate literature separates (debaters ≠ judge):

| Function | Bot | Can | Cannot |
|---|---|---|---|
| Propose | QNT, MAC | Write theses with mechanism, evidence, scorable forecast, refutation condition, exit | Execute; open the holdout; use forbidden sources; re-tune rejected specs |
| Attack | ADV | Raise material objections (falsifiable scenario + the data that would test it) | Propose trades; block forever (stopping rules apply) |
| Limit | RSK | Size, check caps/correlation/drawdown, define exit before entry, **veto** | Change limits; raise risk on its own initiative |
| Measure | JUI | Check scorability, register forecasts before orders, score Brier/calibration, keep the per-bot scoreboard, measure the DAC itself (H-DAC-1) | Debate, vote, edit registered forecasts, override the deterministic forecast gate |
| Execute | EXE | Run the Alpaca paper cycle, reconcile, report | Choose assets or sizes; bypass `state/BROKER_KILL`; touch live endpoints |
| Orchestrate | ORQ | Convene, choose the mode, route messages, synthesise, write the "Decisão do dia", report to the owner, commit/push | Override an RSK veto toward more risk; override deterministic gates; call anything "validated" without prospective evidence |

Bot ids and creation times are in `TEAM_ADVERSARIAL_DEBATE.md` ("Equipa (bots criados)") and in `PROJECT_CONTEXT.md` §4. All six non-ORQ bots were created 26 Oct 2026 01:05 Lisbon (D-109). **Never create a duplicate**: check that table first.

### 1.1 Honest limits of the idea
- Multi-agent debate does not reliably beat cheaper methods such as self-consistency (Smit et al., ICML 2024). The DAC is therefore itself a hypothesis, **H-DAC-1**: post-debate Brier must beat pre-debate Brier with a bootstrap CI excluding zero after N matured forecasts (N fixed in the pre-registration). If it fails, the default becomes Leve mode.
- Consensus is not truth. All bots share one base model; LLMs drift toward conformity. Mitigations: blind round 0, role-specific packets, ADV's duty to dissent, a non-voting judge, and the market as final judge through pre-registered forecasts.
- "Unrefuted" means "survived the best attack available today", never "will make money". It enters at the exploratory size tier.

---

## 2. Debate mechanics

### 2.1 Modes
| Mode | When | Who | Rounds |
|---|---|---|---|
| **Completo** | Any new order or position increase; any new pre-registration; before any holdout; monthly rebalance; anomalous event; any proposal to change limits | All | until convergence (D-124) |
| **Leve** | No new information, everything "hold"; exits already defined by rule | Author + ADV + RSK | 1 |
| **Nenhum** | Marks, data refresh, syncs, technical fixes with no decision effect | — | 0 |

### 2.2 Flow of one thesis
1. **Round 0, blind, in parallel.** QNT and MAC each write at least one directional, scorable tactical thesis (D-125, §2.8) without seeing the other (`agent/debate/orchestrate.py` gives them empty `depends_on`). The thesis is JSON (`debate/schema/thesis.schema.json`): asset, direction, **mechanism** (why the market is wrong and who is on the other side), evidence ids, horizon, `pre_debate_p`, baseline, refutation, exit, and (D-160) **`target` `{price, horizon}`**, **`invalidation`** (price; RSK `stop_price` must match), **`catalysts`** and **`key_risks`** (short lists). Tournament seal rejects a trade thesis missing levels; lived historical files are not rewritten. Abstain only with `abstain_reason` `no_capital_under_brakes:<brake>` or `hold_thesis:<id>`. "No edge" is not an abstention. A probability near the baseline is allowed and is sized small.
2. **Scorability (JUI).** Not scorable → back to the author. Nothing unmeasurable is debated.
3. **Critique (ADV + RSK).** ADV attacks from a fresh context that contains only the thesis JSON and the packet facts (`agent/debate/contracts.py` `adv_context`). QNT and MAC transcripts are not in that context (OBJ-002). The critique has three lenses, `correct`, `current` and `source_real`; JUI uses the majority. RSK size and JUI score are tool-printed lines and are quoted unchanged.
4. **Revision.** For each objection the author must incorporate it, refute it with data, or accept it as open (which reduces size or tier). Ignoring one counts as open.
5. **Rounds 2…n.** ADV may only bring new objections or show that a reply is insufficient. Repeated objections are marked by JUI and do not count. There is no fixed round cap (D-124).
6. **Gate and vote.** Approved for paper only when: no material objection is unanswered; ADV declares no new material objections (or the stop rule was reached with the remainder written down); RSK OK with no veto; JUI confirms the forecast is registered **before** the order with hash, baseline and Brier/calibration metric; QNT, MAC, ADV and RSK vote `aprova` / `aprova-com-reserva` / `rejeita` with a one-line reason, passing with zero RSK `rejeita` and a majority of the rest. JUI does not vote.
7. **Decisão do dia (ORQ)** in `debate/<date>/90_veredicto.md`, dissent recorded. Approved tactical bets go to `debate/<date>/orders_intent.json` (schema `debate/schema/orders_intent.schema.json`); D-160 adds optional `target_price` from the winner's target (take-profit when EXE supports a limit exit; stop stays at invalidation).

### 2.3 Stopping rules and defaults
- **No fixed round cap (D-124, owner t164u, 28 Oct 2026).** Completo runs as many rounds as needed to reach the best feasible, near-irrefutable result: a round is followed by another while it produced a new material objection, a new piece of packet evidence, or a revised probability. The debate stops at convergence: one full round with no new material objection, no new evidence and no probability change. Leve stays at 1 round. The former ≤ 3 cap is withdrawn.
- **Deadline:** a verdict before the 14:00 Lisbon EXE cycle is preferred (12:45 on 28–30 Oct and 13:45 from 2 Nov remain the targets). If the debate is still open at the EXE cycle, **no new tactical order is placed until the debate resolves**; the core sleeve and rule exits run as usual. A verdict reached later the same session may feed the next eligible EXE phase.
- `TEAM_ADVERSARIAL_DEBATE.md` §4.4 still shows the original 14:15 deadline; the plan v2 times above supersede it.
- Quota near its end → ORQ switches to Leve and writes a checkpoint.
- Default outcome of an inconclusive debate: **no new tactical order until resolution** (above); open orders and rule exits stand. Turnover destroys edge (D-091: break-even ~60 bp at 3× turnover), which RSK reflects in size, not in a licence to skip the daily bet (§2.8).

### 2.4 Asymmetric overrule
ORQ may break a deadlock only toward **less** risk (smaller size, or hold of the existing book where §2.8 allows it), and must record dissent. An RSK veto is accepted or escalated to the owner, never overridden for more risk. Hard rules (licences, secrets, real money, holdout) stop the debate immediately. A missing bot is skipped in Leve mode and flagged; its view is never invented. Deterministic gates always win. The owner's "PARA" creates `state/BROKER_KILL` at once; re-arming needs an explicit message.

### 2.5 Files (source of truth on disk, not in chat)
```
debate/<YYYY-MM-DD>/
  00_pacote.json            frozen day packet, including a drops manifest (id + status ok or explicit_gap)
  10_tese_QNT.json          round 0 thesis (debate/schema/thesis.schema.json); markdown drafts do not close the day
  10_tese_MAC.json          round 0 thesis, same schema, written without waiting for QNT
  20_critica_ADV.json       fresh-context critique, three lenses
  21_risco_RSK.json         size; printed line must match agent.debate.printed.print_rsk
  22_pontuavel_JUI.json     score; printed line must match print_jui
  90_veredicto.json         decision, tactical_orders, dissent
  orders_intent.json        required when the veredicto approves tactical orders; absent otherwise means no tactical orders
  status.json               COMPLETE or DEGRADED (D-126)
  DEGRADED_REASON.txt       present only when status is DEGRADED
  READY_TO_CLOSE            empty marker; the morning routine runs fan-in only if this file exists
  postmortem.md             clears the 5-losses gate (must contain the literal POSTMORTEM, ≥ 40 chars)
  ledger.jsonl              append-only; a second veredicto fingerprint is not written (D-129)
debate/catalogo_objecoes.md  objections that caught real errors (ADV maintains; OBJ-001 PEAD, OBJ-002 false independence)
debate/placar.json           per-bot Brier/calibration (JUI maintains)
debate/schema/               thesis, critique, rsk_size, jui_score, veredicto, m0_metacognition, orders_intent
```
One writer per file. Bots share the box but **not** memory or conversation; an agreement that is not in a file does not exist for the others.

### 2.6 Rehearsal already done
26 Oct 2026 ~01:10 Lisbon: offline rehearsal on "keep DECK until the monthly rebalance?" in `debate/2026-10-26/` (question → QNT thesis → ADV critique → RSK risk → JUI scorability → verdict, with hash ledger). Verdict: hold until 30 Oct, no execution. All roles were simulated by ORQ. Lessons: "hold by rule" decisions at p = 0.5 are not measurable by JUI (H-DAC-1 must handle them), and without real bots there is no independence.

---

### 2.7 Every integrated source feeds the debate (D-124)
Every source wired into `debate/<date>/00_pacote.json` must be used. Each round-0 thesis carries an **evidence ledger**: for every packet block (prices and vehicles, rates/FX, Fed and NY Fed rates, H.15 policy-path proxy, Polymarket policy odds `T:odds:polymarket:*`, CFTC TFF positioning `T:positioning:cftc_tff:*`, X narrative `T:narrative:x:*`, EX-99.1 facts and SRW/SUE baselines, BLS prints, Benzinga/GDELT news, calendar, holdings) the author states *supports / contradicts / not relevant, because …* with the cited keys. ADV must attack with the blocks the author marked as contradicting or ignored, and JUI rejects a thesis whose ledger skips a block present in the packet. Labels stay binding: Polymarket keys are prediction-market prices (not CME FedWatch), COT keys are descriptive (COT signals were rejected in D-051/D-058), X keys are attention only and never odds.

**Coverage is measured, not assumed (D-138).** `agent/debate/coverage.py` maps evidence-id prefixes to source families
(`T:odds:polymarket:` → polymarket, `T:positioning:cftc_tff:` → cftc_tff, `T:rates:nyfed:` / `T:fed:implied:nyfed` → nyfed,
`T:narrative:x:` → x_narrative, `E:news:` → news, `T:macro:bls:` → bls, `E:fed:`/`T:fed:` → fed_policy, `E:ecb:` → ecb_policy,
`T:rates:ust` → rates_ust, `T:fx:` → fx_ecb, `T:price:` → prices_iex, `T:sec:`/`E:sec:` → sec_ex99, `E:portfolio:` → holdings).
The fan-in prints, per thesis, the families it cites and the families that were `ok` in the packet but not cited, plus a
team-level list. ADV opens its attack with the team-uncited families; JUI records why each was not relevant. On 2 Nov 2026
MAC cited Polymarket, CFTC TFF and NY Fed; QNT cited Polymarket only; neither cited the ECB block or the EX-99 baselines.

### 2.8 Daily directional bet (D-125, owner t166u, 28 Oct 2026)
- QNT and MAC each propose **at least one directional, scorable tactical thesis every DAC day**: asset, direction, mechanism, cited packet keys, horizon, `pre_debate_p`, baseline and exit. "No edge" is **not** an accepted reason to abstain.
- The thesis must still be honest: the probability reflects the evidence (a `pre_debate_p` near the baseline is allowed and is sized small by RSK), nothing is invented, and the M0 gate (D-114) and every protocol brake still apply. RSK may cut size to the minimum tranche; it may not turn the daily bet into "no bet" except under the two cases below.
- **Only two exits from the daily bet:** (1) **no capital available under the brakes** (sleeve full, −3% day / −8% week brake, 5-loss postmortem, BROKER_KILL, or a deterministic gate refusal), stated with the brake id; or (2) **the existing open orders/positions are argued as the best bet**: a scorable *hold thesis* on the open book (variable, horizon, probability, baseline) that goes through the same rounds and scoring as a new thesis.
- `abstain=true` in the M0 metacognition block is valid only with `abstain_reason` set to `no_capital_under_brakes:<brake>` or `hold_thesis:<thesis id>`. JUI returns any other abstention to the author.

## 3. The daily calendar from 28 Oct 2026 (Lisbon time, US trading days)

| 28–30 Oct | From 2 Nov | Step | Who |
|---|---|---|---|
| 07:15–09:30 | same | Quiet window: daily pipeline 07:30, report; no debate, no sync | routine |
| 07:30 | 07:30 | `scripts/daily_routine.sh` (SEC contact visible via D-115) + report. With the box env on, the same run pins D-111 evidence and writes `debate/<date>/00_pacote.json` (IEX closes, news metadata, paper holdings, calendar). A later resume of that date rewrites the packet from the pinned inputs | routine (ORQ) |
| 09:00–09:25 | 09:00–09:25 | Pre-DAC intelligence slot (D-122, hardened D-137; exact steps in §10.1): ORQ saves each x connector reply verbatim (`get_posts_counts_recent` granularity=day for the five topics of `scripts/x_narrative_drop.py --print-queries`, `search_news` for the four news queries) under a scratch folder and runs `scripts/x_narrative_drop.py --as-of <date> --assemble <folder>`, then `--check`; runs `scripts/gdelt_prefetch.py --window-minutes 15` (same-day GDELT metadata cache; exit 3 = still HTTP 429, the freeze may cite a STALE cache of up to 3 days, labelled); then `scripts/dac_repack.py --as-of <date> --write` re-freezes the packet with the drop, a fresh Polymarket snapshot, CFTC TFF, NY Fed and the RSS stores | ORQ |
| 09:30 | 09:30 | Treat `debate/<date>/00_pacote.json` as frozen after the last morning resume or repack; after a scheduled decision inside the session (e.g. ECB 13:15 Lisbon) `scripts/dac_repack.py` re-freezes it (dry run first, then `--write`; the previous packet is kept as `00_pacote.prev_<stamp>.json`) and a micro-round follows; attach each role's `INJECT_<ROLE>.md` as a prior. Do not rebuild prices or news by hand | ORQ |
| 09:45–11:00 | 09:45–11:30 | Round 0 blind theses; scorability | QNT, MAC → JUI |
| 11:00–12:15 | 11:30–13:00 | Rounds 1…n until convergence (D-124): ADV attack from a fresh context (D-127), RSK size/exit, revisions. QNT and MAC do not wait on each other at round 0 (D-131) | ADV, RSK, authors |
| by 12:45 | by 13:45 | Verdict + forecast pre-registration + Decisão do dia | JUI → ORQ |
| 14:00 | 15:00 | Execution: `--dry-run` → `--submit` → reconciliation | EXE |
| ~14:15 | ~15:15 | Message 1 to the owner: full report + today's bets and why | ORQ |
| 16:45 | 17:45 | Midday cycle: **exits only** (stops, targets, daily loss limit) | EXE |
| 19:30 | 20:30 | Close cycle: flatten intraday bets, time exits, marks | EXE |
| ~19:50 | ~20:50 | Message 2: day close (each bet's result, equity vs SPY) | ORQ |
| after the verdict | after the verdict | Fan-in close (D-126, D-138): `python3 -m agent.debate.fan_in --root debate/<date> --close` writes `status.json` (COMPLETE / DEGRADED + reasons + source coverage). A DEGRADED day is reported as such in Message 1 | ORQ |
| 21:00 | 21:00 | GitHub sync (fast-forward, never force) | ORQ |
| Saturday | Saturday | Per-bot scoreboard, matured forecasts, loss post-mortems, objection catalogue review | JUI, ADV → ORQ |

The owner's report format: "Tiago, hoje a minha atenção vai para X, Y, Z", with the didactic "why", amounts in €, position review, orders to exit or add, no filler. The full daily report content goes to the chat every day.

The plan v2 adds three behavioural principles on top of the gate (pt-PT plan §12–§14): **arena** (one thesis is presented and all others try exhaustively to break it, including gaps common to everyone; the most resilient tested thesis wins), **no-impossibility posture** (assume a path may exist and try it before declaring "infeasible", logging the attempts), and **snowball learning** (each bot keeps a lesson diary from its own errors and others' critiques, critiques treated as hypotheses to test).

---

## 4. The protocols the team operates under

### 4.1 ALPACA-PAPER-002 "Crescimento Agressivo" (D-113, frozen 27 Oct evening)
File: `docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md`. Opt-in with `--protocol 002`; the script's default remains 001. Same broker book `studies/paper/broker_ALPACA-PAPER-001.jsonl`; adopting 002 appended a `protocol` record (path + SHA-256), never rewriting the 001 `open` record. Changes need a new protocol file and a new decision id — the file is never "tuned".

| Sleeve | Target | Content |
|---|---|---|
| Core | 60% | SPY 30% + QQQ 30% (frozen equal split) |
| Buybacks | 10% | H-EV3M top-25, 0.40% each (`dev_supported`) |
| DAC tactical | up to 30% | only names in `debate/<date>/orders_intent.json`, verdict approved and `rsk_ok: true` |
| Cash | rest | — |

Per tactical bet: ≤ 5% notional (oversized bets are dropped, not resized, except for the M0 scale); ≤ 0.5% of equity at risk `(ref − stop)/ref × weight`; day-trading only (flattened in the close phase); protective exit is stop-limit only, placed after the fill. Session phases (`--session-phase auto|pre_open|open|midday|close`): buys only in `pre_open`/`open`; `midday` and `close` are exit-only; `close` sends tactical targets to zero. Idempotency is per trading date **and** phase. Since D-169 each `--submit` must follow a dry-run of the same date and phase taken at most 45 minutes earlier: the submit refuses any order that dry-run did not show (or more than 10% above its qty), exits 4, and leaves the phase open for a fresh dry-run + submit.

**Why it exists.** The owner's direction on 27 Oct was maximum paper growth from 28 Oct with the new DAC architecture. Protocol 001 held ~87% cash. 002 raises market exposure through a beta core that claims no edge, keeps the only surviving signal (buybacks) small, and gives the DAC a bounded, day-only sleeve, while every 001 brake stays.

### 4.2 Brakes (all 001 brakes kept; 002 only adds)
- Kill: `state/BROKER_KILL`, non-paper account, non-allow-listed host, unexplained reconciliation mismatch, ≥ 3 rejects. Re-arm only on the owner's explicit message (remove the file, append a `rearm` record with the reason).
- Drawdown vs peak: ≤ −20% → targets halved, buys blocked; ≤ −30% → cancel, flatten, kill.
- No leverage (gross ≤ 100% and ≤ free cash), no shorts, limit entries within ±0.5% of the IEX reference, single order ≤ 10% (core/buyback buys sliced into explicit tranches), ≤ 30 orders/day, turnover ≤ 50%/day, no entries in the first/last 15 minutes (close-phase sells allowed).
- **New in 002:** −3% on the day → no new buys; −8% on the ISO week → no new buys; 5 consecutive losing sells → no new buys until a `postmortem.md` exists (and Completo mode is mandatory for the next bet).
- Dry-run reconciliation applies late fills in memory (fix for the false kill of 26 Oct, K20).

### 4.3 Metacognition M0 (D-114)
Every tactical bet carries `pre_debate_p`, `post_debate_p`, `change_reason` (required if they differ, else the order is dropped) and `new_evidence` (ids not in the blind packet). If `post > pre` and `new_evidence` is empty, the size uses the pre-debate probability: weight × pre/post. Falling confidence or new evidence → post is used. Code `agent/debate/m0.py`, schema `debate/schema/m0_metacognition.schema.json`. **No LLM sits in the gate.** M0+ (plan §11) extends this with a forensic post-mortem identifying the exact inference step that broke, distinguishing a good analogy from a wrong intuition.

### 4.4 Where else rules are defined
Protocol 001 (frozen): `docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md`. Holdout protocols: `EV3M_HOLDOUT_PROTOCOL.md`, `F2_HOLDOUT_PROTOCOL.md`. SEC box env for the morning routine: D-115 (`agent/cli.py maybe_load_box_env()`; value never printed). Day-1 commands: root `README.md` "Alpaca paper, day 1".

---

## 5. Messaging conventions between bots
- Messages are short and prefixed with the sender's code (`ORQ → QNT:`, `JUI → ORQ:`, `EXE:`). They carry file paths, not data dumps.
- Credentials never appear in messages. Numbers come from cited tool outputs or files, never from memory.
- Acknowledgements are not needed; replies are sent only when an action or a substantive result exists. Priority is set only when the receiver must act.
- Every agreement that matters is written to a file under `debate/` or `docs/`.

---

## 6. Expertise from the simulation: distil and inject

### 6.1 The honest trade-off
The lived pass (`HIST_SIM_GUIDE.md` §5.4) uses **one host brain** that plays M0, QNT, MAC, ADV, JUI and RSK in a single JSON answer per day. The six real bots do not take part day by day.

| | Host-central (used) | Real bots in the loop |
|---|---|---|
| Independence | Weak: one mind writes all roles; correlated errors | Strong: separate contexts, real disagreement |
| Throughput | ~7 s/day runner, ~30–40 s/day with host reasoning | ≥ 6 bot turns + routing per day: 1–3 min/day → 5–15 days of wall clock, plus messaging limits |
| Fragility | One process; timeouts fall back to rule | Any bot timing out stalls the day; partial days hard to replay |
| PIT hygiene | One as-of packet enforced by the runner | Each bot carries live 2026 memory that can leak into 2000 |

The key point: bots do not "learn" by living days either. They have no weight updates; their only durable learning is what is written into memory, and no context window can hold 6,997 days. In both designs the per-bot result is a **distilled playbook**. Real bots in the loop would mainly buy independent errors in the debate, not more durable knowledge per bot. What the host design gives up: a less adversarial debate signal, and role stats that measure the host *in that role*, not the specific bot. An optional hybrid is recorded for later: a sampled real-bot pass (e.g. one day per week or the ~40 hardest regime-change windows), comparing each bot's Brier with the host-in-role stats.

### 6.2 Pipeline
```bash
python3 -m scripts.historical_sim.export_role_expertise   # -> advanced_lived/expertise/<ROLE>.md + <ROLE>.json
python3 -m scripts.historical_sim.inject_role_expertise   # -> INJECT_<ROLE>.md (≤ 800 words) + EXPERTISE_INDEX.md (re-runs export)
```
Both are read-only on the run (partial trailing JSONL lines skipped, `state.json` read with retry), safe mid-run, and never touch `advanced/` unless `--root rule` is given (then only `advanced/expertise/`). Neither sends anything.

- `<ROLE>.md` sections: hard PIT rules; headline stats; Brier/hit by series (rule formula vs host-in-role); what works and failure modes (signal shapes that broke the inference, confidence bands that pay); last broken inferences and last wins; how to use. RSK adds host sizing notes; EXE covers weights, turnover and gross P&L.
- `INJECT_<ROLE>.md` for QNT, MAC, ADV, JUI, RSK and EXE: the D-126 standing rules (schemas, tool-printed numbers, fresh-context attack, fan-in / DEGRADED, Time Machine seed 19, always-bet, dreaming), then lesson lines quoted from disk. A hit rate is omitted when the file does not contain one. The brief stays within 800 words. PIT rules still apply: no post-as-of knowledge, remembered outcomes are leakage, every number comes from a packet id or a tool line.
- Stats come only from scored outcomes; no outcome picking.

### 6.3 Delivery and use
ORQ sends each `INJECT_<ROLE>.md` to the matching bot (SendToAgent), which stores it in memory and **replaces** the previous brief (versions are never stacked). Each bot confirms with a one-line receipt. At the 09:30 packet the role's brief is attached as "role experience (hist-sim, paper, leakage-flagged)" plus the "Headline stats" and "What works / failure modes" sections of the dossier; EXE also receives RSK's sizing lines. Bots cite these as **priors**, never as evidence for today's claims.

### 6.4 Delivery log
| # | Generated (Lisbon) | Days covered | Range | Highlights | Confirmed |
|---|---|---|---|---|---|
| 1 | 27 Oct ~22:20 | 438 / 6,997 | 2000-01-03 → 2001-09-05 | first dossiers; sent with priority to all six | yes |
| 2 | 27 Oct 22:42 | 690 / 6,997 | 2000-01-03 → 2002-08-23 | 1,306 scored outcomes; QNT 52.8%, MAC 50.8%, ADV 52.4% (n = 84), JUI 48.5%, RSK sign-right 46.9% (n = 842); RSK doctrine: cap 3%, ≤ 0.5% without edge, flat when p ∈ [0.49, 0.51]; ADV: shading lowers Brier | all six (EXE, JUI, QNT, MAC, RSK, ADV) confirmed #2 replacing #1 |

**Next re-syncs:** 1,000, 2,500, 5,000 and 6,997 days, then monthly. (The 500-day milestone was covered by inject #2 at 690.) `EXPERTISE_INDEX.md` records `days_covered` and `generated_at` for audit. Its own line "500 / 1000 / done" predates this schedule; this table is current.

### 6.5 Known limits of the briefs
Host-in-role, not per-bot; leakage-flagged; `us_mkt` too small (n ≈ 32) for conclusions before n ≥ 50; no news/technical/portfolio experience; ADV and RSK overrides are sparse; P&L gross of costs.

---

### 6.6 Packet v2 in the briefs (D-141)

From D-141 every `INJECT_<ROLE>.md` ends with a packet v2 section: which lived channels exist (curve, FX crosses, EFFR and FOMC target, CFTC TFF, events, coverage) and one role-specific line on how to use them. Lived days after 2005-08-31 record a `fan_in` status with the same COMPLETE/DEGRADED semantics as §9–10. The briefs are priors, not evidence. See `HIST_SIM_GUIDE.md` §7.1.

### 6.7 Base rate instead of 0.5 (D-144, D-145)

Standing rule for every role (`agent/debate/role_rules.py`, so also `STANDING_RULES.md` and every INJECT brief): without a second channel (an evidence id the base rate does not already carry) or an edge the counterfactual backtest reports as `better` (|t| >= 2, n >= 30), p(up) is the point-in-time historical base rate of the series, not 0.5 and not the author's tilt.

- **JUI.** When no thesis cites a second channel or a demonstrated edge, JUI closes M0_after at the base rate. In the lived packet the base rate is `bt:climatology`; in a live packet it is the base rate printed by the scoring tool, and when none is printed p stays at 0.5 with minimal size. JUI reports Brier per question as Brier skill score against that base rate, never one pooled Brier across easy and hard questions.
- **QNT / MAC.** A tilt away from the base rate cites the second channel or the backtest verdict.
- **ADV.** Attacks any p away from the base rate that cites neither.
- `ACTUAL_RECAL` (recalibrated actual probability) stays a backtest row until `promotion_gate` reports `better` and a decision-log entry promotes it.
- Recorded lessons are not rewritten; the rule applies forward.

### 6.8 Brier levers in the briefs and JUI scoring (D-146)

Every `INJECT_<ROLE>.md` ends with `## Brier levers (D-146)`: per-question BSS of the model-only questions (FOMC hike / cut 20d, 5-day volatility, 80% band, CPI YoY, momentum direction) and whether any direction combiner is promotable. Roles cite `bt:levers` p_use only where the tool verdict is `better`; momentum direction is `worse` and is not a sizing input. JUI scores live forecasts with `agent/evaluation/metrics.brier_skill(ps, outcomes, ref_ps)` (BSS vs the printed base rate + Murphy REL / RES / UNC), one question at a time.

### 6.9 Live model questions (D-148)

Every live day carries `model_questions` in `00_pacote.json`: Fed cut / hike within 20 observations (`fed_*_20d_pool`), 5-day realized variance above its trailing median (`ust10y_vol_5d`, `eurusd_vol_5d`) and 5-day direction (`*_dir_5d`, held at the PIT climatology while its verdict is not `better`). Evidence ids `mq:<question>:<made>`. Each forecast is appended once to `debate/model_questions/ledger.jsonl` before the debate (sha256; only when `made` is the newest observation, so the label cannot be known), settled from the refreshed cache and scored in `debate/model_questions/scoreboard.json`.

- MAC copies `mq:fed_*` p_use as its probability for a Fed move within 20 observations and deviates only with a cited evidence id newer than `made`; QNT and RSK read `mq:*_vol_5d` for the expected-move regime; ADV attacks deviations without newer evidence.
- JUI checks the ledger rows exist before the verdict, quotes `scoreboard.json` per question, and reports portfolio BSS (1 − Σ Brier_q / Σ Brier_ref_q, each question once). The raw pooled Brier is never reported as skill: the lopsided Fed questions lower it without skill.
- These questions are model-only (no host tokens). They are not DAC theses and are never pooled with the theses' Brier.

## 7. Phase status
| Phase | Status |
|---|---|
| 0 Documentation (D-106..D-108) | done 26 Oct |
| 1 Create bots + rehearsal (D-109) | bots created 26 Oct 01:05; rehearsal simulated by ORQ |
| 2 Wire to the daily routine | from 28 Oct: 09:30 DAC routine, EXE cycles, H-DAC-1 pre-registration due before the first real debate |
| 3 Post-27-Oct items | SEC env (D-115) done; DF-RATES/2, report v3 in the morning routine, Fed DDP endpoints before 9 Nov pending |
| 4 Conditional expansion | second ADV, crypto or technical bot only if H-DAC-1 shows value |

---

## 8. Evidence gaps from 28 Oct 2026 DAC r0/r1

r0/r1 abstained. That was the right call on the packet they were given. The rows below are what the freeze was missing and what a later freeze contains. They do not turn the abstain into a trade.

| Gap | What r1 could cite | Why the abstain was correct | What a later freeze contains |
|---|---|---|---|
| QNT momentum | 27 single-session IEX closes (`T:price:validated:iex`) | one print is not a path | `T:price:series:iex:<SYM>`: last 60 cached IEX sessions for holdings and for universe names that have a ticker. Fewer than 20 sessions stays a gap. The SIP cross-check is still the latest session only; the SIP series is not stored |
| MAC transmission into the FOMC | holdings, Benzinga metadata, the FOMC clock | no yield, no EURUSD, no press title inside the freeze | `T:rates:ust:*` and `T:fx:ecb:eurusd` (level, change, and a recent path) from the morning Treasury and ECB snapshots. Fed H.10/H.15 keys when `fed_ddp` returns a package. Fed/ECB press RSS titles in the calendar block after a refresh; statement bodies are not stored |
| GDELT | one attempt (`attempts=1`) | HTTP 429 or an empty list left the news gap without a retry | 5 second gate, backoff on 429, metadata only. Empty after retries stays an explicit gap |
| Calendar freshness | static FOMC (28 Oct) and ECB (29 Oct) meetings; vintage files only if they were already on disk | policy titles were not refreshed | `python scripts/refresh_dac_calendars.py --cik <CIK...>` writes BLS iCal, BEA iCal (D-139), SEC 8-K item 2.02, Fed press RSS, ECB press RSS and Eurostat iCal into the collections store (`INVEST_AGENT_COLLECT_DIR`, else `~/.local/share/invest-agent/collections`, which the packet reads when the box env is on). `--print` lists the commands and does not fetch. Not wired into `daily_routine.sh`. No third-party earnings calendar. `scripts/dac_repack.py` refreshes the Fed/ECB RSS and the BLS/BEA/Eurostat calendars before a repack (D-139) |

Still not free, and not filled by this change: prices before December 2016, dividends, official consolidated closes, non-US single names.

---

## 9. Intelligence extraction (D-126..D-132)

This project closed the silent-failure gap by refusing to mark a day COMPLETE when a role artifact or a declared data drop is missing. `python3 scripts/dac_close_day.py --root debate/<date> --close` writes `status.json`. Exit code 2 means DEGRADED.

The same text is what every role and the lived host are given:

- JSON schemas, with a retry when the text is not the schema.
- Numbers for size, score and Time Machine odds come from the tool. Prose quotes the line.
- ADV does not see the authors' chat. Three lenses, majority to JUI.
- Time Machine seed is 19. A pool under 20 full 5-minute sessions is a degraded result, not a made-up probability. The verdict can support a smaller size or a hold thesis. It does not cancel the daily directional bet.
- Dreaming (`scripts/dac_dreaming.py`, notes in `docs/proposals/DREAMING_JOB.md`) writes proposals under `docs/proposals/` or `learning/`. It does not edit prompts and it does not resume a paused hist-sim.
- QNT and MAC start together. A Python reduction of the packet (`reduce_packet`) is the shared fact sheet.
- 8-K item 2.02 and an earnings-shaped RSS title are tagged before MAC reads them.

The lived runner is not started while `studies/historical_sim/advanced_lived/control/status.json` has `phase: paused_quota`. The guard does not change that file.

Credit: day-trader-skill (MIT, Jake Schincariol 2026) for the risk-gate and session-replay methods, reimplemented here. Anthropic Managed Agents / Graph Engineering for the session-log idea only. No Yahoo and no Stooq.

The 2 Nov report (D-133) showed why a day can look complete in the packet and still fail health. Series paths are summarised in the report. Digits in a label such as H.15 carry the tool reference. Horizon words 5d, 3m and 1w do not. Polymarket weights and CFTC TFF nets are packet blocks `policy_odds` and `positioning` when the box env collected them. They are context, not a veto and not a price source.

---

## 10. Daily intelligence path, hardened (D-137, D-138, D-139)

### 10.1 Pre-DAC slot, step by step (09:00–09:25 Lisbon, US trading days)
1. `D=$(TZ=Europe/Lisbon date +%F); X=scratch/xraw/$D; mkdir -p $X`
2. For each topic in `scripts/x_narrative_drop.py --print-queries` (`fed`, `ecb`, `treasuries`, `us_equities`, `dollar`):
   call the x connector `get_posts_counts_recent(query=<printed query>, granularity="day")` and save the reply verbatim as
   `$X/counts_<topic>.json`. For each news query: `search_news(query=<q>, max_age_hours=48)` saved as
   `$X/news_<n>.json` = `{"query": "<q>", "reply": <reply>}`.
3. `.venv/bin/python scripts/x_narrative_drop.py --as-of $D --assemble $X` (drops summaries, hooks and post text; refuses
   unknown topics) then `--check --as-of $D`: exit 0 ok, 4 degraded (stale or a topic without a full UTC day), 5 missing.
4. `.venv/bin/python scripts/gdelt_prefetch.py --window-minutes 15` (one backoff cycle, 90 s pause, until a cache is
   written or the window closes; exit 3 = GDELT still HTTP 429 from the box egress).
5. `.venv/bin/python scripts/dac_repack.py --as-of $D --write` and read the printed `gaps`. From D-148 it also refreshes the
   free PIT cache (Treasury, ECB, NY Fed target), registers the `mq:*` live model questions and settles matured ones; the
   printed `model_questions` shows status, p_use per question and the portfolio BSS so far.

### 10.2 What the freeze does when a source is late
| Source | Same day | Fallback | Gap line |
|---|---|---|---|
| X narrative | newest drop retrieved ≤ cutoff | newest valid drop of the previous 3 calendar days (`STALE_DAYS`); counts stay windowed by `end ≤ cutoff` | `x_narrative: STALE drop from <day> (N day(s) old) …` |
| GDELT ArtList | live call (10 s gate, 15/30/60/120 s backoff) | same-day prefetch, then a prefetch of the previous 3 days (`GDELT_STALE_DAYS`) | `news: GDELT live HTTP 429 …; cited a STALE prefetch from <day> …` |
| Polymarket | snapshot taken first in the collection, before GDELT retries (D-139) | cached snapshot at or before the cutoff (a snapshot up to 15 min after the cutoff is used and flagged) | `polymarket: snapshot retrieved N s after the cutoff` |
| BEA / BLS / Eurostat calendars | collections store refreshed by `dac_repack.py` | last stored vintage | `calendar.<src>.status` = `unavailable` when never collected |
| CFTC TFF | weekly release visible by the release instant | previous weekly report | per-contract `as_of` in the block |
| NY Fed | latest published SOFR/EFFR ≤ cutoff | none | `nyfed: …` |

A stale source is still evidence with its age printed; a thesis may cite it and ADV may attack its age. Nothing is
back-filled by hand and no source is invented.

### 10.3 Day close
D-148: before the fan-in, `.venv/bin/python -m agent.evaluation.model_questions --as-of <date> --refresh` settles matured
`mq:*` forecasts and rewrites `debate/model_questions/scoreboard.json` (append-only ledger; idempotent).
`python3 -m agent.debate.fan_in --root debate/<date> --close` accepts the layout the live DAC writes (one ADV critique per
thesis and revision: `20_critica_ADV_<ROLE>[_r0b].json`; JUI per thesis: `22_pontuavel_JUI_<thesis_id>.json`; RSK
re-sizes `21_risco_RSK_<stamp>.json`) as well as the single canonical files. When the packet has no `drops` manifest
(packets from `day_packet` carry blocks and gaps), the manifest is derived: `ok` when the block is present,
`explicit_gap` when a gap line names it, `missing` otherwise (DEGRADED). `orders_intent.json` without `protocol` is read
as ALPACA-PAPER-002 (the only protocol that reads it); another protocol value is refused. 2 Nov 2026 closed COMPLETE
with two coverage warnings (ECB block and EX-99 baselines cited by no thesis). 28 Oct predates the JSON schemas
(markdown rounds under `archive_r*`) and is left unclosed.

## 14. D-155/D-156 operations (9 Nov 2026)

- **Tournament (D-156).** From the day the owner pastes `docs/routines_proposed/ROUTINES_D156.md` §1, the 09:30
  debate runs as a tournament under `debate/<date>/rounds/`. ORQ only relays what
  `python3 -m agent.debate.tournament next --root debate/<date>/rounds` prints. `fan_in` validates tournament days
  through the round ledger. Rules: `docs/doctrine/DAC_DOCTRINE.md` (regenerate with
  `python3 -m agent.debate.doctrine --write`; bots keep only the version pointer; INJECT_<ROLE>.md is retired).
- **Question ownership.** MAC and QNT write `12_mq_<ROLE>.json` daily (`agent.debate.ownership`).
- **Scoreboard.** `python3 -m agent.evaluation.bot_board --refresh` after the 20:30 close (JUI); manual settles only
  with `--settle-manual FID Y SOURCE`.
- **Quota reserve.** `python3 -m agent.ops.quota_reserve --usage-pct X` before discretionary work; the key-day gate
  checks the flag before holding.
- **Health.** `python3 -m agent.ops.routine_health` at 08:25, 14:05, 21:10; `python3 -m agent.broker.exec_quality`
  after each broker cycle.
- **ML overnight.** `scripts/ml_nightly.py` at 23:30 Sun–Thu; the 07:30 routine runs without RF/XGB when the
  precompute is absent and publishes a "pendente" report on exit 10.
