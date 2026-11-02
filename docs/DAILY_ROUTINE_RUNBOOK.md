# Daily routine runbook (unattended test, 21–27 Oct 2026)

Audience: the Grok Bot routine turn "Teste do relatório diário automático (21–27 out 2026)" (≈08:30 Lisbon on
21, 22, 23, 26, 27 Oct) and anyone reproducing a run by hand.

**Status of this procedure: UNVERIFIED unattended.** It was rehearsed on 20 Oct 2026 by an interactive executor
session in a scratch base (see "Rehearsal evidence" below). Whether a routine turn can complete it without a human
is unknown until the first real run; each run's manifest and summary are the evidence. Nothing here is evidence of
predictive value.

## Limits (the routine's hard limits — this runbook adds nothing beyond them)

- One attempt per day: one initial invocation plus the resumes needed to answer the queue (at most **8**
  invocations in total). Do not retry after exit 2, 3 or 11.
- Do not fix, edit or commit code, config, docs or data. Do not `git commit`, `git push`, add remotes or change
  settings. The only files the routine creates are those written by the three commands below.
- Answer queued requests **strictly from the queued evidence packet** (`show` prints it). Never use outside
  knowledge, the web, or memory of earlier days for content. If the packet does not support a statement, leave it
  out, write an `unknown` claim, or abstain.
- No paid APIs, no sign-ups, no secrets printed. Environment variables are only tested for presence.
- On a missing runbook, a missing script, or any failure: record it (the manifest does this automatically; add it
  to the message) and stop.

## Fixed parameters

| Item | Value |
|---|---|
| Working directory | `/workspace/invest-agent` |
| Python | `/workspace/invest-agent/.venv/bin/python` (stdlib only; the wrapper uses it) |
| Date | today in Europe/Lisbon (`TZ=Europe/Lisbon date +%F`) — the wrapper's default |
| Provider | `host_session` (`grok-bot-host-session`, model `unreported`) |
| Responder label (`--by`) | `unattended routine turn (Teste do relatório diário automático)` |
| Optional env | `SEC_CONTACT_EMAIL`. From 28 Oct (D-115) the wrapper sets `INVEST_AGENT_DAILY_BOX_ENV=1` unless `--no-box-env`, and the CLI reads it from `/home/box/.config/invest-agent/env` when that file exists (else `~/.config/invest-agent/env`; `INVEST_AGENT_ENV_FILE` overrides the path). Process env wins. The value is never printed; stderr shows only the origin. `--no-box-env` keeps the test-week fail-closed behaviour |

## Procedure

```bash
cd /workspace/invest-agent
D=$(TZ=Europe/Lisbon date +%F)
BY="unattended routine turn (Teste do relatório diário automático)"

# 1. start (or resume) the run — exit code printed as exit_code=…
scripts/daily_routine.sh --label "routine start"
```

Then loop on the exit code (max 8 invocations in total):

| Exit | Meaning | Action |
|---|---|---|
| 0 | complete (report written and linted) | go to step 3 |
| 10 | awaiting host-session answers | step 2, then `scripts/daily_routine.sh --label "routine resume N"` |
| 2 | failed (exception or report lint); details in manifest `errors` | stop; step 3 |
| 11 | another run for the same date holds the lock | stop; step 3 (do not wait or retry) |
| 3 | wrapper precondition failed (venv missing, bad argument) | stop; report the printed line |

### 2. Answer the queue (exit 10)

```bash
.venv/bin/python scripts/host_answer.py list --as-of "$D"          # pending ids for today, in DAG order
.venv/bin/python scripts/host_answer.py show <request_id>          # prompt, rules, tool outputs, evidence, prior claims
.venv/bin/python scripts/host_answer.py template <request_id>      # JSON skeleton
# write the answer JSON to /tmp/ans_<request_id>.json, then:
.venv/bin/python scripts/host_answer.py validate <request_id> /tmp/ans_<request_id>.json
.venv/bin/python scripts/host_answer.py answer   <request_id> /tmp/ans_<request_id>.json --by "$BY"
# or, if the packet does not support an answer:
.venv/bin/python scripts/host_answer.py abstain  <request_id> --reason insufficient_evidence --detail "<why>" --by "$BY"
```

Answer every id that `list` prints, then resume. Typical sequence: layer 1 (macro_analyst, quant_analyst) →
layer 2 (challenger, risk_officer) → layer 3 (forecast_auditor) → layer 4 (executive_synthesis): four resumes.
Since 20 Oct 20:45 the macro packet also contains ECB euro reference rates (`T:fx:*`), which may be cited.
technical_analyst, geopolitical_analyst, news_analyst and portfolio_analyst are abstained by the system (missing
validated prices / news / holdings) and never reach the queue.

Validation rules enforced by `validate`/`answer` (an invalid answer is refused and nothing is written):
- every quantity is a `value_refs` entry naming a tool output id from the packet; statements contain no digits
  except dates and identifiers (put rule names such as `R/1` in backticks);
