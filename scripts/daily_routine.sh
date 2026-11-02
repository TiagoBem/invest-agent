#!/usr/bin/env bash
# Daily routine wrapper — see docs/DAILY_ROUTINE_RUNBOOK.md.
# Usage: scripts/daily_routine.sh [--as-of YYYY-MM-DD] [--label TEXT] [--rehearsal DIR] [--box-env] [--no-box-env]
#   --box-env        read SEC_CONTACT_EMAIL from the box env file (default since D-115; 28 Oct 2026)
#   --no-box-env     pinned test-week behaviour: do not read the box env file
#   --rehearsal DIR  run against a separate base dir (copied from the repo's config/, data/, registry/, learning/,
#                    experiments/ on first use) so the real registry is never touched. DIR must be under scratch/.
# Box env file (D-072 / D-115): /home/box/.config/invest-agent/env when that file exists, else
# ~/.config/invest-agent/env, unless INVEST_AGENT_ENV_FILE is set. Process env wins. The value is never printed.
# Exit code = pipeline exit code: 0 complete, 10 awaiting host-session answers, 2 failed, 11 locked (another run active),
#             3 wrapper precondition failed.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 3
AS_OF="$(TZ=Europe/Lisbon date +%F)"; LABEL="${INVEST_AGENT_INVOCATION_LABEL:-manual}"; BASE="$REPO"; REHEARSAL=""
BOX_ENV=1
while [ $# -gt 0 ]; do
  case "$1" in
    --as-of) AS_OF="$2"; shift 2;;
    --label) LABEL="$2"; shift 2;;
    --rehearsal) REHEARSAL="$2"; shift 2;;
    --box-env) BOX_ENV=1; shift;;
    --no-box-env) BOX_ENV=0; shift;;
    *) echo "unknown argument: $1" >&2; exit 3;;
  esac
done
if [ "$BOX_ENV" = 1 ]; then
  export INVEST_AGENT_DAILY_BOX_ENV=1
else
  unset INVEST_AGENT_DAILY_BOX_ENV
fi
PY="$REPO/.venv/bin/python"
[ -x "$PY" ] || { echo "precondition: $PY missing" >&2; exit 3; }
if [ -n "$REHEARSAL" ]; then
  case "$REHEARSAL" in scratch/*|"$REPO"/scratch/*) ;; *) echo "rehearsal dir must be under scratch/" >&2; exit 3;; esac
  BASE="$(cd "$REPO" && mkdir -p "$REHEARSAL" && cd "$REHEARSAL" && pwd)"
  for d in config data registry learning experiments; do
    [ -e "$BASE/$d" ] || { [ -e "$REPO/$d" ] && cp -a "$REPO/$d" "$BASE/$d"; }
  done
  echo "REHEARSAL base=$BASE (real registry untouched)" > "$BASE/REHEARSAL_NOT_REAL.txt"
  LABEL="rehearsal:$LABEL"
fi
TS="$(TZ=Europe/Lisbon date +%Y%m%dT%H%M%S)"
LOGDIR="$BASE/daily/$AS_OF/logs"; mkdir -p "$LOGDIR"; LOG="$LOGDIR/run_$TS.log"
SEC="unset"; test -n "${SEC_CONTACT_EMAIL:-}" && SEC="set"
AV="unset"; test -n "${ALPHAVANTAGE_API_KEY:-}" && AV="set"
{
  echo "start_lisbon=$(TZ=Europe/Lisbon date -Iseconds) as_of=$AS_OF base=$BASE label=$LABEL"
  echo "git_head=$(git -C "$REPO" rev-parse --short HEAD) dirty=$(git -C "$REPO" status --porcelain | wc -l)"
  echo "env: SEC_CONTACT_EMAIL=$SEC ALPHAVANTAGE_API_KEY=$AV (values never printed) box_env=${INVEST_AGENT_DAILY_BOX_ENV:-0} free_evidence=$([ "$BOX_ENV" = 1 ] && echo on || echo off)"
} | tee "$LOG"
START=$(date +%s)
# The morning pipeline used to read only IEX days already on disk, so a cache that stopped
# on 2026-10-27 stayed there. Fill weekdays after the last cached session. An empty cache
# is not backfilled. The pcap is not stored.
if [ "$BOX_ENV" = 1 ]; then
  echo "iex_hist_forward_fill through=$AS_OF" | tee -a "$LOG"
  "$PY" -m agent.prices.iex_recent --through "$AS_OF" --fetch >> "$LOG" 2>&1 || echo "iex_hist_forward_fill failed; the pipeline keeps the cache" | tee -a "$LOG"
fi
INVEST_AGENT_INVOCATION_LABEL="$LABEL" "$PY" -m agent --base-dir "$BASE" daily --as-of "$AS_OF" --provider host_session 2>&1 | tee -a "$LOG"
CODE=${PIPESTATUS[0]}
{
  echo "exit_code=$CODE wall_s=$(( $(date +%s) - START )) end_lisbon=$(TZ=Europe/Lisbon date -Iseconds)"
  echo "manifest=$BASE/daily/$AS_OF/manifest.json"
  echo "report=$BASE/daily/$AS_OF/report.md"
  echo "log=$LOG"
  [ "$CODE" = 10 ] && echo "NEXT: answer the queue: $PY scripts/host_answer.py --base-dir $BASE list --as-of $AS_OF"
  # D-126 fan-in runs only after ORQ marks the DAC day ready. The morning pipeline
  # does not close the debate, and a DEGRADED day does not change this exit code.
  if [ -f "$BASE/debate/$AS_OF/READY_TO_CLOSE" ]; then
    echo "dac_fan_in root=$BASE/debate/$AS_OF"
    "$PY" -m agent.debate.fan_in --root "$BASE/debate/$AS_OF" --close >> "$LOG" 2>&1 || true
  fi
} | tee -a "$LOG"
exit "$CODE"
