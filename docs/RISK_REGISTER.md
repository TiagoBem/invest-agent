# Risk, gap and blocker register (living; updated 2026-10-20)

One register for risks, capability gaps and blockers (DECISION_LOG D-015; no separate GAP_REGISTER). Gaps are tracked per capability in `CAPABILITY_MATRIX.md`; this file lists the ones that carry risk or need an owner.

L = likelihood, I = impact (H/M/L). Owner "Tiago" means only he can close it.

| ID | Risk | L | I | Mitigation in place | Open action (owner) |
|---|---|---|---|---|---|
| R-01 | Licence breach from storing or redistributing restricted data (FRED, Yahoo) | M | H | Contracts enforced in code; FRED never fetched; sanitised publication; `research/` excluded | Decide FRED history (ADR-0001) and Yahoo memo (Tiago) |
| R-02 | Unvalidated price data drives conclusions | H | H | Yahoo flagged; excluded from agent packets; forecast gate abstains | Choose a price source (Tiago, M3) |
| R-03 | LLM hallucination or misquoted numbers | M | H | No digits in statements; citations must exist in packet; claim-type rules; validator + one retry; abstention | Semantic review of interpretations is still human (Tiago) |
| R-04 | Look-ahead / future-data leakage | L | H | `available_at` on every item; cutoff filter; `LeakageError` tests | — |
| R-05 | False confidence from correlated agents ("five agents agree") | M | M | Dependency graph and evidence overlap shown; agreement not counted as independent | M6 measurement |
| R-06 | Unexpected cost: Grok Bot weekly pool overflow billed as on-demand usage | L–M | M | No paid APIs; OpenAI-compatible provider disabled with spend cap requirement | **Confirm on-demand limit is $0** (Tiago) |
| R-07 | Quota exhaustion stops research mid-week | M | L | Runs resume from the queue; replay for reproduction | Measure per-run delta (Tiago reads Usage) |
| R-08 | Token or secret leak | L | H | One-shot credential helper; gitleaks + detect-secrets on export; token never printed or persisted | Rotate token after publication work ends (Tiago) |
| R-09 | Draft assumptions treated as reviewed | M | M | Labelled draft everywhere; RSK-2 in real run | Review `A:AAPL:v2` (Tiago) |
| R-10 | Overclaiming learning or edge | M | H | `CONTINUOUS_LEARNING.md`; no real scored forecasts claimed; OOS rules for backtests | — |
| R-11 | Pilot disturbed by product work | L | M | Pilot read-only; separate repo and venv | — |
| R-12 | Unattended mode silently failing | M | M | Status `awaiting_host_response` + exit code 10; nothing auto-registers | Run experiment (b) in `AGENT_ARCHITECTURE.md` (Tiago approval) |

## Blockers (need an owner decision or an external resource)
| ID | Blocker | Blocks | Owner | Since |
|---|---|---|---|---|
| X-01 | No validated, licence-cleared price source | D3, R7, B9, A5 price-based ranking, F11, any valuation-vs-price conclusion | Tiago (source choice) | 19 Oct |
| X-02 | No licence-cleared news/event source | D4, R9, R10 | Tiago (after terms review) | 20 Oct |
| X-03 | Unattended host-session mode unverified | L4, O4 | Tiago (approve one automation test) | 19 Oct |
| X-04 | No external LLM key (by design) | L5 | Tiago | 19 Oct |
| X-05 | Learning needs matured outcomes (time) | F11 | — (time) | 19 Oct |
| X-06 | Pilot FRED remediation | pilot | Tiago (after 26 Oct) | 19 Oct |
| X-07 | Open-licence sources (ECB, Eurostat, World Bank, OECD, BIS, IMF) have `ai_use = None` | ECB FX in agent reasoning, D5, R8 depth | Tiago (licence policy) | 20 Oct |
| X-08 | Holdings not supplied | R11, P1–P4 activation | Tiago (sensitive data, local only) | 20 Oct |
| X-09 | SEC User-Agent is a placeholder contact | D1 fair-access compliance | Tiago (provide a contact for `config.local.env`) | 20 Oct |

