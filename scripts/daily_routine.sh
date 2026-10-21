#!/usr/bin/env bash
# Daily routine wrapper — see docs/DAILY_ROUTINE_RUNBOOK.md.
# Usage: scripts/daily_routine.sh [--as-of YYYY-MM-DD] [--label TEXT] [--rehearsal DIR]
#   --rehearsal DIR  run against a separate base dir (copied from the repo's config/, data/, registry/, learning/,
#                    experiments/ on first use) so the real registry is never touched. DIR must be under scratch/.
# Exit code = pipeline exit code: 0 complete, 10 awaiting host-session answers, 2 failed, 11 locked (another run active),
#             3 wrapper precondition failed.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 3
AS_OF="$(TZ=Europe/Lisbon date +%F)"; LABEL="${INVEST_AGENT_INVOCATION_LABEL:-manual}"; BASE="$REPO"; REHEARSAL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --as-of) AS_OF="$2"; shift 2;;
    --label) LABEL="$2"; shift 2;;
    --rehearsal) REHEARSAL="$2"; shift 2;;
    *) echo "unknown argument: $1" >&2; exit 3;;
  esac
done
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
  echo "env: SEC_CONTACT_EMAIL=$SEC ALPHAVANTAGE_API_KEY=$AV (values never printed)"
} | tee "$LOG"
START=$(date +%s)
INVEST_AGENT_INVOCATION_LABEL="$LABEL" "$PY" -m agent --base-dir "$BASE" daily --as-of "$AS_OF" --provider host_session 2>&1 | tee -a "$LOG"
CODE=${PIPESTATUS[0]}
{
  echo "exit_code=$CODE wall_s=$(( $(date +%s) - START )) end_lisbon=$(TZ=Europe/Lisbon date -Iseconds)"
  echo "manifest=$BASE/daily/$AS_OF/manifest.json"
  echo "report=$BASE/daily/$AS_OF/report.md"
  echo "log=$LOG"
  [ "$CODE" = 10 ] && echo "NEXT: answer the queue: $PY scripts/host_answer.py --base-dir $BASE list --as-of $AS_OF"
} | tee -a "$LOG"
exit "$CODE"
