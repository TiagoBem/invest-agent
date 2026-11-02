# Current state (verified 21 Oct 2026 ~09:46–09:50 Lisbon; t18u rows added ~18:00 Lisbon; t20u Alpaca rows ~23:30 Lisbon)

**Update 2 Nov 2026 late evening (D-141).** The lived hist-sim is prepared for the resume and stays `paused_quota` (1,478/6,997 days, last day 2005-08-31; `control/status.json` untouched). New days will carry packet v2 (Treasury curve, ECB FX crosses, NY Fed EFFR and FOMC target, CFTC TFF from 2006-06, release events, per-channel coverage, evidence ids), prompt `dac-m0-daily-2` with the D-126 roles block, and a per-day `fan_in` COMPLETE/DEGRADED label. Publication times use a stricter federal calendar (COT holiday shifts and shutdown catch-ups). GDELT is wired but its corpus is absent; Polymarket, X, the Time Machine pool, historical BEA/BLS calendars and SEC 8-K tags are OUT for the lived window. INJECT briefs regenerated. Full suite: 568 tests, OK (7 skipped). Gap matrix: `proposals/HIST_SIM_PRE_RESUME_ENRICHMENT_2026-11-02.md`.

**Update 2 Nov 2026 evening (D-134..D-140).** PR #3 is in private `main` beside the host-queue runner; both lived runners refuse `paused_quota` and one writer owns a lived directory. The lived pass stays paused at 1,478/6,997 days. Full suite: 545 tests, OK (7 skipped). GitHub `main` fast-forwarded to `1fb6de5` (17:47 Lisbon) after the export gates were fixed (D-136). Daily intelligence: X drops can be assembled from connector replies and checked; GDELT and X fall back to labelled stale caches of up to 3 days; GDELT still answers HTTP 429 to the box egress (D-137). The DAC fan-in closed its first real day (2 Nov COMPLETE, coverage warnings `ecb_policy` and `sec_ex99`) (D-138). BEA release calendar added; Polymarket is snapshotted first (D-139). 29 and 30 Oct have no runs and are not back-filled (D-140). Audit: `proposals/AUDIT_D126_D133_2026-11-02.md`.

**Update 2 Nov 2026 (D-133).** The 2 Nov report was partial because H.15, 5d and 3m were linted as uncited numbers and because an IEX series was printed in full. The renderer now summarises a series and cites remaining label digits. IEX HIST is filled forward from the last cached day; the stuck date was the cache, which the morning run never extended. Polymarket and CFTC TFF are in the packet when the box env is on.

**Update 1 Nov 2026 (D-126..D-132).** The DAC close is a fan-in (`agent/debate/fan_in.py`): missing role JSON or a bad drops manifest is DEGRADED, with `DEGRADED_REASON.txt`, and is not reported as success. Schemas live in `debate/schema/`. The risk gate fingerprints orders, refuses quotes older than 15 minutes, lets exits through day limits, and checks batches as if filled. Session replay (`agent/broker/timemachine.py`, seed 19) uses an in-memory bar pool only. The lived runner stays stopped while `control/status.json` is `paused_quota`; that file is not rewritten by the new guard. This branch's D-116 and D-117 remain the hist-sim clock. Private-tree decisions that used those numbers for other work are not renumbered here.

Reality check against `PROJECT_MASTER_PLAN.md`. Everything here is **[repo]**, measured at the time of writing unless tagged otherwise. The per-capability detail is in `CAPABILITY_MATRIX.md` (generated from `docs/data/capabilities.json`: 94 entries = 19 verified, 56 implemented_unvalidated, 10 partial, 9 blocked).

**Status ladder** (each level includes the previous; machine-checked `level:` tags in the Components table): planned → in development → implemented → technically tested → validated real data → validated OOS → validated prospective → approved for use. Side states: blocked, rejected.
- *technically tested* = unit and integration tests pass, synthetic or fixture data only.
- *validated real data* = run end-to-end on real licensed data, with outputs checked.
- *validated OOS* = passed a pre-registered gate on a locked holdout never used in development.
- *validated prospective* = passed on forecasts registered before outcomes existed.
- *approved for use* = Tiago approved it for decisions.
**Nothing is at "validated prospective" or "approved for use" yet.**

