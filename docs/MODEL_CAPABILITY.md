# Model and runtime capability — what can and cannot be confirmed (21 Oct 2026)

Written from inside the box by the research worker. Honest scope: only what is observable here.

| Capability | Status | How it is known |
|---|---|---|
| Which underlying model / version answers | **not confirmable** from inside the box | no API or file exposes it; the agent identifies only as Grok Bot |
| Context window size, reasoning effort, sampling settings | **not confirmable** | not exposed to the worker |
| Paid model providers / external LLM APIs | **not used** | no keys configured for them; policy: no paid providers |
| Deterministic research code (Python stdlib) | confirmed | test suite, reproducible reports with code hashes |
| Network access to official public sources (SEC, CFTC, EIA, Treasury, ECB, BIS, BLS, JKP) | confirmed | fetch manifests with sha256 |
| Long unattended runs | partially confirmed | daily routine test 21–27 Oct (see runbook); research jobs here ran minutes, not hours |
| Persistence across sessions | confirmed for files/git on the box | git history, data-cache |
| Calibration of any probability the agent states | **not established** | 0 matured forecasts (first 2026-11-19) |

Implication: reports must not rely on claims about model capability; every number comes from code and data that can be
re-run, and LLM-written prose is limited to explanation, never to evidence.
