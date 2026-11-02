# Hist-sim avançado DAC + M0 — living design (27 Oct 2026, night)

**Status:** APPROVED by Tiago (t77u) — run in background; learning usable mid-run.
**Code:** `scripts/historical_sim/advanced.py` (runner), `advanced_debate_host.py` (roles), `read_lessons.py` (reader).
**Outputs:** `studies/historical_sim/advanced/` — the weekly 1979→2026 ledger (`studies/historical_sim/ledger.jsonl`, PR #2) is untouched.

## Decision
- Cadence: **daily (US weekdays)**, as-of forced forward the moment a day finishes — no wall-clock pauses.
- Start **2000-01-03** (first US session of 2000) → **2026-10-27**, then `--follow`: every 6 h re-run the free
  `prepare` (Treasury, ECB, BLS, JKP) and advance day by day into live dates (as-of 21:00 UTC never in the future).
- As-of instant: 21:00 UTC on the session day (reused `clock.as_of_dt`); visibility via `corpus.visible_points`
  (publication time ≤ as-of). Clock refuses to stall or move back (`LeakageError`).
- Lived pass (PR #3 reader, D-134): the paper routine reads lessons mid-run; `root=auto` prefers the lived lesson of a day
  (`studies/historical_sim/advanced_lived/`) and otherwise the `rule_dac_v1` lesson. The lived pass never writes `advanced/`.
  The lived tree has one writer at a time (`control.assert_single_writer`): today the host-queue runner
  (`advanced.py --out-dir studies/historical_sim/advanced_lived --host-queue ...`). The PR #3 file-queue runner
  (`run_advanced.sh` / `advanced_batch.py`) needs its own `--studies-dir`; see `docs/HIST_SIM_GUIDE.md` §6.

## Daily DAC (short, competitive) + M0
Targets (each settles only when its next print is published):
| Target | Series (real, free) | Settles |
|---|---|---|
| `ust10y` | US Treasury par 10y daily (from 1990) | next published print (T+1 00:00 ET) |
| `eurusd` | ECB reference rate (from 1999) | next print (16:00 CET) |
| `us_mkt` | JKP US market excess, monthly | next monthly print; predicted when a new month appears |

Roles per target, per day:
1. **M0 pre (BASE)** — blind base rate: Laplace up-rate of the last 250 visible prints. Stated before debate.
2. **QNT** proposes — 20-print momentum z (12m momentum for `us_mkt`).
3. **MAC** proposes — CPI-yoy 3m delta + 5-print reversion (10y); US-10y 20-print z → USD (EURUSD); 10y 3m change (equity).
4. **ADV** attacks — shrinks each proposer toward 0.5 by its own scored record (binomial z of hit rate; n<30 → ½;
   last-20 hit <0.40 → regime-break discount). Uses only outcomes already revealed by the as-of.
5. **JUI** — scoreability (target printed within 7 days, outcome will be published) and Hedge-weighted verdict
   (weights = exp(−2·Δ decayed log-loss) over scored outcomes only). Verdict = **M0 post p**.
6. **RSK** — size = clip(½·(p−0.5), ±3%) exploratory cap; halves at drawdown < −10%; 0 when |edge| < 1pp or unscoreable.
7. **Settlement + metacognition** — on reveal: Brier pre vs post, per-role hit stats, P&L (10y: duration-8 proxy;
   FX: spot return; equity: monthly excess). Each settled call carries a `broken_inference_note`: which role
   pushed the wrong way (or "debate beat base").

## Brains
- `rule_dac_v1` (default): deterministic role functions on the packet only → `parametric_leakage_risk: false`.
- `host`: if `--host-queue DIR --host-wait S` is set, each day's packet + rule draft is written to
  `DIR/requests/<id>.json` (HostSessionProvider protocol); an LLM/Grok Bot host answers in `responses/<id>.json`
  with `{targets:{S:{m0_after, weight, roles, adv_attack}}, lesson}`. Every host answer is flagged
  `parametric_leakage_risk: true` (a 2026 model knows what happened). No response → rule brain (fail-closed, no
  fabricated transcript). Day 2000-01-03 was answered by the host as a protocol proof.
- Cloud agent bc-277a7cf3 (FileDebateProvider + advanced daily CLI): when it lands, plug it as `--host-queue`
  provider or replace `_host_debate`; outputs contract above stays.

## Files
- `decisions.jsonl` — per day: targets {m0_before, m0_after, weight, scoreable}, brain, nav.
- `lessons.jsonl` — per day (`record_type: day`): as_of, roles, jui, m0_before/after, rsk_weight, settled
  (with broken-inference notes), lesson, gaps, leakage flag; per month `record_type: consolidated`: calibration
  pre/post Brier, per-role hit / last-50 / Hedge weight, one-line lesson.
- `progress_advanced.json` — phase (`running` / `following_live` / `done`), days_done/total, s/day, ETA, Brier, NAV, pid.
- `state.json` — checkpoint after every day; on restart, jsonl lines after `last_day` are dropped then resumed.

## Mid-run use
Morning ORQ: `python3 -m scripts.historical_sim.read_lessons --n 5` (see DAILY_ROUTINE_RUNBOOK §2b).

## Honest limits
- **No LLM provider on the box.** The daily debate is rule-based roles, so the full 2000→2026 pass takes
  **seconds–minutes**, not the 19–56 h estimated for LLM debates at 10–30 s/day. Those hours only apply when a
  host/LLM answers each day via the queue.
- No news (GDELT not loaded locally), no daily equity or single-stock bars before IEX (2016-12-12, not loaded).
- Paper experience only. Brier ≈ 0.25 on daily signs = near coin flip; this is experience, not evidence of edge.