## Snapshot
| Item | Value |
|---|---|
| Remote (private `TiagoBem/invest-agent`, `main`) | Standing sync (D-085) via `scripts/sync_github.sh`; latest pushed export: `git log -1 origin/main` (first full sync `bb6c422` 11:04, then `c0ecf11` 11:09 Lisbon). 520 files, including daily/ (47), reports/ (86), research/ (42), registry, learning and studies registries. 108 excluded (raw caches, GDELT headline lists, AAPL v1 analysis). 2 Yahoo values redacted. API-verified private. |
| Repo HEAD at the start of this doc change | `a3670fc` (21 Oct 09:39, F2 holdout results); 135 commits; branch history local, never pushed except the sanitised `publish/main` (D-003) |
| Hypothesis registry `studies/hypotheses/registry.jsonl` | 564 records, chain head index 563 `fb4ddb27c87e…`, file sha256 `48f1688f8ebb…` |
| Experiments (from `EXPERIMENT_LEDGER.md`) | 17 plans, 124 hypotheses, 303 counted trials. Verdicts: 61 rejected_in_development, 39 not_supported, 14 supported_in_development, 10 without a verdict (blocked). Holdout: 3 touches + 3 results (F2 only) |
| Forecast registry `registry/registry.jsonl` | 7 entries committed (the daily run appends; the working tree had 9 at 07:3x, uncommitted daily artefacts) |
| Learning log `learning/learning.jsonl` | 3 entries committed |
| Test suite | see § Tests (measured with this change) |
| Pilot `/workspace/invest-research` | frozen, read-only for this work; last commit `2214fcc` 21 Oct 07:39; runs daily at 07:30, 20–26 Oct (D-001) |
| Daily test week | 21–27 Oct, 07:30 Lisbon; day 1 (21 Oct) ran, health chains OK; SEC fail-closed with pinned snapshots (by design, K7) |
| `CAPABILITY_MATRIX.md` | **stale** vs `capabilities.json` at 09:50 (`capability_matrix.py --check`); last edited by another worker; not regenerated here |

