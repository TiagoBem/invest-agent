# Agent research layer: architecture (M1 slice, 2026-10-19)

Complements `ARCHITECTURE.md` (data, contracts, PIT store, registries), which is unchanged. Code: `agent/agents/`. Roles: `AGENT_ROLES.md`.

## Flow (one run)
```
bundle (pinned snapshots: SEC companyfacts/submissions, Treasury par curve, Yahoo price [flagged])
  → ToolRegistry: deterministic outputs T:<tool>:… (value, unit, inputs, sources, available_at)
  → evidence items E:… (10-K, facts, assumption set, quality checks, missing data)
  → per role, in fixed ORDER: build_packet(spec)            ← licence ai_use gate + PIT cutoff filter + leakage guard
       → required evidence missing? → system abstention, no LLM call
       → provider.complete(request)  (request_id = hash of role, spec, prompt, packet, attempt, errors)
       → validate_output (schema, claim rules, citations, no digits, prohibited language, conflicts)
       → invalid → one retry with the errors → still invalid → abstain(invalid_output_after_retry)
       → ProviderUnavailable/Timeout/Disabled → abstain(provider_*)
       → ProviderPending (host-session) → stop, return awaiting_host_response; re-run resumes
  → forecast_gate (deterministic) → auditor cannot override
  → run.json (steps, attempts, provenance, conflicts, abstentions, dependency graph)
  → report.md + refs.json (every number rendered by the system from a cited tool output, citation lint)
  → core.json → research_core_sha256 (provider-independent) → registry (analysis + forecast or forecast_abstention)
```

## Key properties
- **Agents never write numbers.** Digits in statements are rejected (dates and identifiers exempt). Quantities enter only through `value_refs`, and the renderer prints them from the tool output, so an agent cannot misquote or invent a value.
- **Claim types** (`agent/agents/claims.py`): observed_fact, source_reported_estimate, model_derived_estimate, assumption, interpretation, recommendation (coordinator only, research actions only), unknown (needs `unknown_reason`). Each type has citation rules enforced in `validate.py`.
- **Licence gate:** a source reaches a packet only if its contract has `allowed_ai_use=True`, or `None` plus an explicit recorded override. `False` (FRED) can never be overridden (tested). Excluded items are listed in the packet and report and cannot be cited.
- **Point in time:** every item carries `available_at`. Items after the cutoff are dropped and `assert_point_in_time` raises `LeakageError` if any slips through (tested).
- **Conflicts:** `contradicts` edges must be surfaced by the coordinator with a resolution; hiding one is a validation error.
- **Correlation:** agreement between agents is not independent evidence. The report shows the dependency edges and the pairwise overlap (Jaccard) of evidence bases.
- **Determinism:** same inputs → same request ids → resume and offline replay. The real run's replay reproduces `research_core_sha256` exactly (test `tests/test_research_replay.py`).

## Providers (`agent/agents/providers.py`, config `config/llm_provider.json`)
| Provider | Use | Status |
|---|---|---|
| `NullProvider` | Always unavailable → every role abstains | Works; default for tests |
| `ReplayProvider(dir)` | Responses keyed by request id; offline reproduction | Works; used for registration |
| `HostSessionProvider(queue)` | Writes `requests/<id>.json`; reads `responses/<id>.json` (`{"output", "provenance"}`); provider `grok-bot-host-session`, model `unreported` | **Works interactively** (real run below). Unattended operation unverified |
| `OpenAICompatibleProvider` | Any documented OpenAI-compatible endpoint | **Disabled**: requires `enabled=true`, key env var present, `spend_cap_usd > 0`, base_url and model. No key exists; refusal path tested |

## Real end-to-end run: `research/AAPL/RUN-20261019-host` (local only)
- Question: "What do AAPL's SEC filings and our deterministic valuation tools support, what is contested, and is any forecast registrable?" As of 2026-10-19, cutoff 2026-10-19T23:59:59+01:00, assumptions `A:AAPL:v2` (draft), methodology m0.2.0, risk-free from the Treasury snapshot.
- The Grok Bot executor session answered every queued request from the packet only (timestamps 23:25–23:28 Lisbon in each response's `provenance`). Two first answers were rejected by the validator and fixed on retry (FA: an observed_fact citing check counts; Auditor: an uncited claim). A first full attempt failed the report lint (digits in the Treasury label) and is kept as `RUN-20261019-host-attempt1-lintfail`.
- Outcome: 5/5 roles ok, 25 claims; 1 conflict surfaced (RED-3 vs FAN-6, growth characterisation, `both_partially`); price evidence excluded by the licence gate, so valuation-vs-price is **unknown** (RED-5, COO-4); forecast gate **abstain** (Yahoo unvalidated) → `FCA:AAPL:agent_research:v1`; analysis → `RES:AAPL:agent_research:v1` (`research_core_sha256 16987af3…`).

## Existing Grok Bot access and LLM cost assessment
Labels: **verified** (observed in this environment), **documented** (public docs read 19 Oct: cursor.com/help/grok-bot/plans, cursor.com/docs/grok-bot, a Cursor staff forum answer), **assumed**. I did not have the addendum's text verbatim, so the seven points below are my reading of it; adjust if they differ.

1. **What access exists.** Tiago's Grok Bot is included in his Cursor Pro plan (user-reported; the docs say legacy Pro includes Grok Bot with a weekly usage pool below Pro+ — documented). Usage resets weekly (documented).
2. **Programmatic model access from the code.** None. No documented provider key is set (OPENAI, XAI, ANTHROPIC, GROQ, GEMINI, GOOGLE, MISTRAL, OPENROUTER all absent, checked with `test -n` — verified). Internal tokens, cookies and undocumented endpoints were not searched for or used (by design). The Grok API is billed separately from the included pool (documented), so it would be a new cost requiring Tiago's approval.
3. **Session mode feasibility.** Verified interactively: the code queues requests and a Grok Bot session answers them; a complete five-role run took about three minutes of session time. It is "the bot doing the reasoning by hand", not an API: quality depends on the session following the packet, which the validator enforces structurally but not semantically.
4. **Unattended/scheduled runs.** Unverified. Grok Bot automations exist and are metered to the same weekly pool (documented: `grok-bot-automation`). Whether a scheduled routine can reliably answer a queue without Tiago present has not been tested. The 07:30 pilot routine is the only scheduled job and is unrelated.
5. **Cost and quota.** Tiago's Usage reading: about 2% on 19 Oct ~11:10 and 8–9% at ~23:22 Lisbon (user-reported, coarse; this whole day's work, not just the agent run). Not converted to tokens or euros; the platform exposes no per-run figure to the code (unknown). Overflow beyond the weekly pool can be billed as Cursor on-demand usage unless the on-demand limit is $0 (documented) → **Tiago should confirm his on-demand limit is $0.** Subagents and automations draw from the same pool (documented for automations; assumed for subagents). Cursor cloud agents launched by Grok Bot count against the Cursor plan instead (documented; none were used).
6. **Limits and risks.** Weekly pool exhaustion pauses research (no fallback without a paid key). The session can make reasoning errors; the validator, citation rules and abstentions limit the damage, and replay makes every run auditable. Responses carry `model: unreported` because the platform does not report it to the code.
7. **Smallest next experiments.** (a) Tiago reads Usage immediately before and after one replay-free host-session run of the same question (five roles) → coarse per-run delta. (b) One Grok Bot automation that runs `agent research` and answers the queue unattended, with no other work in the window → verifies or refutes unattended mode. (c) Only if Tiago approves a key and spend cap: one `OpenAICompatibleProvider` run with `spend_cap_usd` small, compared against the replay fixture.
