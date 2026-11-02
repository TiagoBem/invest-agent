# Changelog

Curated by day; the authoritative list is `git log`. Times are Europe/Lisbon. Decisions are in `DECISION_LOG.md`, experiment records in `EXPERIMENT_LEDGER.md`. [repo]

## 2 Nov 2026
- **D-141, lived hist-sim prepared for the resume (clock still `paused_quota`).** New days get packet v2: Treasury curve, ECB FX crosses, NY Fed EFFR and FOMC target, CFTC TFF positioning (from 2006-06), GDELT when loaded, release events, per-channel coverage and evidence ids (`prepare_pit.py`, `pit_context.py`). Publication times follow a stricter federal calendar, including COT holiday shifts and shutdown catch-ups (`us_calendar.py`). Prompt `dac-m0-daily-2` asks for the D-126 roles block; every new day records `fan_in` COMPLETE or DEGRADED; a failed roles block no longer discards the host answer. `host_peek` skips the stale 2005-09-01 v1 request; `host_answer --require-roles`. INJECT briefs regenerated with a packet v2 section; dreaming reads lived lessons. Gap matrix: `docs/proposals/HIST_SIM_PRE_RESUME_ENRICHMENT_2026-11-02.md`.
- **D-139, BEA calendar and earlier Polymarket snapshot.** New `bea_release_calendar` collector (public-domain ICS, dates and titles only) feeds `calendar.bea` in the DAC packet and the upcoming-events list (GDP, Personal Income and Outlays, trade). `dac_repack` refreshes the BLS/BEA/Eurostat calendars. The Polymarket snapshot is taken first in the morning collection, so it sits seconds after the cutoff instead of about a minute. XOM resolves via the cover-page fallback; WBA (private) stays a named gap.
- **D-138, DAC fan-in closes real days.** The fan-in accepts the file names the hosts write, derives drops from the packet when there is no manifest, adds a coverage block and appends the verdict to the session log. 2 Nov closed COMPLETE (coverage warnings: `ecb_policy`, `sec_ex99`). Audit of D-126..D-133: `docs/proposals/AUDIT_D126_D133_2026-11-02.md`.
- **D-137, daily intelligence path.** `x_narrative_drop.py --print-queries/--assemble/--check`, labelled stale X and GDELT caches (3-day lookback, never after the cutoff), `gdelt_prefetch.py --window-minutes`.
- **D-136, export gates.** iCal UIDs allowlisted by exact shape, the rule-baseline lessons file keeps its place on GitHub (per-path size override), export-tree tests degrade without studies data. GitHub `main` fast-forwarded `4a7bac6..1fb6de5` at 17:47 Lisbon.
- **D-140.** 29–30 Oct have no runs and are not back-filled (point-in-time).
- **D-134, PR #3 integrated into private `main`.** The file-queue lived runner (`advanced_batch.py`, `run_advanced.sh`, `cli.py --mode advanced`, NYSE sessions, hash-chained ledger, `--retry-timeouts`) and the per-day lesson reader now live beside the host-queue runner (`advanced.py --out-dir`). Both refuse `control/status.json` `paused_quota` without touching it, and a lived directory has one writer (`control.assert_single_writer`). `read_lessons --root lived|rule` remain aliases. PR #3's decisions are D-116H/D-117H. Resolution table: `docs/HIST_SIM_GUIDE.md` §6. The lived pass stays paused.
- **D-135, suite green.** Days pinned before D-111 rebuild under bundle profile v1, so the 20 Oct neutrality and replay guards pass; the opportunities test no longer depends on the calendar date.
- **D-133.** The daily report no longer prints a full IEX close path, and it cites digits in labels such as H.15. Horizon tokens 5d, 3m and 1w are exempt, as 3y and 10y already were. The morning run fills IEX HIST forward from the last cached session through the last completed US session before the as-of. An empty cache is not backfilled, and the pcap is not stored. Polymarket derived bucket weights and CFTC TFF nets enter the macro and positioning sections and `debate/<date>/00_pacote.json` on a box-env run. The 2 Nov report stayed on 2026-10-27 because the pipeline only read days already on disk and then pinned that list.