## Components
| Component | Level | Evidence |
|---|---|---|
| Licence contracts + gates (storage / AI use / derived values, dated changes) | [[level:validated real data]] | D8, D14; D-023, D-028 |
| Snapshots + provenance (content hash, hash-chained manifests) | [[level:validated real data]] | D7, O3 |
| SEC EDGAR ingestion (companyfacts, submissions, full-index, 8-K EX-99.1) | [[level:validated real data]] | D1, WC2; D-044, D-064 |
| Treasury / ECB / BIS / BLS / Eurostat / CFTC / EIA adapters | [[level:validated real data]] | D2, D15; D-033, D-048, D-050 |
| Validated equity prices + corporate actions | [[level:validated real data]] | D-095 (21 Oct, t18u): free IEX HIST daily bars 2016-12→T-1 incl. delisted names, validated vs SEC FTD official closes (median abs err 0.085%); splits confirmed with SEC shares; NO dividends, NO pre-2016, NO non-US singles (paid/Tiago). Earlier note: D3/B9: no licensed source. Provider-neutral layer `agent/prices/` (interface, EODHD adapter, total returns, survivorship map, event pipeline) is technically tested; demo-token contract check OK (D-092) |
| Point-in-time views (`AuditedView`, availability calendars) | [[level:validated real data]] | audit #7; D-049 |
| LLM role DAG (host-session, replay, null) | [[level:validated real data]] | L1, L2; AAPL replay reproduces the core exactly (D-013, D-018) |
| Unattended daily routine | [[level:in development]] | O8 verified on rehearsals; real unattended test runs 21–27 Oct |
| Daily report v1 (in the routine) | [[level:validated real data]] | `daily/2026-10-21/report.md` |
| Free-data adapters: IEX HIST, SEC FTD, Fed DDP, Binance Vision | [[level:validated real data]] | D-095; real fetches with manifests |
| Paper ledger + sizing tiers | [[level:technically tested]] | D-096; `tests/test_paper_v3.py` |
| **Alpaca PAPER broker adapter + risk gate + daily cycle (ALPACA-PAPER-001)** | [[level:validated real data]] | D-101..D-104: live on the Alpaca **paper** account since 21 Oct 23:18 Lisbon; 28 limit orders accepted (ETH filled, 27 equity orders queued for 22 Oct); reconciliation OK; 24 offline tests incl. live-host refusal (`tests/test_broker_alpaca.py`). Paper money only; P&L is not evidence of edge. Command: `.venv/bin/python scripts/alpaca_daily_cycle.py --submit` (weekdays ~15:00 Lisbon) |
| Alpaca market data (IEX real-time, free plan) | [[level:validated real data]] | D-102: in-memory only (personal use; no storage/redistribution). D-119 (28 Oct): also the SPY benchmark of the paper cycle report (`agent/broker/benchmark.py`; derived returns only are written) |
| Polymarket policy-odds proxy (Fed/ECB meetings) | [[level:technically tested]] | D-120 (28 Oct night): `agent/adapters/polymarket.py`, keys `T:odds:polymarket:*`; real snapshot in a dry-run repack 28 Oct 23:28 Lisbon (42 keys). Prediction-market prices, not CME FedWatch; Capital Market Client risk in `DATA_SOURCES_AND_LICENSES.md` |
| CFTC COT TFF positioning in the packet | [[level:technically tested]] | D-121: `agent/adapters/cftc_tff.py`, keys `T:positioning:cftc_tff:*` (132 keys on the 20 Oct report). Descriptive only (COT signals rejected D-051/D-058) |
| X narrative attention (drop file) | [[level:technically tested]] | D-122: `agent/adapters/x_narrative.py` + `scripts/x_narrative_drop.py`; needs an agent step before the freeze (x connector is MCP-only) |
| DAC rules: rounds until convergence; daily directional bet | [[level:in development]] | D-124, D-125 (owner t164u/t166u, 28 Oct night); first application DAC 29 Oct |
| Multi-perspective board + daily report v3 | [[level:technically tested]] | D-097; opt-in, sample `reports/daily_v3/2026-10-21.md` |
| H-EV3M buyback signal | [[level:validated real data]] | D-098: SUPPORTED in development + red team; holdout sealed |
| Daily report v2 (evidence grades) | [[level:technically tested]] | opt-in, not wired until after 27 Oct (D-054) |
| Backtest simulator, costs, walk-forward / purged CV | [[level:technically tested]] | B1, B12; used on real rates/FX/factor data in the studies |
| Hypothesis factory (pre-registration, trial counting, locked holdout) | [[level:validated real data]] | B14; 17 plans; 0 holdout touches before F2 |
| Multiple testing (White RC, SPA, Romano-Wolf v2, DSR, Holm) | [[level:technically tested]] | B15; size calibrated by simulation (K3) — still slightly liberal |
| PBO / CSCV | [[level:technically tested]] | `agent/hypotheses/pbo.py` (`7899e94`), 4 tests; used in the FT study (PBO 0.938) |
| **F2 next-quarter revenue forecasts (OLS/SRWD/RW vs seasonal RW)** | [[level:validated OOS]] | dev pass D-053. One-shot holdout 2024-10..2026-09: OLS rel MAE 0.657 (CI95 0.641–0.673), 7/7 quarters (`reports/F2_holdout_2026-10-21.md`, `a3670fc`). **Accuracy only, not returns** |
| Rates / FX strategies (batch 1, 1-R, B2) | [[level:rejected]] | 0 eligible (D-042) |
| COT signals (FX, rates, equity indices) | [[level:rejected]] | 0/21, 0/17 (D-051, D-058); descriptive only |
| JKP factor timing / replication ex-US | [[level:rejected]] | D-052; ML timing/selection 0/9, PBO 0.94 (D-091, `reports/study_FT_2026-10-21.md`, red team `reports/ft_redteam_2026-10-21.md`) |
| H-NT2 (NT filing feature) | [[level:technically tested]] | dev pass + red team (D-066), but F1v2 0/3 (D-069): not wired |
| H-CAL1 / H-RST (interval flags) | [[level:technically tested]] | D-061, D-065; not wired (D-067) |
| Prospective forecasts (DF-RATES/1, DF-FX/1) | [[level:in development]] | registered by the gate; first maturities 19/20 Nov 2026 |
| F2 prospective batch F2P-2026-10-21 | [[level:in development]] | 2,830 forecasts registered 21 Oct before the filings (`e86aeca`); maturities 9 Nov–Dec 2026; verdict on the 2027-01-15 vintage (D-090) |
| Continuous learning loop (diagnose → experiment → promote → rollback) | [[level:implemented]] | F6–F10; F11 blocked until outcomes mature |
| Portfolio construction / risk / paper trading | [[level:implemented]] | P1–P4 code; simulated PAPER-v3-001 (€10k, D-096) and broker paper account ALPACA-PAPER-001 (100k USD, D-101) open since 21 Oct |
| Web collection (policy gate, robots, RSS metadata) | [[level:validated real data]] | WC1–WC4 (opt-in) |
| Publication (sanitised build + gitleaks) | [[level:validated real data]] | D-003; `5b515fb` |
| Telegram / ntfy delivery | [[level:planned]] | [chat]; not started |

## Tests
Full offline suite `.venv/bin/python -m unittest discover -s tests -t .` on 21 Oct 09:46 Lisbon: **315 tests, OK (7 skipped**: live or local-artefact tests). This includes `tests/test_docs_consistency.py` (2). `scripts/docs_ledger.py --check`: OK.

## Gaps that need Tiago
- Alpaca paper keys were pasted in chat (t20u): regenerate them in the Alpaca dashboard when convenient and put the new ones only in `~/.config/invest-agent/alpaca_paper.env` (K16).
- Kill switch for the paper account: write "PARA" (the agent creates `state/BROKER_KILL`); re-arming needs your explicit message.
- Approve (or not) one month of EODHD 'EOD Historical All-World' (€19.99) to unblock the price-based event studies (D-092).
- Approve or decline sending the EODHD / Sharadar / Ken French drafts.
- Set numeric risk limits for any future real-money gate.
- Provide screenshots or exports referenced in the chats, if they matter.