## Gaps carrying risk
| ID | Gap | Risk if ignored | Plan |
|---|---|---|---|
| G-01 | Agent reasoning quality not evaluated | Persuasive but wrong interpretations | M6 comparisons; human review |
| G-02 | Survivorship/selection bias controls absent | Inflated backtest results | WP2/WP6 |
| G-03 | Publication-time conventions assumed | Subtle look-ahead | Record observed fetch times; M4 |
| G-04 | No off-box backup of registries | Loss of audit trail | Owner decision (backup target) |
| G-05 | Licence leak through non-packet fields (found 20 Oct: ECB values in the auditor's proposal; host session saw them, did not use them) | AI use of a source without clearance | Fixed (`ai_safe_proposal`, test); audit every packet field added in future |
| G-06 | Screen metric coverage gaps (e.g. Chevron 1 of 8 metrics; 20-F filer in frames) | Biased ranking | Tag-mapping review; coverage report per issuer |
| G-07 | Daily replay test runs at HEAD, not the recorded commit | Breaks after legitimate spec changes | Reuse the worktree approach of the AAPL replay test |
| G-08 | ECB AI-use clearance decided by the agent from the ESCB reuse policy (owner decision 2 delegated verification) | Tiago may read the policy differently | Dated change (effective 2026-10-20T20:45 Lisbon) is reversible by adding a later change; Tiago to confirm or veto |
| G-09 | GDELT snapshots contain publisher headlines (short third-party text) | Publication/redistribution of headlines | Keep GDELT raw snapshots out of any public export until reviewed; `studies/*` and `reports/*` excluded from publication (D-036); the private news note quotes at most 5 sanitised titles per query |
| G-10 | First unattended run (21 Oct) is the first time ECB values reach agent packets in a routine | Unrehearsed content path | Rehearsal r3 (cutoff after the change) completed end-to-end; validator enforces value_refs |
| G-11 | Research modules (studies/) share code with the daily pipeline (contracts, orchestrator, validator, simulator) | A tonight change could alter the 21–27 Oct test | Only new files + text-only contract metadata changed after `da4e281`; daily replay tests + full suite pass; `git diff da4e281 -- agent/daily scripts/daily_routine.sh scripts/host_answer.py scripts/daily_summary.py agent/agents docs/DAILY_ROUTINE_RUNBOOK.md` empty |
| G-12 | BIS observations carry no publication timestamp | Look-ahead in backtests using policy rates | Vintage = retrieval time (conservative): history before the first pinned fetch is NOT point-in-time usable; the opportunities note uses BIS only for the latest level |
| G-13 | Eurostat HICP dataset switch (prc_hicp_manr discontinued at 2025-12 → prc_hicp_minr, ECOICOP ver.2) | Silent use of a frozen series | Adapter allowlist pins prc_hicp_minr; contract note records the switch; check dataset 'updated' on each fetch |
| G-14 | Retrospective purged-CV study declared just before it ran | Garden-of-forking-paths if repeated with new rules until something passes | Every trial recorded in studies/experiments.jsonl (4 so far, none accepted); new rules must be pre-registered in learning/ before any claim |
| G-15 | GDELT news-role answers were produced interactively by the host session, once | Validity/abstention rates unknown; titles are untrusted text that could carry instructions | Validator enforces packet-only refs; titles sanitised in the note; repeated runs needed before daily wiring |
| G-16 | US inflation/labour data missing (FRED excluded, BLS terms not checked) | One-sided macro picture (euro area only) | BLS terms review (owner decision) |
| G-17 | Bond returns approximated from par yields (no index, no roll-down) | Biased level of rates-strategy returns (relative comparisons less affected) | Documented in HYPOTHESIS_FACTORY; validate against a licensed total-return index when one is available |
| G-18 | FX deposit rates proxied by policy rates; BIS availability is an assumption | Carry overstated (no deposit spread) / mild look-ahead risk | pit_basis "assumption", data_quality 0.7, stress costs gate |
| G-19 | Researcher degrees of freedom across future batches | False discoveries despite per-batch corrections | Registry counts all trials across batches; DSR uses family trial counts; no re-tuning on the same data (D-042) |
| G-20 | Old Alpha Vantage key pasted in chat; revocation unconfirmed | Third-party use of a personal key | Tiago to revoke via AV support; new key only in platform secret store; leak check 0 unexpected hits |
| G-16 (update 20 Oct) | BLS terms verified (public domain) | — | BLS adapter added (D-041); payroll vintages remain latest-only |
| G-21 (2 Nov) | GDELT DOC API answers HTTP 429 to the box egress on most mornings | The news block rests on Benzinga metadata alone; a stale GDELT cache could be read as fresh | Same-day prefetch window and a labelled stale cache of up to 3 days, never after the cutoff; gap line says STALE (D-137). Upstream limit stays open |
| G-22 (2 Nov) | Time Machine always degrades in the live EXE path (no in-memory 5-minute pool, no target/entry time in the intent) | Session-replay odds are never available to RSK/EXE; a reader may assume they were checked | Every note says "pool short"; audit records the gap (`proposals/AUDIT_D126_D133_2026-11-02.md`); fix needs an EXE-path change |
| G-23 (2 Nov) | DAC fan-in and the X drop exist but are not yet steps of the routine prompts | Days stay unclosed; the X narrative stays absent | Steps documented in `DAC_OPERATIONS.md` §10; routine prompt change by the owner's agent |
| G-24 (2 Nov) | Two lived hist-sim runners in one tree (host-queue and PR #3 file-queue) | Mixed `lessons.jsonl` schemas in one directory | `control.assert_single_writer` refuses the second writer (D-134) |
| G-25 (2 Nov) | 29 and 30 Oct have no daily, DAC or cycle records | Gaps in the learning loop and the prospective record | Not back-filled (D-140); counted as missing days, not as holds |
| G-26 (2 Nov) | Live NY Fed and CFTC adapters compute availability from weekends only (no federal holidays, no COT shutdown schedules) | A replay with an earlier cutoff could see a value one business day early, or weeks early in a COT shutdown | Lived hist-sim uses `scripts/historical_sim/us_calendar.py` (D-141); live same-day runs are unaffected; port the calendar to the live adapters before any live replay relies on them |
| G-27 (2 Nov) | Lived hist-sim packet v2 is untested on a resumed clock; GDELT stays ABSENT; host answers carry parametric leakage | DEGRADED days if the host omits the roles block; no news experience; lessons may encode hindsight | `fan_in` labels every day; `host_answer --require-roles`; every host day keeps `parametric_leakage_risk`; GDELT 2005+ aggregate is a named open item (D-141) |
| G-28 (2 Nov) | Hist-sim counterfactual backtest (D-143): inline blocks start at 2005-11-01 (RULE_INRUN from 2005-11-02); RULE_CONTROL is offline only and uses the rule tree's independent state; the P&L proxy has no costs; strategies derived from host answers inherit parametric leakage; daily sign Brier ≈ 0.25 gives low power | A `not_demonstrated` row read as edge, or a host-derived row read as leakage-free | Paired t with |t| >= 2 and n >= 30 before `better`/`worse`; host-derived rows tagged; the menu is fixed and nothing is fitted; the rule tree `advanced/` gets the inline block only on its next restart |
