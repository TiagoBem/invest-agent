# NEXT AGENT HANDOFF: read this first

> **Hub (27 Oct 2026):** `PROJECT_CONTEXT.md` is now the single entry point and links the onboarding set (`DAC_OPERATIONS.md`, `HIST_SIM_GUIDE.md`, `OPERATIONS_ROUTINES_AND_CONTINUITY.md`). This page remains the verbatim source of the standing rules.

**Every new agent, chat or model starts here, before touching anything.** Then read `CURRENT_STATE.md` and `KNOWN_FAILURES_AND_LESSONS.md`. The full vision is in `PROJECT_MASTER_PLAN.md`. Reading order: `docs/README.md`. Updated 27 Oct 2026 evening (Lisbon) for the 28 Oct paper open.

## 3 Nov 2026 morning: first live day of the Brier questions (D-148)

- **Pré-DAC 09:00 Lisbon:** steps in `DAC_OPERATIONS.md` §10.1. Step 5 `.venv/bin/python scripts/dac_repack.py --as-of $D --write` now refreshes the free PIT cache (Treasury, ECB, NY Fed target), writes `model_questions` into `00_pacote.json` (ids `mq:<question>:<made>`), appends new forecasts to `debate/model_questions/ledger.jsonl` and settles matured ones. Check the printed `model_questions.status` = `ok` and `p_use` per question. `scripts/daily_routine.sh` and the daily pipeline do the same on box runs.
- **Already registered (2 Nov 21:13 Lisbon, as_of 2026-11-03):** fed_cut_20d_pool p_use 0.037 (climatology 0.097; no scheduled FOMC decision within 20 weekdays of 30 Oct; next 9 Dec), fed_hike_20d_pool 0.147, ust10y_vol_5d 0.711, eurusd_vol_5d 0.459, ust10y_dir_5d 0.461 and eurusd_dir_5d 0.503 (both climatology). The morning refresh adds rows for newer observations; the ledger is idempotent per question and made-day.
- **DAC:** MAC / QNT / RSK / ADV / JUI use the packet block as in `DAC_OPERATIONS.md` §6.9 (INJECT briefs regenerated with `## Live model questions (D-148)`; deliver them to the six bots). JUI reports per-question BSS and the portfolio BSS from `debate/model_questions/scoreboard.json`, never a pooled Brier. The first 5-observation labels settle about 9-10 Nov, the 20-observation Fed labels about 1 Dec.
- **Close:** `.venv/bin/python -m agent.evaluation.model_questions --as-of $D --refresh` before `fan_in --close`. EXE close phase uses D-147 (protective stops cancelled before the tactical flatten).
- **Unchanged:** hist-sim `paused_quota` at 1618 days (last 2006-03-15) until Tiago's reset on 8 Nov; `state/BROKER_KILL` rules; GitHub push only through the 21:00 sync.
- Suite: 629 OK (7 skipped) on 2 Nov evening.

## 2 Nov 2026 evening (state after D-134..D-140)

