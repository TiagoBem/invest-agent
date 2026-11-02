# Lived hist-sim: pre-resume enrichment (D-141)

Status: implemented on 2 Nov 2026, not yet exercised by a resumed clock. The lived pass stays `paused_quota` (1478 days, last day 2005-08-31). Nothing here resumes it.

## 1. Why this exists

A resume runs the current code on new days only; the 1478 finished days stay frozen (point-in-time plus checkpoint). Before D-141 the host-queue runner (`scripts/historical_sim/advanced.py`, owner of `studies/historical_sim/advanced_lived/`) built a thin packet (UST 10y, EURUSD, JKP US market, CPI-U), hardcoded `gdelt_not_loaded_locally` as a gap, sent prompt `dac-m0-daily-1` with one D-126 sentence, and discarded the whole host answer when an optional roles block failed the schema. About 5,519 sessions remain, so enriching code, corpus and prompt before the resume is the highest-leverage change for the lived experience the six DAC roles receive as INJECT briefs.

Goal: operational experience for QNT, MAC, ADV, JUI, RSK and EXE under the live rules, on every free, licence-cleared, point-in-time channel that has history for 2005–2026. Not a NAV claim.

Metacognition notes recorded during the work:
- Quota is the binding constraint, not code. Context is added as compact scalars (about 1.7–2.4 KB per packet, host tail kept at 30 prints); no new scored target series were added, because each target costs host tokens every day.
- "Never fails" is not a property a simulation can have. The design target is an irrefutable process: every number gated by publication time, every missing channel named, every day labelled COMPLETE or DEGRADED with a reason, lessons scored only on revealed outcomes.
- Two hypotheses from the brief were tested and discarded. GDELT data could not be wired, only the code path: `visible_gdelt` exists but no GDELT corpus is on the box for 2005+, and the GDELT host answered HTTP 500/429 to this box. BEA history is out of reach: the BEA ICS holds current and future release dates only.
- One PIT defect was found and fixed while testing. The live NY Fed and CFTC adapters skip weekends only, which would make a value visible one business day early after a federal holiday, and several weeks early during the 2013, 2018–19 and 2025 COT shutdowns. The lived corpus uses a stricter calendar (`scripts/historical_sim/us_calendar.py`). The live adapters run on same-day data, so the defect does not bite there; it is recorded as G-26.

## 2. Gap matrix: live capability → lived hist-sim

IN = wired with free PIT history. PARTIAL = wired with a stated limit. OUT = not wired, with the reason.

| Live capability (D-1xx) | Lived status | Reason / limit |
|---|---|---|
| US Treasury 10y | IN (since 2000) | Unchanged |
| Treasury curve 3m / 2y / 30y, 2s10s and 3m10y slopes | **IN (D-141)** | Same Treasury CSV; pub = next day 00:00 New York; 30y not issued 2002-02 to 2006-02 (null, not PARTIAL) |
| ECB EURUSD | IN | Unchanged |
| FX crosses USDJPY / GBPUSD / USDCHF (live uses Fed H.10) | **IN (D-141)** | ECB reference rates, crosses via EUR (invest-agent calculation); pub 16:00 CET |
| NY Fed EFFR and FOMC target range (D-118) | **IN (D-141), from 2000-07-03** | Latest NY Fed vintage (35 rows flagged revised), a small revision bias; pub = next federal business day 09:30 New York |
| FOMC decision event | **PARTIAL (D-141)** | Derived from a change in the target range once the next EFFR row is public (morning after); not the 14:15 statement minute |
| CFTC COT TFF (D-121) | **PARTIAL (D-141), from 2006-06-13** | Public domain; holiday and shutdown release dates applied; descriptive only (D-051, D-058 rejected COT signals); ABSENT before 2006-06 |
| BLS CPI-U NSA | IN | Conservative month+2 publication rule; `evt:cpi_print` marks the day it becomes visible |
| JKP US market monthly | IN | Unchanged; `evt:jkp_month` |
| GDELT news | **PARTIAL: code path wired, data ABSENT** | `pit_context._news` reads `corpus.gdelt` (DATEADDED + 1 day); no 2005+ GDELT corpus on the box; GDELT 1.0 before 2013-04 is a retrospective construction |
| BEA / BLS release calendars (D-139, WC4) | OUT | Historical calendars not on disk; the ICS feeds carry current schedules only |
| Polymarket policy odds (D-120) | OUT | No market before 2020 and no free PIT quote archive |
| X narrative (D-122, D-137) | OUT | No licence-clean historical X counts |
| Time Machine 5-minute pool (D-130) | OUT | No licence-clean intraday history before IEX HIST; no Yahoo/Stooq (D-102) |
| Alpaca IEX bars | OUT before 2016-12-12, ABSENT after | Not loaded for the lived pass |
| SEC 8-K 2.02 tags (D-131) | OUT | EDGAR full-index not loaded for the lived window (possible later; licence-clean) |
| CFEE settlement (D-117) | OUT | Paper-ledger mechanic, not a market channel |
| Role schemas, ADV fresh context, three lenses (D-127) | **IN (D-141)** | Prompt v2 asks for the D-126 roles block; `validate_lived_roles` checks it |
| Fan-in COMPLETE / DEGRADED (D-126, D-138) | **IN (D-141)** | Per-day `fan_in` in lessons and decisions; data gaps are coverage warnings, as in D-138 |
| Tool-printed numbers, evidence ids (D-124, D-126) | **IN (D-141)** | Every context block and event has an id; ids the packet did not print make the day DEGRADED |
| Standing rules on every role (D-132) | **IN (D-141)** | `host_queue/STANDING_RULES.md` written when the runner starts; prompt references it |
| Dreaming proposals (D-131) | **IN (D-141)** | `dac_dreaming.py --hist-lessons` reads the lived lessons tail, read-only |
| Expertise INJECT (D-132) | IN, refreshed | Briefs regenerated 2 Nov from the 1478 days with a packet v2 section per role |

