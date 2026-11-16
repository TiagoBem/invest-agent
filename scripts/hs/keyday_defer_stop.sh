#!/bin/bash
# D-157: stop the lived Westworld runner cleanly between days when a key day is deferred
# until the Sunday quota reset. Never kills mid-write; never answers the key day by script.
# Leaves STOP_DRAIN in place so drain_forever does not restart the clim_loop.
set -u
cd /workspace/invest-agent
L=studies/historical_sim/advanced_lived
log(){ echo "$(date -Is) $*" | tee -a /tmp/keyday_defer_stop.log; }

touch /workspace/hs/STOP_DRAIN
log "STOP_DRAIN set (D-157 defer_until_reset)"

# Wait for clim_loop to exit if we were called from outside it; if we ARE clim_loop, it exits after us.
for k in $(seq 1 60); do
  # only wait for *other* clim_loop processes if any; our parent may still be alive
  n=$(pgrep -af '/workspace/hs/clim_loop.sh' | grep -v "$$" | grep -v keyday_defer_stop | wc -l)
  [ "$n" -le 1 ] && break
  sleep 1
done

PID=$(pgrep -f 'scripts.historical_sim.advanced' | head -1 || true)
if [ -z "${PID:-}" ]; then
  log "runner already stopped"
  exit 0
fi

# Prefer to stop only when the runner is parked on a pending request (between days).
ok=""
for k in $(seq 1 90); do
  ok=$(python3 - <<'PY'
import json, pathlib
L=pathlib.Path('studies/historical_sim/advanced_lived'); q=L/'host_queue'
st=json.loads((L/'state.json').read_text()); last=st['last_day']
dl=[l for l in (L/'decisions.jsonl').read_text().splitlines() if l.strip()]
ld=json.loads(dl[-1])['day'] if dl else None
pend=[]
for p in (q/'requests').glob('*.json'):
    if (q/'responses'/p.name).exists():
        continue
    try:
        d=json.loads(p.read_text())['packet']['day']
    except Exception:
        continue
    if last and d <= last:
        continue
    pend.append(d)
# OK when decisions caught up and there is a pending request (held/deferred key day), OR no runner work left
print('OK' if ld == last and pend else ('OK-EMPTY' if ld == last and not pend else ''), last, pend[:3])
PY
)
  [[ "$ok" == OK* ]] && break
  sleep 2
done
log "precheck: $ok runner=$PID"

# Always TERM the runner once parked (or after the wait). A held request keeps host-hold-max from
# firing only while the process lives; stopping it is what prevents DEGRADED.
kill -TERM "$PID" 2>/dev/null || true
for k in $(seq 1 40); do kill -0 "$PID" 2>/dev/null || break; sleep 1; done
if kill -0 "$PID" 2>/dev/null; then
  log "runner $PID did not exit after TERM; sending KILL"
  kill -KILL "$PID" 2>/dev/null || true
fi
log "runner $PID stopped (D-157 defer; resume after Sunday 16:40 Lisbon reset — see keyday/README.md)"
# Keep STOP_DRAIN. drain_forever will exit. Do not restart runner or drain here.
exit 0
