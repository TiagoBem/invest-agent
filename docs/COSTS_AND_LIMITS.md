# Costs and limits (updated 20 Oct 2026)

## Money spent
**€0 / $0.** No paid API, subscription, sign-up or cloud resource has been used. No provider API key exists in the environment.

## Measured usage (the only measurements available)
| When (Lisbon) | Reading | Source | Notes |
|---|---|---|---|
| 19 Oct ~11:10 | Grok Bot Usage ≈ 2% | Tiago, user-reported | Coarse percentage of the weekly pool |
| 19 Oct ~23:22 | Grok Bot Usage ≈ 8–9% | Tiago, user-reported | Covers all of 19 Oct work, not one run |

Nothing else is measured. Percentages are **not** converted to tokens or euros. The code cannot see per-run usage (platform exposes none to it).

## Estimates (labelled, not measured)
- A five-role host-session run took ~3 minutes of session time (observed duration, not cost).
- First daily run (20 Oct): input fetch ~45 s (29 HTTP requests: 27 SEC at ≤4 req/s, Treasury, ECB); host-session
  answering of 6 LLM roles across 4 layers ~5 minutes of session time (observed, not cost). Usage share: **unknown**.
- Per-run usage share: **unknown**. Smallest experiment: Tiago reads Usage before and after one isolated run.

## Platform limits (documented, public docs read 19 Oct)
- Grok Bot is included in Cursor Pro with a weekly usage pool; resets weekly (cursor.com/help/grok-bot/plans).
- Overflow beyond the pool can be billed as on-demand usage unless the on-demand limit is $0 → **owner should confirm $0**.
- **On-Demand state is UNKNOWN to the agent.** The agent cannot see Tiago's settings and makes no claim about them; confirmation requires Tiago's evidence (a screenshot or his reading of the setting).
- Grok Bot automations draw from the same pool; Cursor cloud agents launched by Grok Bot count against the Cursor plan (none used).
- The Grok API is billed separately (not used).

## Data-source limits
- SEC EDGAR: fair access ≤ 10 requests/second, declared User-Agent required.
- US Treasury, ECB: public files; no stated quotas found; fetched at most daily.
- GDELT DOC API: one request per five seconds (HTTP 429 observed 20 Oct). Alpha Vantage free key: ~25 requests/day
  (not used; needs sign-up). CoinGecko keyless: low shared limits, no storage without a paid plan.
- See `DATA_SOURCES.md` for terms.

## Cost controls in code
- `OpenAICompatibleProvider` refuses unless enabled + key present + `spend_cap_usd > 0` (tested).
- Host-session and replay providers incur no API charges.

## Daily routine resource accounting (from 21 Oct)

- Each daily manifest records per invocation: wall time, CPU time (self + children), peak RSS, network requests by
  host and bytes, LLM requests written / answered (by responder label) / system-abstained.
- **Token usage is not measurable from the box.** The routine turn's own consumption appears to the agent only as
  elapsed time between invocations (`host_answering_s` in `scripts/daily_summary.py`). The Usage % is readable only
  by Tiago; the agent does not convert it to tokens or euros.
- Rehearsal 20 Oct (scratch base, 25-name universe, SEC pinned): pipeline wall ≈ 6.6 s over 5 invocations, CPU
  ≈ 5.3 s, peak RSS ≈ 110 MB, 2 network requests (Treasury, ECB), 6 host-session requests.
