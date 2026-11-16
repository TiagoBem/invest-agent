#!/bin/bash
# Keep the lived host drain answering so host_wait 300 never expires into rule DEGRADED.
# Repeats clim_loop.sh 40; on NOPEND / NOTARGETS waits and retries. Stop: touch /workspace/hs/STOP_DRAIN
while [ ! -f /workspace/hs/STOP_DRAIN ]; do
  pgrep -f 'scripts.historical_sim.advanced' >/dev/null || { echo "$(date -Is) RUNNER_GONE"; exit 2; }
  if pgrep -f '/workspace/hs/clim_loop.sh' >/dev/null; then sleep 20; continue; fi
  /workspace/hs/clim_loop.sh 40 >> /tmp/clim_loop_forever.log 2>&1
  echo "$(date -Is) loop exit $?" >> /tmp/clim_loop_forever.log
  sleep 5
done
echo "$(date -Is) STOP_DRAIN seen" >> /tmp/clim_loop_forever.log
