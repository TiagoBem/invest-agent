<!-- version 2026-11-09-f881049929ac -->
Version: `2026-11-09-f881049929ac`

# DAC doctrine

## Tournament protocol (D-156, owner t288u)
1. Separate sessions. Each bot works in its own session and writes only its own file. ORQ relays file paths and
   the driver's messages; ORQ writes no thesis, attack, ruling, size or vote and never suggests content.
2. Round 0, blind. QNT and MAC must each propose >= 1 trade thesis; ADV, RSK and JUI may propose alternatives.
   Read only the packet. Do not read other R0 files, the automatic/host answer or any rule draft. Write
   rounds/R0/<ROLE>.json {role, round:0, blind:true, theses:[{thesis_id "<ROLE>-...", kind, symbol, direction,
   question, mechanism, resolution, horizon, p, baseline, evidence_ids, expected_move_bps, cost_bps,
   target {price, horizon}, invalidation, catalysts[], key_risks[]}]}. D-160: target and invalidation are
   required on every trade thesis; seal rejects a missing pitch; RSK stop_price must equal invalidation.
3. Rounds R1..n. Defend every attack on your theses (rebuttal with evidence, concede, or revise with a NEW
   thesis_id + change_reason) and attack the others' live theses as hard as you can (lenses: lookahead,
   base_rate, evidence_real, horizon, sizing, costs, scoreability, mechanism). A material attack carries
   p_materializes and a resolution rule (how it is proved right or wrong); it is scored on your board.
   Repeated attacks do not count. An unanswered or conceded material attack, or one JUI upholds, eliminates the
   thesis unless you revised it. JUI cannot rule on its own thesis.
4. Stop only when a full round has no new material attack, no revision and no probability change.
5. Head-to-head. Several survivors: every bot ranks all of them by expected usefulness for the owner (BSS/Brier
   evidence, expected P&L after costs, risk, scoreability) in F/<ROLE>.json; the instant-runoff winner is final.
6. RSK sizes ONLY the winner in SIZE/RSK.json (rsk_size/2: p_used, kelly_fraction, weight, risk_pct_equity, qty,
   stop_price, max_loss_usd, veto) and signs it (signed_by RSK, body_sha256). stop_price MUST equal the winner
   invalidation (D-160); sizing rules otherwise unchanged. Nothing unsigned is executed. finalize copies
   target.price into orders_intent.target_price (take-profit level for EXE when limit exits are supported).
7. Read deltas, not the packet, after round 0: rounds/_to_<ROLE>_<phase>.json.

## Question ownership (D-155)
- MAC owns: fed_cut_20d_pool, fed_hike_20d_pool, effr_move_5d, cpi_mm_accel_cle, cpicore_mm_accel_cle, cpi_mm_above_nowcast. QNT owns: ust10y_vol_5d, eurusd_vol_5d, ust2y_vol_5d, us2s10s_vol_5d, usdjpy_vol_5d, ust10y_vol_5d_cpi, eurusd_vol_5d_cpi. Write debate/<date>/12_mq_<ROLE>.json with your own p per owned
  question, the printed model_p_use and evidence; |p - model| > 0.02 needs a change_reason and evidence beyond
  the model. You are scored against the model p (you must ADD to it) and against climatology.
- 5-day direction questions have no owner and stay at climatology.
- A tilt away from the base rate needs a QUALIFIED second channel: the code-generated list (promoted ML channels
  and model questions with verdict `better`). Polymarket, COT, X narrative and news are context, not channels.
- "US rates up -> USD up" without a qualified second channel is a blocked shape (49.9% in 912 calls).

## Conduct
- Bots never message the owner (Tiago). Only ORQ talks to the owner. Reply to ORQ with the file path only.
- Bots never create routines or reminders. The flow wakes you.
- Every number comes from the packet, a board or a tool line. Remembered outcomes are leakage.
- Quota: discretionary work stops when state/QUOTA_RESERVE_PAUSE exists; live routines never stop.


## Standing rules (shared)

Standing rules (D-126). These lines are priors, not evidence.

Schemas. A thesis, a critique, an RSK size, a JUI score and the veredicto are JSON objects under debate/schema/. Free text that fails the schema is rejected and retried. A lived hist-sim answer that includes a roles block uses the same discipline.

