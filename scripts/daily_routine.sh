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
if [ ! -x "$PY" ]; then
  PY="$REPO/.venv/bin/python3"
fi
if [ ! -x "$PY" ]; then
  # D-170 (K19/K21): a box restore can wipe .venv; try one self-heal before failing.
  echo "precondition: no Python at $REPO/.venv; running scripts/ensure_venv.sh" >&2
  "$REPO/scripts/ensure_venv.sh" >&2 || true
  PY="$REPO/.venv/bin/python"
  [ -x "$PY" ] || PY="$REPO/.venv/bin/python3"
fi
[ -x "$PY" ] || { echo "precondition: no Python at $REPO/.venv/bin/python or python3 (ensure_venv.sh failed)" >&2; exit 3; }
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
# D-155: per-step wall time (the 9 Nov run took 3030 s with no step timings) and a code fingerprint (that run used a
# tree with 93 uncommitted changes). The fingerprint lists dirty code paths; it does not block the run.
TIMINGS="$LOGDIR/timings_$TS.jsonl"
step_t0=0
step_begin() { STEP="$1"; step_t0=$(date +%s); echo "step_begin $STEP $(TZ=Europe/Lisbon date +%T)" | tee -a "$LOG"; }
step_end() {
  local rc="$1" dt=$(( $(date +%s) - step_t0 ))
  echo "step_end $STEP rc=$rc wall_s=$dt" | tee -a "$LOG"
  printf '{"step":"%s","rc":%s,"wall_s":%s,"end_lisbon":"%s"}\n' "$STEP" "$rc" "$dt" "$(TZ=Europe/Lisbon date -Iseconds)" >> "$TIMINGS"
}
DIRTY_CODE="$(git -C "$REPO" status --porcelain -- agent scripts 2>/dev/null | wc -l)"
echo "code_fingerprint head=$(git -C "$REPO" rev-parse HEAD) dirty_code_files=$DIRTY_CODE" | tee -a "$LOG"
# D-155: RF/XGB training (~9.5 min per pass, run twice per morning) moved to the nightly job scripts/ml_nightly.py.
# The morning uses data-cache/ml_channels/<as_of>.json when its made-days match; otherwise the ML channels are
# skipped this morning (labelled gap) instead of blocking the report. INVEST_AGENT_MORNING_ML=1 restores training.
if [ "${INVEST_AGENT_MORNING_ML:-0}" != 1 ] && [ ! -f "$REPO/data-cache/ml_channels/$AS_OF.json" ]; then
  export INVEST_AGENT_ML_CHANNELS=""
  echo "ml_channels: no nightly precompute for $AS_OF; skipped this morning (gap, not an error)" | tee -a "$LOG"
fi
# The morning pipeline used to read only IEX days already on disk, so a cache that stopped
# on 2026-10-27 stayed there. Fill weekdays after the last cached session. An empty cache
# is not backfilled. The pcap is not stored.
if [ "$BOX_ENV" = 1 ]; then
  step_begin iex_forward_fill
  echo "iex_hist_forward_fill through=$AS_OF" | tee -a "$LOG"
  # D-149: exit 3 = only the newest session is not in the IEX index yet (T+1 upload lag); refill later with
  # scripts/dac_repack.py --as-of "$AS_OF" --write before the DAC.
  # D-155: bounded (a 5-day backlog after the 4-6 Nov outage cost ~20 min on 9 Nov); the nightly job catches up.
  timeout 1200 "$PY" -m agent.prices.iex_recent --through "$AS_OF" --fetch >> "$LOG" 2>&1
  IEX_RC=$?
  if [ "$IEX_RC" = 3 ]; then
    echo "iex_hist_forward_fill pending: newest session not published by IEX yet; the pipeline keeps the cache" | tee -a "$LOG"
  elif [ "$IEX_RC" != 0 ]; then
    echo "iex_hist_forward_fill failed; the pipeline keeps the cache" | tee -a "$LOG"
  fi
  step_end "$IEX_RC"
  # D-163: once any newly published HIST day is on disk, settle leftover theses (e.g. 9 Nov IEF
  # waited on the empty 2026-11-09 cache bar). Append-only; does not rewrite unresolved notes.
  step_begin board_settle
  # D-175: IEX HIST is withdrawn (HTTP 403 since ~10 Nov); settle equity theses from two Alpaca feeds in memory
  # (derived labels only) and cross-check SEC FTD. --base-dir keeps a rehearsal off the real board (D-170 note).
  "$PY" -m agent.evaluation.bot_board --base-dir "$BASE" --refresh --alpaca-fallback >> "$LOG" 2>&1 || echo "board_settle failed (theses wait for HIST)" | tee -a "$LOG"
  step_end "$?"
  # D-174: refresh the debate eval gate report (read-only evidence; routes are applied by the callers).
  "$PY" -m agent.evaluation.debate_gate --base-dir "$BASE" report --write > /dev/null 2>> "$LOG" || echo "debate_gate report failed" | tee -a "$LOG"
  # D-180: E3 shadow scoring (anchor + DAC average on promoted model questions); shadow only, never fatal.
  "$PY" -m agent.evaluation.shadow_pool --base-dir "$BASE" refresh > /dev/null 2>> "$LOG" || echo "shadow_pool refresh failed" | tee -a "$LOG"
  # D-148: refresh the free PIT cache (Treasury, ECB, NY Fed target) so the live model questions are made on the
  # newest observation and matured ones can settle. The pipeline registers / settles them (packet key model_questions).
  step_begin model_questions_cache_refresh
  echo "model_questions_cache_refresh" | tee -a "$LOG"
  # D-155: refresh the cache only; the block itself is built once, inside the pipeline (it was built twice).
  INVEST_AGENT_ML_CHANNELS="" timeout 900 "$PY" -m agent.evaluation.model_questions --as-of "$AS_OF" --refresh --dry-run > /dev/null 2>> "$LOG"
  MQ_RC=$?
  [ "$MQ_RC" = 0 ] || echo "model_questions refresh failed (rc=$MQ_RC); the pipeline uses the cache on disk" | tee -a "$LOG"
  step_end "$MQ_RC"
fi
step_begin pipeline
INVEST_AGENT_INVOCATION_LABEL="$LABEL" "$PY" -m agent --base-dir "$BASE" daily --as-of "$AS_OF" --provider host_session 2>&1 | tee -a "$LOG"
CODE=${PIPESTATUS[0]}
step_end "$CODE"
# D-155/D-161/D-165: pending report on exit 10 (waiting on roles) and exit 2 (failed).
# The pipeline also writes it; the wrapper refreshes report.md if the first pass was hollow.
if [ "$CODE" = 10 ] || [ "$CODE" = 2 ]; then
  step_begin report_pending
  "$PY" scripts/daily_report_pending.py --base-dir "$BASE" --as-of "$AS_OF" >> "$LOG" 2>&1
  step_end "$?"
fi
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
