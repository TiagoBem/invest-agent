# Key-day DAC debates (D-152, protocol D-154 `blind_r0_reveal_r1`)

The scripted host answers ordinary days. On a selected key day (`selected.json`) the drain does not answer:
`keyday gate` parks the runner (`host_queue/requests/<id>.hold`, runner started with `--host-hold-max 21600`).

## Files (who may read what)
| Path | Audience | Content |
|---|---|---|
| `requests/<day>_<id>.md` / `.json` | all six bots (round 0) | neutral PIT label, INJECT, prompt, target names, packet (with the PIT scheduled-FOMC event on FOMC days), backtest aggregate verdicts. **No** scripted-host shadow p, **no** rule_draft m0/role p, **no** BASE p. |
| `requests/<day>_<id>.reveal.md` / `.json` | written only by `keyday reveal` (round 1) | scripted-host shadow, BASE, full rule_draft, full bt:cumulative, answer schema. |
| `private/` , `selected.json`, `ledger.jsonl`, `calendar_full.json` | ORQ only, never relayed | hindsight selection labels (crisis names), shadow, pre-reveal copy. |
| `answers/<id>/QNT.r0.json`, `MAC.r0.json` | QNT / MAC | round-0 blind commit (`{"role","round":0,"targets":{S:{p,why,evidence}}}`). |
| `answers/<id>/<ROLE>.json` | each role | round-1 output (QNT/MAC revision, ADV, JUI, RSK, EXE). |

Bot-facing text never carries a hindsight label (e.g. a crisis name or "first cut"): only `scheduled FOMC decision`,
`CPI release`, `first-Friday payrolls proxy` or `selected key day`. Prose outside the packet (INJECT, prompt,
standing rules, lessons) is scrubbed of ISO dates after the as-of and of years after its year.

## ORQ relay, per key day
1. `python3 -m scripts.historical_sim.keyday status` -> `holds` non-empty = a debate is waiting (`ledger.jsonl`
   `event: held`, `request_file`, `protocol`).
