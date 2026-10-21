"""Daily intelligence report: deterministic pipeline + host-session LLM queue + learning loop.
Stages: inputs (pinned snapshots) -> bundle (precomputed tool outputs/evidence) -> agents (DAG) ->
forecasts (deterministic, gated) -> evaluation of matured forecasts -> report -> health. Idempotent per as_of."""