## 3. What changed (forward-only)

- `scripts/historical_sim/prepare_pit.py`: builds `data-cache/historical_sim/agg/pit_ext.json` (schema `hist_sim_pit_ext/1`). Built 2 Nov 2026 19:10–19:20 Lisbon: 22 series, all four sources ok. `prepare.prepare()` refreshes it at most once a day (`ensure_pit_ext`).
- `scripts/historical_sim/us_calendar.py`: conservative federal business days, NY Fed publication, COT release (holiday shift to Monday, CFTC catch-up tables for 2018–19 and 2025, 2013 placed on 15 Nov 2013).
- `corpus.Corpus.ext` and `visible_ext` (O(1) publication gate per call); `load.load_pit_ext`.
- `scripts/historical_sim/pit_context.py`: `build_context` returns `context` (curve, fx_cross, policy, positioning, news), `events_today`, `coverage` (IN / PARTIAL / STALE / ABSENT / OUT), `gaps` and `evidence_ids`.
- `advanced.py`: `packet_version` 2, computed gaps, prompt `dac-m0-daily-2`, roles block validated without dropping the targets, evidence-id check, `fan_in()` status per day (COMPLETE / DEGRADED / NO_TARGETS / RULE_ONLY), `agg.fan_in` counters (added with `setdefault`, so `state.json` from before D-141 resumes unchanged).
- `host_peek.py`: skips stale requests (older prompt version or a day already checkpointed; the unanswered v1 request for 2005-09-01 written before the pause is one) and prints context, events and gaps on two lines; `--rules` prints the standing rules. `host_answer.py`: validates the roles block and evidence ids; `--require-roles` refuses a v2 answer without roles.
- `export_role_expertise.py` / `inject_role_expertise.py`: packet-version and fan-in tallies; a packet v2 section per role.
- `scripts/dac_dreaming.py --hist-lessons`.
- The rule brain (`rule_dac_v1`) does not read the new context, so the rule baseline stays comparable across the boundary. The `advanced/` rule tree process (`--follow`, PID 7628, started 06:12) keeps the code it loaded; on its next restart it writes packet v2 fields with `fan_in` RULE_ONLY.
- The PR #3 file-queue runner (`advanced_batch.py`, `cycle.build_packet`) is not changed: it does not own the lived tree.

## 4. How to resume later (when Tiago clears item 1)

1. `python3 -m scripts.historical_sim.prepare_pit` (or `cli.py prepare`) to refresh `pit_ext.json`; check the report has four `ok` sources.
2. A person sets `control/status.json` `phase` to `running` (the runners never write it).
3. Start the same command as before: `python3 -m scripts.historical_sim.advanced --out-dir studies/historical_sim/advanced_lived --host-queue studies/historical_sim/advanced_lived/host_queue --host-wait 300 --target 2026-10-27`.
4. Host drain: `host_peek.py --rules` once per host session, then `host_peek.py` → answer with `targets` (with `evidence` ids), the D-126 `roles` block and `lesson` → `host_answer.py --require-roles`. The stale v1 request for 2005-09-01 is skipped automatically.
5. Watch `progress_advanced.json` `fan_in`. A run of DEGRADED days for one reason goes to the host checklist; dreaming picks it up weekly.
6. Re-sync INJECT briefs at the usual marks (`inject_role_expertise --root lived`).

## 5. Residual gaps and risks

- GDELT stays ABSENT until a 2005+ GDELT 1.0 aggregate is built (large downloads; GDELT answers 429/500 to this box).
- Host parametric leakage stays: a 2026 model knows 2005–2026. Every host day is flagged `parametric_leakage_risk`; richer context does not remove it.
- EFFR is the latest NY Fed vintage (35 revised rows); the COT 2013 dates are a conservative placement, not the exact releases.
- CPI timing is still the month+2 rule, so `evt:cpi_print` lags the real release by about two weeks.
- Prompt v2 asks for more output per day (the roles block). If the quota tightens, a v1-shaped answer is still accepted and labelled DEGRADED (`roles_missing`), so coverage degrades visibly rather than silently.