- Private `main` carries PR #3 (D-134). GitHub `main` = `1fb6de5` plus later exports; the 21:00 sync is unblocked. Never force-push.
- Lived hist-sim: `paused_quota` (D-142 batch checkpoint), 1,521/6,997 days, last day 2005-10-31; resume authorised by Tiago (t222u) in host-drain batches up to ~85% weekly usage. Further batches need no new OK while usage < ~82% (t222u); never run the runner without a live host drain. Two runners exist; one writer per lived directory (`control.assert_single_writer`). Pre-resume enrichment is done (D-141): before the first resumed day run `python3 -m scripts.historical_sim.prepare_pit`; host drain uses `host_peek.py --rules` once, then `host_peek.py` → `host_answer.py --require-roles` (roles block + evidence ids). Steps: `docs/HIST_SIM_GUIDE.md` §7.1.
- Suite: 545 tests OK (7 skipped) on 2 Nov.
- Pre-DAC 09:00 and DAC close steps: `DAC_OPERATIONS.md` §10. The routine prompts still need these steps (owner's agent edits routines).
- Open gaps: Time Machine pool (G-22), GDELT HTTP 429 from the box egress (G-21), dreaming routine not enabled, 29–30 Oct missing (D-140). Audit: `proposals/AUDIT_D126_D133_2026-11-02.md`.
- `state/BROKER_KILL` and re-arm rules are unchanged: re-arm only on Tiago's explicit message.

## 28 Oct 2026 morning (operators)

Paper only. No live host. D-113, D-114 and D-115 are **APPROVED** by Tiago, voice, 27 Oct evening, for inclusion. Nothing else was approved that evening.

1. Daily report (SEC contact): `scripts/daily_routine.sh` (box env is on; `--no-box-env` keeps the old fail-closed behaviour). The address is read from `/home/box/.config/invest-agent/env` when that file exists. The value is never printed.
2. Alpaca paper, protocol 002, **dry-run first** (writes nothing), read the plan, then submit:
   ```bash
   .venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --dry-run
   .venv/bin/python scripts/alpaca_daily_cycle.py --protocol 002 --submit
   ```
   Later the same US session, exits only: `--session-phase midday` then `--session-phase close` (close flattens the tactical sleeve). Details: root `README.md` and `docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md`.
3. Tactical bets exist only if `debate/<Lisbon date>/orders_intent.json` is present and valid. M0: if confidence rose with no new evidence, size off the pre-debate probability (`agent/debate/m0.py`).

## Mission [chat, handoff]
Build Tiago Bem's personal AI investment research agent, the "Crystal Ball":
- global, multi-asset analysis (fundamental + technical + macro);
- a daily report in pt-PT that explains its reasoning and teaches;
- forecasts registered before outcomes;
- continuous learning without weight updates;
- paper trading first; real money only with Tiago's explicit approval.

Ambition is maximal. **Status claims are evidence-only.**

## Standing rules (verbatim, from Tiago)
"no push, no RayaBrand/Raya Culture, private TiagoBem/invest-agent only, no paid services/subscriptions/emails without approval, no real trades, credentials only in approved secret storage, pilot untouched, no destructive deletes without showing location/content, FRED excluded, GDELT metadata only, Tiingo not to be used, AV technical tests only, pt-PT with Tiago"

Also in force [repo]:
- quiet window 07:15–09:30 Lisbon (pilot plus daily run);
- daily path: the 21–27 Oct freeze has ended for D-113 (protocol 002, opt-in), D-114 (M0) and D-115 (SEC box env) only;
- new research goes in new modules (D-032);
- never re-tune a rejected spec on the same data;
- the locked holdout is opened once, under a frozen protocol;
- no secrets in docs.

## Alpaca PAPER account (since 21 Oct 2026, t20u; D-101..D-104)
- Tiago's instruction: invest the Alpaca **paper** account autonomously from the daily reports, aiming at maximum growth. Paper money only; no real-money path exists in the code (host allow-list, `PA…` account assertion).
- Daily: `.venv/bin/python scripts/alpaca_daily_cycle.py --submit` (weekdays ~15:00 Lisbon, a routine created by the parent). `--dry-run` (the default) is read-only and writes nothing. Re-runs on the same trading date and session phase only sync, reconcile and mark (idempotent).
- Keys: only `~/.config/invest-agent/alpaca_paper.env` (0600). Never print, log or commit them; the publication gate scans their values.
- Kill: `state/BROKER_KILL` (create it if Tiago writes "PARA"); automatic on −30% drawdown, reconciliation mismatch, ≥ 3 rejects. Re-arm only on Tiago's explicit message: remove the file and append a `rearm` record with the reason.
- Ledger: `studies/paper/broker_ALPACA-PAPER-001.jsonl` (hash-chained; never edit). Summaries: `reports/alpaca_paper/<date>.md`. Protocol: `docs/protocols/ALPACA_PAPER_001_BASKET_SUBSET.md` (frozen).
- Alpaca market data: in-memory only (D-102). Do not cache it to disk or publish series.
- Report v3 is not in the 07:30 routine before 28 Oct, so the targets stay those of 21 Oct until then (buyback top-25, SPY, QQQ, ETH).

## Multi-bot team and adversarial debate (since 26 Oct 2026, t25u; D-106..D-108)
- Tiago asked for one Grok Bot per role, debating each other ("advogado do diabo") until a thesis nobody can refute, orchestrated by this bot; cost accepted. Spec: **`docs/TEAM_ADVERSARIAL_DEBATE.md`** (pt-PT).
- Roster: ORQ (this bot, only git writer), ADV Devil's Advocate, RSK Risk Guardian (veto), QNT Quant & Research, MAC Macro & Events, JUI Calibration Judge, EXE Paper Executor (Alpaca paper only).
- Status: Phase 0 (docs) done; **Phase 1 (CreateAgent) not done until the "Equipa (bots criados)" section of that doc lists the bots**. If resuming after a quota failure, follow its §7 checklist and never create duplicate bots.

## Paths
| What | Where |
|---|---|
| Product repo | `/workspace/invest-agent` (this repo; Python venv `.venv`) |
| Pilot (DO NOT TOUCH) | `/workspace/invest-research` |
| Research notes, drafts, evidence (outside the repo) | `/workspace/research-notes/` (`drafts/`, `_evidence_2026-10-21/`, `chat_history/`) |
| Recovered ChatGPT chats (personal info; never copy into the repo) | `/workspace/research-notes/chat_history/` (`manifest.json` holds the sha256 values) |
| Original handoff | `/workspace/investment-handoff/cursor_investment_agent_handoff.zip` |
| Data caches outside the repo | `/workspace/data-cache/` (e.g. `cftc`) |
| Local settings (secrets) | `~/.config/invest-agent/env` (600). AV key only in the platform secret store. **Never print keys** |

## Publication (standing sync, D-085)
Tiago (t16u, 21 Oct 10:51) gave standing permission to keep private `TiagoBem/invest-agent` up to date with the full system and all intelligence. **After every work session run:**
```bash
scripts/sync_github.sh
# or, to also commit pending work-session changes with a detailed message:
scripts/sync_github.sh -m "$(cat <<'MSG'
Detailed subject

Body covering what changed, why, and what was verified.
MSG
)"
```
The script refuses (and pushes nothing) inside the 07:15–09:30 quiet window, while a daily lock is held, if any gate fails, if the remote is not private / not owned by user TiagoBem, or if the push would not be a fast-forward. Never force (except the one-off D-110 history rewrite already done). Never print tokens. Commit author is always `Tiago Bem (git author; GitHub noreply)`; subjects are conventional one-liners — never title a commit `Sanitised export…` (D-110). Not wired into the daily routine before 27 Oct. Rules and exclusions: D-085, `reports/publication_audit_2026-10-21.md`, `PUBLISH_PLAN.md`.

## Experiments and calendar in progress
- **Pilot**: 20–26 Oct 2026, 07:30 Lisbon (D-001).
- **Daily routine test week**: 21–27 Oct 2026, 07:30 Lisbon. Unattended; do not change its behaviour.
- **First prospective forecasts mature**: 19/20 Nov 2026 (DF-RATES/1, DF-FX/1). Score them vs baselines; this is the first prospective evidence.
- **F2 prospective batch `F2P-2026-10-21`** (D-090): 2,830 frozen-model revenue forecasts in `studies/forecasts/f2_prospective.jsonl`, registered before the filings. Calendar-Q3 10-Qs arrive ~9–16 Nov 2026 (+5 days with an NT filing); fiscal-Q4 10-Ks through late Dec. On each new SEC bulk vintage run `scripts/f2_prospective_score.py --facts <zip>` (outcomes filed on/before 21 Oct are void); the final verdict uses the 2027-01-15 vintage (H-SF2P-OLS).
- **Locked holdout window**: 2024-10..2026-09. F2 was opened once on 21 Oct (PASS, accuracy only, `a3670fc`). Every other hypothesis remains sealed.
- **After 27 Oct**: wire daily report v2 (D-054); a rehearsal with `SEC_CONTACT_EMAIL` visible to the routine (K7; prepared patch `patches/D-072_sec_daily_env_after_2026-10-27.patch`, not applied); GDELT stays out of the daily run unless Tiago decides otherwise (D-030).
- **Advanced historical sim (D-116H, D-117H; integrated D-134)**: `advanced_lived/` is host-queue owned and `paused_quota`; the file-queue runner needs `--studies-dir` elsewhere and both refuse while paused. do not rewrite `studies/historical_sim/ledger.jsonl`, `progress.json`, or anything under `studies/historical_sim/advanced/` (rule_dac_v1). Lived loop, only while a responder is writing `studies/historical_sim/advanced_lived/debate_queue/<date>/response.json`: `HIST_SIM_DEBATE_WAIT=180 bash scripts/historical_sim/run_advanced.sh`. Use 120–300s for a max-reasoning host. `--retry-timeouts` reopens timeout/malformed days and still skips `ok`. Paper routine: `lessons_for_paper(root="auto")` or `python3 -m scripts.historical_sim.read_lessons --kind day --root auto`. Details: `docs/proposals/HISTORICAL_SIM_ADVANCED_2026-10-27.md`.

## Priorities (in order)
1. Keep the test week and pilot clean; read the daily reports for anomalies.
2. Prices: a FREE licensed path now exists (D-095, `FREE_PRICE_DATA.md`): IEX HIST daily bars in `/workspace/data-cache/iex/daily` (`agent/prices/iex_hist.py`, `scripts/iex_hist_build.py`), SEC FTD closes, Binance Vision, Fed DDP. Gaps: pre-2016, dividends, non-US single stocks (EODHD/Sharadar/Alpaca = Tiago's decisions).
3. H-EV3M (buybacks) is the only price-based survivor (D-098). Next: Tiago authorises (or not) the one-shot holdout under `docs/protocols/EV3M_HOLDOUT_PROTOCOL.md`; meanwhile the paper basket in report v3 accumulates prospective months.
4. After 27 Oct: wire report v3 (`scripts/daily_report_v3.py --apply-ledger`) into the routine only with Tiago's OK on paper limits; add a monthly basket rebalance step.
5. Score the F2 prospective batch as filings arrive (D-090). Then H-IND-LEAD, H-F2-CONF, H-F2-CROSS (SEC-only), pre-registered with PBO.
6. Fed DDP builder retires the week of 9 Nov 2026: re-check `agent/adapters/fed_ddp.py` URLs before then.

## Verification commands
```bash
cd /workspace/invest-agent
.venv/bin/python -m unittest discover -s tests -t .      # full offline suite
.venv/bin/python scripts/docs_ledger.py --check          # ledger current, hypotheses covered, status levels valid
.venv/bin/python scripts/capability_matrix.py --check    # matrix generated from capabilities.json
.venv/bin/python scripts/build_publication.py --out /tmp/pubcheck   # local sanitised build + secret scan (never push without approval)
git status --short   # daily artefacts (daily/, registry/, learning/, data/snapshots/) belong to the routine: do not stage them by hand
```
After adding registry records, run `scripts/docs_ledger.py` and commit the ledger together with the registry.

## Open questions for Tiago
- Open the H-EV3M holdout once (protocol frozen)? Low power: a fail is likely even if the effect is real but small.
- Free Alpaca account (his sign-up) for SIP closes + dividends from 2016? Pay EODHD ($19.99/mo) or Sharadar ($39/mo) for pre-2016/dividends/global?
- Paper limits for report v3 (default €10,000; caps 20/5/3%, 15% exploratory total, −20% brake).
- Send the EODHD / Sharadar / Ken French emails? (drafts in `research-notes/drafts/`)
- Risk limits and the amount for any real-money phase.
- Policy for CC BY / open-licence AI use (D-025).
- Rotate the Alpha Vantage key that was pasted in a chat? (K15)

## Recommended next step
Do no work in the daily path until 27 Oct. F2-prospective is registered (D-090). Next research step: pre-register **H-IND-LEAD**, i.e. whether early filers' revenue surprises within an industry predict late filers' surprises. It uses SEC data only and is independent of the mined factor/macro data. Factor timing is closed (D-091).

## Carrying context to a new chat or agent
Give it one line: "Read `/workspace/invest-agent/docs/NEXT_AGENT_HANDOFF.md` first, then `docs/README.md` order." For a chat outside the box, attach `NEXT_AGENT_HANDOFF.md`, `CURRENT_STATE.md` and `PROJECT_MASTER_PLAN.md`. They are self-contained.