## 1 Nov 2026
- **D-126..D-132, intelligence extraction.** A DAC day closes COMPLETE only when the packet drops, both theses, the JUI check, ADV and RSK when a thesis exists, the veredicto, and `orders_intent.json` when approved, are valid JSON. Otherwise the day is DEGRADED with a reason file. Role schemas reject free text. ADV sees the thesis and packet facts, not the other chat. RSK, JUI and the Time Machine print canonical lines. The risk gate fingerprints an order for that day only, refuses a stale quote, does not block an exit on a day limit, checks a batch as if filled, and sums stop-losses into the daily budget. Fills and the veredicto do not double-book. The Time Machine resamples in-memory 5-minute sessions (seed 19) and degrades when the pool is short; it does not call Yahoo or Stooq and does not store Alpaca IEX bars. QNT and MAC are dispatched together. A weekly dreaming job writes proposals only. 8-K item 2.02 and matching RSS titles are tagged earnings. Every role inject, including the lived host, carries the same rules. `run_advanced` refuses `paused_quota` and does not rewrite `status.json`. The lived runner is not started. Methods from day-trader-skill are reimplemented under MIT (Jake Schincariol 2026). Managed Agents / Graph Engineering contributed the session-log idea only.

## 28 Oct 2026
- **Alpaca paper report: account vs SPY (D-119).** Every cycle report (`reports/alpaca_paper/<date>.md`) gains a `vs SPY` line with two windows, `since_start` (base: SPY close 21 Oct, account start equity) and `since_prior_close` (base: previous 16:00 ET close, account `last_equity`), each with account return, SPY return and excess in percentage points. SPY from Alpaca IEX in memory (D-102); price return, no dividends. The `--json` output and the ledger `mark` carry a `benchmark` block (returns only). New module `agent/broker/benchmark.py`, 5 offline tests.
- **NY Fed Markets API registered for AI use (D-118).** Contract `nyfed_markets`; adapter `agent/adapters/nyfed_markets.py` (keyless, one request per run, cached with sha256). New packet keys `T:rates:nyfed:*` (SOFR/EFFR/OBFR/TGCR/BGCR levels with percentiles, FOMC target range, SOFR−EFFR, dispersion, changes, SOFR averages) and `T:fed:implied:nyfed_h15:*` (H.15 bills minus SOFR, forwards minus the range midpoint), plus a `nyfed_rates` packet block and `fed_policy.target_range`. Realised rates and proxies only (`is_probability=False`); no policy odds. The live r4 archive is unchanged. See `docs/POLICY_PATH_AND_EARNINGS_BASELINE.md` §1b.
- **Alpaca paper: USD-side crypto fee in the broker ledger (D-117).** The 14:27 post-trade kill came from the ETH/USD sell fee that Alpaca takes in USD (≈4.10 USD) and the ledger did not book. New `cash_fee` records (estimate at the fill, settled by the posted `CFEE`; `FEE`/CAT activities booked once). Cash tolerance stays 0.05 apart from the maker/taker spread on an open estimate. One-time `scripts/alpaca_ledger_fee_backfill.py` and `scripts/alpaca_rearm.py` (both preview by default). See `reports/alpaca_paper/INCIDENT_2026-10-28_eth_fee_kill.md`.
- **After the DAC r3 dual abstain (QNT none + MAC sem_tese):** additive packet keys for the next rebuild. Front-end policy-path proxy `T:fed:implied:h15:*` (H.15; not odds). EX-99.1 model surprise from the issuer's own filings: `:est|surprise:srw`, `:est|sue:srw_drift`, `:yoy_stated` and `T:sec:8k:next_window:*`. BLS revision baseline seeded from the pinned studies vintage, plus a `T:macro:bls:surp:*` z-score. CME FedWatch, Atlanta Fed MPT and FRED stay blocked; the NY Fed API is pending an owner decision. See `docs/POLICY_PATH_AND_EARNINGS_BASELINE.md`. The live r3 packet is unchanged.