- `source_refs` are evidence ids from the packet; `derived_from` are claim ids of this or prior outputs;
- claim ids use the role prefix shown in the prompt (e.g. `MAC-`, `QNT-`, `CHL-`, `RKO-`, `AUD-`, `EXS-`);
- `unknown` claims need `unknown_reason`; no trade instructions, price targets or position sizes;
- forecast_auditor: `forecast_decision` must agree with `FORECAST_GATE` or be stricter (it can veto, not force).

If `validate` fails twice for the same id, abstain with `--reason invalid_output_after_retry`. If a request shows
`previous_errors`, the pipeline rejected an earlier answer: fix the answer, not the code.

### 2b. Metacog section: advanced hist-sim lessons (from 28 Oct 2026, read-only)

Two advanced daily trees. Read both. Do not restart or edit either run from the morning routine.

- `studies/historical_sim/advanced/` is rule_dac_v1 (`docs/proposals/HIST_SIM_ADVANCED_DAC_M0_2026-10-27.md`). Every line is final once written.
- `studies/historical_sim/advanced_lived/` is the lived file-queue DAC+M0 pass. It may be absent or partial. It does not replace the rule files.

`--root auto` (the default) keeps the latest lived lesson for a day when one exists, otherwise the rule lesson. Consolidated lines stay on the rule file.

```bash
python3 -m scripts.historical_sim.read_lessons --n 5 --root auto              # last 5 monthly consolidated lessons
python3 -m scripts.historical_sim.read_lessons --n 10 --kind day --root auto  # last 10 daily; lived wins per day
python3 -m scripts.historical_sim.read_lessons --n 5 --root advanced          # rule tree only
```

Per-day merge (from 2 Nov 2026, D-134; PR #3 reader): `read_lessons --root auto` returns, for each simulated day, the
latest lived lesson from `studies/historical_sim/advanced_lived/` (host-lived DAC+M0 pass; Grok Bot answers the
HostSessionProvider queue; days without an answer fall back to rule_dac_v1 after 300 s) and otherwise the rule_dac_v1
lesson from `advanced/`. Consolidated (monthly) rows come from the rule file. Every printed row carries `root=` (its
`source_root`). Force one tree with `--root advanced_lived|advanced`; the legacy names `--root lived|rule` remain
accepted aliases. The header lines print `# progress <tree>: ...` for each tree read.

Quote at most 3 lines into the metacognition section, labelled with `source_root` ("hist-sim experience, not evidence of live edge"). Lines with `parametric_leakage_risk: true` (host or lived-model days) must be flagged as such. The same merge is `agent.learning.hist_sim_lessons.lessons_for_paper` (`root="auto"`).


### 2c. Role expertise hook (from 28 Oct 2026, read-only)

When `studies/historical_sim/advanced_lived/expertise/EXPERTISE_INDEX.md` exists, the 09:30 DAC packet for each role may
attach `expertise/INJECT_<ROLE>.md` (≤800 words) as "role experience (hist-sim, paper, leakage-flagged)" — a prior, never
evidence for today's claims. Regenerate with `python3 -m scripts.historical_sim.inject_role_expertise` (read-only on the
run; see `docs/proposals/DAC_EXPERTISE_INJECTION_2026-10-27.md`). The unattended routine does not regenerate or send it.

### 3. Summarise and message

```bash
.venv/bin/python scripts/daily_summary.py --as-of "$D"
```

The message to Tiago contains: date/time (Lisbon), status, exit code, report path, duration (`duration_span_s`,
`pipeline_wall_s`, `host_answering_s`), requests answered by the routine vs abstained by the system / replayed
(`answered_by`, `system_abstentions`), forecasts registered, and up to five error lines (`errors`).

## Where things land

| Artefact | Path |
|---|---|
| Wrapper log (one per invocation) | `daily/<D>/logs/run_<YYYYmmddTHHMMSS>.log` |
| Pinned inputs (cutoff = first pin time) | `daily/<D>/inputs.json` |
| Evidence bundle | `daily/<D>/bundle.json` |
| Agent run | `daily/<D>/agents/run.json` |
| Report / references | `daily/<D>/report.md`, `daily/<D>/refs.json` |
| Health | `daily/<D>/health.json` |
| Manifest | `daily/<D>/manifest.json` |
| Queue | `daily/queue/requests/<id>.json`, `daily/queue/responses/<id>.json` |
| Registry (forecasts, `DAILY:<D>` analysis record) | `registry/registry.jsonl` (hash-chained) |
| Learning log / memory | `learning/learning.jsonl` |

## Manifest contents (`daily_manifest/2`)

- `information_cutoff`, `as_of`, `code_git_commit`, `code_dirty`, `provider`;
- `sources`: per source id — snapshots fetched / pinned fallback / unavailable, `storage`, `ai_use`,
  `redistribution`, `terms_status`; `sec_status`;