2. **Round 0 (blind).** Send `requests/<day>_<id>.md` to QNT and MAC (independently; no other bot's output). Each writes
   `answers/<id>/<ROLE>.r0.json`. Do not relay host_queue/, private/ or the ledger.
3. **Reveal.** `python3 -m scripts.historical_sim.keyday reveal <id>` -> refuses unless both round-0 files exist;
   logs their sha256, mtime and p (`event: revealed`), then writes `requests/<day>_<id>.reveal.md`.
   `--force "<reason>"` reveals with a missing commit and logs the reason (use only to save the day before the deadline).
4. **Round 1.** Send round 0 + reveal to ADV (fresh context: thesis + packet facts only), JUI, RSK, EXE, and to QNT/MAC
   for revision (say what changed vs the committed round-0 p and why; conformity is not a reason).
5. Assemble one JSON in `answer_schema` (targets per series with m0_after, weight |w|<=0.03, roles QNT/MAC p+why,
   adv_attack, evidence ids from the round-0 `packet.evidence_ids`; top-level roles block; one-sentence lesson).
6. `python3 -m scripts.historical_sim.keyday answer <id> <file.json>` -> refuses a blind request that was not revealed;
   key-day-only evidence ids (e.g. `evt:fomc_scheduled_decision:<day>` while the runner predates D-154) are accepted,
   kept as `keyday_evidence` and removed from `evidence` so the runner does not mark the day DEGRADED.
   The response provenance records the protocol and round-0 hashes.
7. After the next key day settles, `python3 -m scripts.historical_sim.keyday inject --out INJECT_<day>.md` gives the
   PIT INJECT; the next request already carries it.

Requests held before D-154 (no `protocol` in the held ledger row) keep the legacy single-file flow: `answer` works
without `reveal`.

## Tournament early stop and compact relay (D-172)
Applies only to tournaments sealed by `keyday_tournament sync` after D-172: the sync appends a ledger event
`{"event": "policy", "key": "keyday_early_stop", "tol": 0.01, "min_round": 2, "compact_relay": true,
"climatology": <packet bt:climatology base_rate_up of the series>}`. Key days answered before D-172 have no such
event and their recorded state is unchanged (verified on all 10 answered series). Live DAC tournaments never
write the event.

Rule, evaluated per series by `agent.debate.tournament.compute` after every complete round n >= 2 (complete
means every expected bot wrote `R<n>/<ROLE>.json` **and** `R<n>/JUI_ruling.json` exists whenever round n-1 raised
a material attack; the rule never fires before the rulings are in):
1. No thesis was eliminated or withdrawn in round n.
2. For every role, the multiset of its live theses' p moved by at most `tol` (0.01) versus the end of round n-1
   (a revision with |dp| <= 0.01 counts as unchanged; the number of live theses per role is unchanged).
3. No stance change: the side of each live thesis relative to climatology (above / within `tol` / below the
   policy `climatology`, or the thesis `baseline` when absent) is unchanged.
4. The usefulness leader (`usefulness_key`) is owned by the same role with the same side.

If all four hold, the attack phase closes (`early_stop` ledger event with the round, reason and the count of
material attacks raised in round n that remain unadjudicated). Then: one survivor -> winner; several survivors
all within `tol` of climatology -> F is skipped (`f_skipped`) and the deterministic usefulness key picks the
winner, which goes straight to RSK `SIZE`; otherwise the normal F ranking runs. Any elimination, p move above
`tol`, stance or leader change keeps the debate going with no round cap (owner doctrine: debate continues while
more challenge still changes the decision). The D-124 convergence rule (a round with no new material attack and
no change) still applies first.

Compact relay: `_to_<ROLE>_R<n>.json` keeps the same keys but `live_theses_of_others` carries only opponents'
theses that are new or revised since the previous round (all of them in R1), trimmed to the fields needed to
attack (`thesis_id, kind, question, p, baseline, mechanism<=320 chars, evidence_ids, horizon`, trade levels);
unchanged ones appear as `unchanged_others: {id: p}`. `attacks_on_you` and `history_since_last` are trimmed
the same way and `your_live_p` lists the bot's own live p. `_to_<ROLE>_F.json` trims survivors likewise.
Every compact delta has `"compact": true`.

Replay of the answered key days with the policy applied offline (copies only): every series would have
stopped at R2 with F skipped and the same final p (2016-11-09 ran R1-R6 + F; 2019-06-19 ran R1-R4 + F;
2018-02-05, 2018-12-19 and 2019-07-31 ran R1-R3 + F).

## events_today on FOMC days
The packet as-of is 21:00 UTC; the statement is released ~18:00/19:00 UTC (14:00 ET; 14:15 ET before 2013). The
scheduled decision is PIT (the Board publishes the calendar before the year), so `evt:fomc_scheduled_decision:<day>`
is shown with `release_utc_approx`, `released_before_cutoff` and `statement_in_corpus: false`. Statement text and
outcome are not in the corpus (coverage `fomc_statement_text: OUT`); the realised target only appears via the NY Fed
series on the next business day. Never fill it from memory. `keyday gate` adds the event to the bot-facing copy now;
`pit_context` puts it in every runner packet from the next clean runner restart (no lived day is rewritten).

Deadline: `timeout_hours` in `config.json` (3 h) for ordinary debate holds. After it the gate releases the day
to the scripted host (ledger `fallback`) and a late answer is refused. Holds with `defer_until_reset` never
time out (D-157). Budget: `max_debates` (22). Set `enabled: false` to stop debates.
Never edit `selected.json` for days already lived.


## defer_until_reset (D-157)

When `state/QUOTA_RESERVE_PAUSE` is on, a **new** selected key day is **not** released to the scripted host
(that burned irreplaceable days). `keyday gate` instead:

1. Writes `host_queue/requests/<id>.hold` with `"defer_until_reset": true` (no `timeout_hours` fallback).
2. Logs ledger `event: deferred` and writes `keyday/DEFER_UNTIL_RESET.json`.
3. Returns **rc 11 (DEFER)**. `/workspace/hs/clim_loop.sh` then runs `keyday_defer_stop.sh`, which sets
   `STOP_DRAIN` and SIGTERMs the lived runner **between days** so `--host-hold-max 21600` never expires into
   rule DEGRADED. Ordinary (non-key) days keep being answered by the scripted host until that moment.

Already-held debate days (no `defer_until_reset` on the hold file) are unchanged: they still honour
`timeout_hours` and can be answered with `keyday answer`.

`max_debates` is 22 (restored 9 Nov after a temporary cut to 6). Debates after the weekly reset are spread
under the quota reserve (one key day at a time).

### ORQ resume after Sunday 15 Nov 2026 16:40 Europe/Lisbon

Do this **after** `CheckSubscriptionUsage` shows the new week and the live reserve is healthy
(`python3 -m agent.ops.quota_reserve --usage-pct <n>` → no `QUOTA_RESERVE_PAUSE`):

1. Confirm tip: `python3 -m scripts.historical_sim.keyday status` (expect `defer_until_reset` set, or
   `last_day` just before the next selected day, typically `2016-06-23` before Brexit `2016-06-24`).
2. Remove the stop flags:
   - `rm -f /workspace/hs/STOP_DRAIN`
   - `rm -f studies/historical_sim/advanced_lived/keyday/DEFER_UNTIL_RESET.json`
   - Remove any orphan `host_queue/requests/<old_id>.hold` with `defer_until_reset` (a clean runner
     restart issues a **new** request id for the same day; that is fine).
3. Clean between-days restart (loads D-153 questions, D-154 scheduled-FOMC events, D-155 cost cutover):
   ```bash
   cd /workspace/invest-agent
   nohup .venv/bin/python3 -m scripts.historical_sim.advanced \
     --out-dir studies/historical_sim/advanced_lived \
     --host-queue studies/historical_sim/advanced_lived/host_queue \
     --host-wait 300 --host-hold-max 21600 --target 2026-10-27 \
     >> studies/historical_sim/advanced_lived/run.log 2>&1 &
   echo $! > studies/historical_sim/advanced_lived/runner.pid
   rm -f /workspace/hs/STOP_DRAIN
   nohup /workspace/hs/drain_forever.sh >/dev/null 2>&1 &
   ```
4. When `keyday status` shows a new `held` (not deferred) for the next selected day, run the **tournament**
   debate (`scripts.historical_sim.keyday_tournament` / D-156), then `keyday answer`. One key day per
   reserve slice; if the reserve trips again, D-157 defers the next one automatically.
5. Never rewrite lived days; never clear `fallback`/`answered` ledger rows; never push unless asked.

### Resume after owner-priority pause (23 Nov 2026, 00:02 WET)
Owner priority t579u: tooling first, then the simulation with everything in place. The runner and drain were
stopped cleanly between days (`/workspace/hs/keyday_defer_stop.sh`) with `last_day` **2020-03-06**;
the 2020-03-09 key day (`94fec5eadcc245b42f69594f`) was parked and its hold converted to `defer_until_reset`
(no timeout; ledger `deferred`, `DEFER_UNTIL_RESET.json`), so it can never fall back to the scripted host.
No debate was run for it. `control/status.json` phase `paused_quota`, reason
`owner priority: tooling before key days`. The next selected key days are 2020-03-09, 2020-03-16, 2020-03-23.
Resume only when the owner says so:
1. Set `control/status.json` phase `running` (reason + `resumed_at_lisbon`); confirm the quota ceiling in force.
2. Follow steps 1-3 of "ORQ resume after Sunday 15 Nov" above (stop flags, the `DEFER_UNTIL_RESET.json`
   marker and the orphan `94fec5eadcc245b42f69594f.hold` are the files involved; per the standing rule, show
   location + content to the owner before removing them). From D-171 the runner seeds its ML walk-forward cache
   from `data-cache/historical_sim/ml_wf_cache/hist_sim.pkl` (no ~10 min cold rebuild).
3. The restarted runner issues a new request id for 2020-03-09; `keyday gate` holds it as an ordinary debate
   (or defers again if `state/QUOTA_RESERVE_PAUSE` is present). Run it as a tournament: `keyday_tournament sync`
   now writes the D-172 policy (early stop + compact relay).
