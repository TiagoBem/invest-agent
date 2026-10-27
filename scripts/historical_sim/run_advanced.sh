#!/usr/bin/env bash
# Resume-safe overnight loop for the advanced daily historical sim.
# Does not touch studies/historical_sim/ledger.jsonl or progress.json.
#
# ORQ (or any executor) fills
#   studies/historical_sim/debate_queue/<YYYY-MM-DD>/response.json
# while this process waits. Default wait is 30s (HIST_SIM_DEBATE_WAIT).
# A missing response is debate_timeout for that session only; the clock still advances.
# Run the same command again to resume. Paper / experience only. No API key is read.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO"
PY="$REPO/.venv/bin/python"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi
WAIT="${HIST_SIM_DEBATE_WAIT:-30}"
exec "$PY" "$REPO/scripts/historical_sim/cli.py" \
  --mode advanced \
  --from 2000-01-03 \
  --step daily \
  --wait-seconds "$WAIT" \
  "$@"
