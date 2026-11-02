#!/usr/bin/env bash
# Lived DAC+M0 pass. NYSE sessions 2000-01-03 through 2026-10-27.
#
# START THIS ONLY TOGETHER WITH A RESPONDER that writes
#   studies/historical_sim/advanced_lived/debate_queue/<YYYY-MM-DD>/response.json
# while this process waits. A launch with nobody filling response.json records
# debate_timeout for every finished session. The default resume does not reopen
# those days and does not reopen days already debated (ok / m0_gate_rejected).
# To re-open timeout, malformed, and unavailable days later:
#   bash scripts/historical_sim/run_advanced.sh --retry-timeouts
# Replace response.json for that date first. The retry appends a new row; it
# does not rewrite the hash chain or the rule_dac_v1 tree.
#
# Does not open studies/historical_sim/ledger.jsonl, progress.json, or anything
# under studies/historical_sim/advanced/ (rule_dac_v1 baseline: decisions.jsonl,
# lessons.jsonl, progress_advanced.json, state.json).
#
# Max-reasoning hosts: set HIST_SIM_DEBATE_WAIT to 120-300 (default 180).
# 6,742 sessions * 180s is about 337h if every session uses the full wait;
# about 19h if replies arrive in ~10s; about 56h at a 30s wait.
# Private tree (D-134): studies/historical_sim/advanced_lived/ is owned by the host-queue runner
# (advanced.py --out-dir); this runner refuses it and refuses paused_quota. Pass e.g.
#   --studies-dir studies/historical_sim/advanced_lived_fq
# The clock does not sleep on weekends. Paper / experience only. No API key is read.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO"
PY="$REPO/.venv/bin/python"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi
WAIT="${HIST_SIM_DEBATE_WAIT:-180}"
exec "$PY" "$REPO/scripts/historical_sim/cli.py" \
  --mode advanced \
  --from 2000-01-03 \
  --step daily \
  --wait-seconds "$WAIT" \
  "$@"
