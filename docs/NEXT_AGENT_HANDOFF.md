# NEXT AGENT HANDOFF: read this first

**Every new agent, chat or model starts here, before touching anything.** Then read `CURRENT_STATE.md` and `KNOWN_FAILURES_AND_LESSONS.md`. The full vision is in `PROJECT_MASTER_PLAN.md`. Reading order: `docs/README.md`. Updated 21 Oct 2026 ~09:50 Lisbon.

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
- daily path behaviour unchanged until after 27 Oct;
- new research goes in new modules (D-032);
- never re-tune a rejected spec on the same data;
- the locked holdout is opened once, under a frozen protocol;
- no secrets in docs.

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
The script refuses (and pushes nothing) inside the 07:15–09:30 quiet window, while a daily lock is held, if any gate fails, if the remote is not private / not owned by user TiagoBem, or if the push would not be a fast-forward. Never force. Never print tokens. Not wired into the daily routine before 27 Oct. Rules and exclusions: D-085, `reports/publication_audit_2026-10-21.md`, `PUBLISH_PLAN.md`.

## Experiments and calendar in progress
- **Pilot**: 20–26 Oct 2026, 07:30 Lisbon (D-001).
- **Daily routine test week**: 21–27 Oct 2026, 07:30 Lisbon. Unattended; do not change its behaviour.
- **First prospective forecasts mature**: 19/20 Nov 2026 (DF-RATES/1, DF-FX/1). Score them vs baselines; this is the first prospective evidence.
- **F2 prospective batch `F2P-2026-10-21`** (D-090): 2,830 frozen-model revenue forecasts in `studies/forecasts/f2_prospective.jsonl`, registered before the filings. Calendar-Q3 10-Qs arrive ~9–16 Nov 2026 (+5 days with an NT filing); fiscal-Q4 10-Ks through late Dec. On each new SEC bulk vintage run `scripts/f2_prospective_score.py --facts <zip>` (outcomes filed on/before 21 Oct are void); the final verdict uses the 2027-01-15 vintage (H-SF2P-OLS).
- **Locked holdout window**: 2024-10..2026-09. F2 was opened once on 21 Oct (PASS, accuracy only, `a3670fc`). Every other hypothesis remains sealed.
- **After 27 Oct**: wire daily report v2 (D-054); a rehearsal with `SEC_CONTACT_EMAIL` visible to the routine (K7; prepared patch `patches/D-072_sec_daily_env_after_2026-10-27.patch`, not applied); GDELT stays out of the daily run unless Tiago decides otherwise (D-030).

## Priorities (in order)
1. Keep the test week and pilot clean; read the daily reports for anomalies.
2. Price data: Tiago decides on EODHD 'EOD Historical All-World' (€19.99/month, 1-month minimum). `agent/prices/` is ready (D-092); with a token in env `EODHD_API_TOKEN` the H-EV1..5 / NT / F2-surprise event studies run through `agent/prices/event_pipeline.py`. A historical CIK→symbol span table must be built first.
3. Score the F2 prospective batch as filings arrive (D-090).
4. Run the "runnable now" hypotheses of `MONEY_MACHINE_GAP_ANALYSIS.md` §3: H-IND-LEAD, H-FT-BAND (develop ex-US/EM only), H-F2-CONF, H-F2-CROSS, H-KELLY-SH. Each must be pre-registered and use PBO (`agent/hypotheses/pbo.py`).
5. Paper portfolio design (after a price source exists), ≤ ½ Kelly with a −20% drawdown brake (D-093).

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
- Send the EODHD / Sharadar / Ken French emails? (drafts in `research-notes/drafts/`)
- Risk limits and the amount for any real-money phase.
- Policy for CC BY / open-licence AI use (D-025).
- Rotate the Alpha Vantage key that was pasted in a chat? (K15)

## Recommended next step
Do no work in the daily path until 27 Oct. F2-prospective is registered (D-090). Next research step: pre-register **H-IND-LEAD**, i.e. whether early filers' revenue surprises within an industry predict late filers' surprises. It uses SEC data only and is independent of the mined factor/macro data. Factor timing is closed (D-091).

## Carrying context to a new chat or agent
Give it one line: "Read `/workspace/invest-agent/docs/NEXT_AGENT_HANDOFF.md` first, then `docs/README.md` order." For a chat outside the box, attach `NEXT_AGENT_HANDOFF.md`, `CURRENT_STATE.md` and `PROJECT_MASTER_PLAN.md`. They are self-contained.