- `modules`: tool-output counts, ranked/excluded, forecast proposals, per-role status;
- `stages` (latest invocation): status, `wall_s`, `cpu_s` per step;
- `invocations[]` (append-only across resumes): label, start/end (Lisbon), exit code, `wall_s`, `cpu_s`
  (self + children), `peak_rss_mb`, network request counts by host, LLM counts (`requests_written`, `accepted`,
  `pending`, `rejected`, `system_abstentions`, `answered_by` = provenance `produced_by`), errors;
- `resource_note`: **token usage is NOT measurable from the box; the Grok Bot Usage % is readable only by Tiago.**
  Time spent by the routine turn authoring answers appears only as the gap between invocations (`host_answering_s`).

## Safety properties

- Idempotent per date: inputs and cutoff are pinned on the first invocation; request ids are deterministic;
  forecasts and the analysis record are registered once (a re-run after completion is a no-op unless the report
  bytes change, which supersedes the analysis record — never the forecasts).
- A per-date lock (`daily/<D>/.lock`) makes a concurrent second run exit 11 without doing anything.
- Exceptions are caught, recorded (`errors`, exit 2) and never hidden.

## Local check of the D-111 evidence (maintainer box, not the unattended turn)

Keys stay in `~/.config/invest-agent/` (mode `0600`), never in the repo or in chat. The cloud agent does not have them.

| File | Names read | Used for |
|---|---|---|
| `~/.config/invest-agent/env` (or `/home/box/.config/invest-agent/env` when that file exists) | `SEC_CONTACT_EMAIL` | SEC fetches. The wrapper loads this only |
| `~/.config/invest-agent/alpaca_paper.env` | `ALPACA_PAPER_KEY_ID`, `ALPACA_PAPER_SECRET_KEY` | in-memory SIP cross-check, Benzinga metadata, paper positions |

IEX bars are read from `$IEX_CACHE` or `/workspace/data-cache/iex`. On a box-env run the wrapper fills weekdays after the last cached session, up to the last completed US session before the as-of (D-133). It does not download a history when the cache is empty, and it does not keep the pcap. A day that was already pinned stays on that pin until `--refresh`. Calendar rows are read, not fetched, from `INVEST_AGENT_COLLECT_DIR` or `~/.local/share/invest-agent/collections` when the box env is on.

```bash
scripts/daily_routine.sh --label "d111 check"          # box env on; pins free evidence
# or, without touching the real registry:
scripts/daily_routine.sh --rehearsal scratch/rehearsal/d111 --label "d111"
```

In `daily/<D>/bundle.json` look for `T:price:validated:iex:`, `E:news:` and `E:portfolio:holdings`. In `debate/<D>/00_pacote.json` the `calendar` object should list meetings plus any 8-K, BLS, Fed or ECB rows that were already on disk. `price_validation.status` is `fail` when the in-memory SIP close differs from IEX by more than half a percent; the SIP series itself is not in the file. `manifest.json` → `free_evidence.gaps` lists what was missing. `--no-box-env` keeps the pre-28 Oct behaviour (those three keys absent unless a caller injects fixtures).

## DAC close (D-126)

The 07:30 pipeline does not decide that the debate finished. When `debate/<date>/READY_TO_CLOSE` exists, `scripts/daily_routine.sh` runs `python -m agent.debate.fan_in --root debate/<date> --close`. A DEGRADED result is logged and does not change the pipeline exit code. The explicit close is `python3 scripts/dac_close_day.py --root debate/<date> --close`. Since D-138 it accepts the file names the live DAC writes, derives drops from the packet and writes a `coverage` block; 2 Nov 2026 was the first real COMPLETE close. Nothing writes `READY_TO_CLOSE` yet, so the DAC routine should call the explicit close after the verdict (`DAC_OPERATIONS.md` §10.3).

Free-evidence fallbacks (D-137, D-139): X and GDELT use a labelled stale file of up to 3 days when the same-day one is missing, never one retrieved after the cutoff; the packet `calendar.bea` section comes from `bea_release_calendar`; the Polymarket snapshot is taken first in the collection.

## Rehearsal (for maintainers, not for the routine)

`scripts/daily_routine.sh --rehearsal scratch/rehearsal/<name>` copies `config/ data/ registry/ learning/
experiments/` into the scratch base once and runs there; the real registry is untouched and the base carries
`REHEARSAL_NOT_REAL.txt`. Use `--base-dir scratch/rehearsal/<name>` with `host_answer.py` and `daily_summary.py`.

## Rehearsal evidence (20 Oct 2026, scratch base `scratch/rehearsal/r1`, not committed)

See `docs/VALIDATION_STATUS.md` → "Daily routine rehearsal". Responses there were authored by the interactive
executor session (re-used, validated answers from the 20 Oct real run, labelled `rehearsal: executor simulating
unattended routine turn`), so the rehearsal verifies the mechanics, not unattended authoring.