## 27 Oct 2026
- **Onboarding documentation set (late evening):** `docs/PROJECT_CONTEXT.md` (hub), `docs/DAC_OPERATIONS.md`, `docs/HIST_SIM_GUIDE.md`, `docs/OPERATIONS_ROUTINES_AND_CONTINUITY.md`. Records the three hist-sim trees, the running host-lived pass (~700/6,997 days), expertise injects #1 (438 days) and #2 (690 days, confirmed by all six bots), the quota pause/resume protocol (resume routine 1 Nov 00:15), the routine inventory, publication mechanics and the private-vs-GitHub divergence after PR #3.
- Lived historical-sim pass (D-117H, PR #3): file-queue DAC+M0 writes `studies/historical_sim/advanced_lived/` and refuses the 1979 weekly ledger and the rule_dac_v1 tree under `advanced/`. Morning read prefers a lived lesson per day, else the rule lesson (`--root auto`). `--retry-timeouts` reopens timeout and malformed days only. Start `run_advanced.sh` only with a responder; `HIST_SIM_DEBATE_WAIT` default 180 (use 120–300 for max-reasoning hosts). See `docs/proposals/HISTORICAL_SIM_ADVANCED_2026-10-27.md`.
- Advanced daily historical sim (D-116H, PR #3): NYSE sessions from 2000-01-03, file-queue DAC + M0 before each logged decision. The 1979 weekly ledger is not written. No API key and no paid call. See `docs/proposals/HISTORICAL_SIM_ADVANCED_2026-10-27.md`.
- **Evening, voice (D-113..D-115, APPROVED for inclusion):** froze `docs/protocols/ALPACA_PAPER_002_AGGRESSIVE_GROWTH.md` (60/10/30 paper allocation, per-bet caps, stop-limit exits, −3%/−8%/5-loss brakes on top of the 001 brakes). The paper cycle takes `--protocol 002`, reads `debate/<date>/orders_intent.json`, and treats midday/close as exit-only. Dry-run reconciliation applies late fills in memory (26 Oct false kill). M0 gate: `agent/debate/m0.py`. Daily routine loads `SEC_CONTACT_EMAIL` from `/home/box/.config/invest-agent/env` unless `--no-box-env`. Paper only.
- Historical operational-experience sim (not weight training): accelerated weekly runner from 1979-01-02, point-in-time gate, orchestrator scoring, experience ledger. GDELT uses DATEADDED plus one calendar day, not the event date. Reduced mode until 2016-12-12. See `docs/proposals/HISTORICAL_OPERATIONAL_SIM_2026-10-27.md`.

## 26 Oct 2026
- **Commit privacy (D-112, t62u):** night sync refused on a personal email in a private commit message; rewrote the 4 unpushed private commits (messages + author email → noreply, trees unchanged), export builder now scans all `~/.config/invest-agent/*.env` values and redacts emails/secrets in quoted private logs. No force-push.
- **GitHub authorship (D-110, t32u/t33u):** rewrote the 17 `main` export commits in place (author `Tiago Bem`, conventional subjects; trees unchanged; one force-with-lease). Future exports via `build_publication.py` / `sync_github.sh` keep the same rule; local `user.name`/`user.email` set to Tiago Bem.

## 2026-10-26 (Phase 1 — bots created)

- **~01:10, DAC rehearsal (offline, ORQ-simulated):** `debate/2026-10-26/` question → QNT thesis → ADV critique → RSK sizing → JUI scorability → verdict (keep DECK until the 30 Oct rebalance; no execution, no Alpaca call, no bot messaged), hash-chained `ledger.jsonl`; seeded `debate/catalogo_objecoes.md` (OBJ-001 PEAD, OBJ-002 false independence). Lessons noted in `docs/TEAM_ADVERSARIAL_DEBATE.md` header.

- Created six teammate bots for DAC: Advogado do Diabo, Guardião de Risco, Quant & Investigação, Macro & Eventos, Juiz de Calibração, Executor Paper. IDs in `docs/TEAM_ADVERSARIAL_DEBATE.md`. Decision **D-109**.
- No trading; daily automated report path unchanged until after 27 Oct.

## 2026-10-26
- **~01:00, t23u–t25u (multi-bot team + adversarial debate), Phase 0 = documentation only**: new living doc `docs/TEAM_ADVERSARIAL_DEBATE.md` (pt-PT): names of the strategy (multi-agent debate, debate-to-consensus, red/blue team, devil's advocate, Socratic critique, dialectic, ACH, pre-mortem) and our name **Debate Adversarial até ao Consenso (DAC)** / "Tribunal de Teses"; honest cost/limits (Smit et al. 2024; conformity; same base model); 7-bot roster ORQ + ADV, RSK, QNT, MAC, JUI, EXE with permissions, exclusions and seed briefs; daily protocol, consensus gate, stop rules, asymmetric overrule, H-DAC-1 (to be pre-registered); phases 0–4 and a quota-failure resume checklist. Decisions D-106..D-108; KNOWN_FAILURES K19 (23 Oct box restore wiped `.venv`; pilot missed 24 Oct). No bot created, no order placed.

## 2026-10-23
- **08:45–09:05, report v3 for 23 Oct**: refreshed licence-gated inputs (studies store: Treasury 2026 and ECB hist snapshots to 2026-10-22; Binance Vision daily klines to 2026-10-22; IEX HIST 2026-10-21 published and built (first attempt failed on a truncated stream, retry OK; 261,828 bars); 2026-10-22 not yet published, so stocks/ETF at 2026-10-21). Generated `reports/daily_v3/2026-10-23.md` with `--apply-ledger` (mark only, D-105 hold logic: all four items 'manter', no new entries). PAPER-v3-001 €10,002.99 (+0.03%) vs SPY-in-EUR +0.62%. DECK (Alpaca basket, −8.5% vs entry at the 08:42 read) explained by its Q2 FY27 results after the 22 Oct close (8-K Item 2.02, revenue miss and lower FY revenue guide); no action, held by the basket rule.

## 2026-10-22
- **08:40–08:50, report v3 for 22 Oct**: refreshed licence-gated inputs (studies store: Treasury 2026 and ECB hist snapshots; Binance Vision daily klines to 2026-10-21; IEX HIST index refreshed — 2026-10-21 not yet published, so stocks/ETF stay at 2026-10-20). Generated `reports/daily_v3/2026-10-22.md` with `--apply-ledger` (mark only). Fixed the day-2 re-entry bug and added the read-only Alpaca section (D-105).

## 2026-10-21
- **23:08–23:40, t20u (Alpaca paper account live)**: Tiago created the Alpaca paper account and asked to start investing now. Built `agent/broker/` (host allow-list guard, paper assertion, limit-only adapter, in-memory IEX market data, pre-trade risk gate, signals from PAPER-v3-001, hash-chained broker ledger, idempotent cycle with reconciliation and kill switch) + `scripts/alpaca_daily_cycle.py` + 24 offline tests (`d8e8954`, D-101). Alpaca data licence: personal use, in-memory only (D-102). Execution protocol frozen before the first order (D-103). First portfolio 23:18: 28 limit orders accepted (25 buyback names ≈ 200 USD each, SPY/QQQ 3% each, ETH 1.76% filled), ≈ 87% cash (D-104). Publication secret-value gate now scans the Alpaca keys.
- **22:42–22:55, t19u (demo broker via API)**: `docs/DEMO_BROKER_API_RESEARCH.md` — XTB API gone since 14 Mar 2025; 15 brokers/venues compared from official sources; recommendation Alpaca Paper Only (+ optional Saxo SIM); demo-only adapter design (live-endpoint guard, kill switch, hash-chained broker ledger, reconciliation), not implemented (D-100).
- **16:51–18:xx, t18u (full autonomy: free prices, report v3, more perspectives)**:
  - Free licensed price path found and built (D-095, `docs/FREE_PRICE_DATA.md`): IEX HIST C parser + validation vs SEC FTD official closes (`1033079`), Binance Vision + Fed DDP adapters, verdict table of 30+ sources (`3efe1bc`).
  - PX1 (16 trials) and PX2 (9 trials) pre-registered before results (`1033079`, `96bc7a5`); results `07bf516`: only H-EV3M (buybacks) passes; red team found and fixed a survival look-ahead (A1, `ebea492`), H-EV3M still passes; trend timing 0/9 (D-098, D-099).
  - Paper ledger, sizing tiers (D-096), multi-perspective board and opt-in report v3 (D-097; `3efe1bc`, `193dd9f`); H-EV3M holdout protocol frozen, not opened.
- **10:52–11:20, t16u ("money machine")**: `MONEY_MACHINE_GAP_ANALYSIS.md` (growth math, gaps, 35 ranked hypotheses); PBO/CSCV (`7899e94`); F2 prospective registry with 2,830 forecasts (`af5d32a`, `e86aeca`, D-090); FT ML factor-timing study 0/9, PBO 0.94 (`2c67e86`), red team (`b2463f4`, D-091); provider-neutral price layer + EODHD adapter (`c46d811`, D-092); D-090..D-094.
- **11:04 First full sync** `b773087..bb6c422` (export of `7c2b585`, 520 files; daily reports, reports, registries, learning now on GitHub; D-085).
- **Standing sync** (t16u, D-085): publication rules widened so daily reports, reports/, registries, learning and hypothesis/experiment records are published (restricted-source values redacted). New `scripts/sync_github.sh`. Daily run outputs 21 Oct committed as `353554f`.
- **10:40 Published** sanitised export `b773087` (from `fbc1000`) to private `TiagoBem/invest-agent` `main`, fast-forward from `05ebb65` (D-084). This changelog entry itself is local until the next export.
- KNOWN_FAILURES K8 filled (20 Oct accidental glob `rm`: 5 committed test logs restored via `git checkout`, 1 uncommitted failed-run log lost; source: parent-session record).
- **F2 one-shot holdout** (2024-10..2026-09) opened under a frozen protocol (`f9706a0`, `1bc33b0`) and recorded (`a3670fc`): OLS/SRWD/RW pass. This is the first holdout touch in the registry.
- **Documentation consolidation** (this change): `docs/README.md` index, `PROJECT_MASTER_PLAN.md`, `CURRENT_STATE.md`, `KNOWN_FAILURES_AND_LESSONS.md`, `NEXT_AGENT_HANDOFF.md`, the generated `EXPERIMENT_LEDGER.md` (`scripts/docs_ledger.py`), `DATA_SOURCES_AND_LICENSES.md` and `ROADMAP.md` entry points, the docs consistency test, and D-080..D-083 (D-072..D-079 left to the parallel worker, whose `patches/D-072_…` already exists). Chat history was recovered from three shared ChatGPT links (raw copies kept outside the repo).
- Daily test week day 1 ran at 07:30 (SEC fail-closed with pinned snapshots, by design).
- 01:00–02:02, t13u wave:
  - COT module and batches: COT1 0/21; COT6R after the TFF look-ahead fix; COTEQ 0/17.
  - Web collection subsystem (SEC 8-K EX-99.1 with exact acceptance time, central-bank RSS metadata, BLS calendar).
  - S2 JKP red team.
  - F2 passes in dev; daily report v2 (opt-in).
  - H-AUC not supported; H-RST is a flag only; H-CAL1 small gain; H-NT2 candidate; F1v2 0/3.
  - SEC/EDGAR attribution check.
  - Fixture redaction for publication (`5b515fb`).

## 2026-10-20
- t9u/t10u:
  - target architecture and generated capability matrix;
  - role DAG; rates/FX snapshot; SEC screen;
  - licence gate on derived values;
  - daily routine tooling (SEC fail-closed, manifest v2);
  - dated licence changes (ECB AI use from 20:45).
- t12u incident: an accidental glob `rm` deleted 5 committed test logs (restored) and 1 uncommitted log (lost); see KNOWN_FAILURES K8.
- t11u/t12u:
  - purged-CV studies; BLS adapter; Alpha Vantage technical check plus key-leak check;
  - hypothesis factory and **batch 1** (0 survivors), then the **critical audit** and batch 1-R;
  - J1/J2b (factor-momentum benchmark artefact), F1/N1/B2, SEC event datasets.

## 2026-10-19
- Scaffold separated from the pilot.
- Deterministic metrics; pipeline with citation lint; evaluation module.
- Multi-asset core with enforced licence contracts; backtest v0 with a PIT guard.
- Security files; publication plan (sanitised orphan history to private `TiagoBem/invest-agent`).
- FRED replaced by US Treasury (ADR-0001).
- M2 forecast lifecycle; first host-session AAPL research run.