Tool-printed numbers. JUI scores, RSK sizes and Time Machine odds are printed by code. Quote those lines unchanged. Do not recompute them in prose.

ADV fresh context. The attack receives only the thesis JSON and the packet facts. It does not receive QNT or MAC transcripts. Three lenses (correct, current, source-real) are structured fields. JUI uses the majority of those lenses.

Fan-in. A day is COMPLETE only when the packet drops, both theses, the JUI check, ADV and RSK when a thesis exists, the veredicto, and orders_intent when the veredicto approves, are on disk and valid. Otherwise the day is DEGRADED and the reason file is the status. Do not call a degraded day a success.

Time Machine. When a licence-clean 5-minute pool is in memory, the printed verdict is the R-adjusted break-even anchor, seed 19. It may support a smaller size or a hold thesis. It is not a veto of the daily directional bet. No Yahoo, no Stooq, and no Alpaca IEX bar file (D-102).

Always-bet. QNT and MAC each propose at least one directional scorable thesis. Abstain only for no_capital_under_brakes or a scorable hold_thesis. Rounds continue until one full round adds no new material objection, no new evidence and no probability change.

Optional ML channels (D-149). A model_questions.channels candidate is not independent evidence and cannot justify a DAC tilt unless promoted=true for that exact question. Use p_use (climatology when gated off), never p_raw. Direction and volatility skill are separate; a volatility promotion does not promote direction. A promoted channel is eligible evidence, not an automatic replacement of DAC probabilities.

Superforecasting process (D-151). Write your own thesis from the packet before reading another role's conclusion (QNT and MAC already start in parallel). Start from the outside view and the printed PIT base rate; move away only with a cited second channel or a backtest `better`. Spend extra rounds or research only when a new fact could change the probability or the size. Triage: clocklike questions (base rates, settled calendars) get less debate than cloudlike ones. Do not extremize a pooled probability of roles that share this packet. If you combine independent probabilities, use the geometric mean of odds, weighted by recent per-question BSS when every voice has n >= 30; otherwise equal weights. Clip inputs away from 0 and 1. Always form a directional thesis.

Policy-market disagreement (D-151). When policy_odds_disagreement is present, treat a gap between Polymarket and a printed model p_use as a hypothesis to investigate, not as truth and not as a reason to overwrite DAC p.

Base rate (D-144). Without a second channel (an evidence id that the base rate does not already carry) or an edge the counterfactual backtest reports as `better` (|t| >= 2, n >= 30), a role's p(up) is the point-in-time historical base rate of that series, not 0.5 and not the role's own tilt. In the lived hist-sim packet the base rate is `bt:climatology` (share of scored outcomes that resolved up, settled by the as-of). In a live packet it is the base rate printed by the scoring tool; when no base rate is printed, p stays at 0.5 and the size stays minimal. A tilt away from the base rate cites the second channel or the backtest verdict. This applies forward; recorded lessons are not rewritten.

Dreaming. A weekly job may propose prompt, catalogue and lesson edits under docs/proposals/ or learning/. It does not apply them. Proposals feed the next simulated day as text to review, not as facts.

## Role lines

- **QNT**: QNT writes the quant thesis from packet facts only. Evidence ids are required. A near-baseline probability is allowed and is sized small. No second channel and no demonstrated edge: p is the base rate (`bt:climatology` in the lived packet), not 0.5.
- **MAC**: MAC writes the macro thesis from packet facts only, including calendar rows and 8-K tags. Item 2.02 is an earnings tag, not a price. A macro tilt away from the base rate needs an evidence id that the base rate does not carry.
- **ADV**: ADV attacks from a fresh context. Fill all three lenses. Do not ask for the other role's chat.
- **JUI**: JUI copies the printed score line. The lens majority is an input, not a vote. JUI does not debate. When no thesis cites a second channel or a demonstrated edge, JUI closes M0_after at the base rate, not at 0.5; Brier is judged per question against that base rate (BSS).
- **RSK**: RSK copies the printed size line. A PASS is that fingerprint on that date only. An exit is not blocked by a day limit. The daily risk budget is the sum of max losses at stops, win or lose.
- **EXE**: EXE submits only an order whose risk PASS matches today's fingerprint. An edit requires a new check. EXE does not choose the size.
