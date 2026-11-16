#!/bin/bash
# Host drain loop: N days. Uses QNT p + draft weights when ROLE_host_QNT pnl is
# `better` and its Brier is not `worse`; otherwise climatology at weight 0.
# D-152/D-157: selected key day -> gate rc 10 (held for debate) or rc 11 (deferred until quota
# reset: drain stops the runner cleanly; never scripted). After timeout_hours a normal hold
# releases to this scripted path so host_wait never expires into DEGRADED.
cd /workspace/invest-agent; N=$1; i=0
while [ $i -lt $N ]; do
 o=$(/workspace/hs/peek.sh); id=$(echo "$o"|awk '/^ID/{print $2}'); day=$(echo "$o"|awk '/^ID/{print $4}')
 [ -z "$id" ] && { echo "NOPEND"; echo "$o"|tail -3; exit 1; }
 python3 -m scripts.historical_sim.keyday gate "$id" >/dev/null 2>>/tmp/keyday_gate.err; g=$?
 # D-155/D-157: 10 = held for debate, 11 = deferred until quota reset (stop runner; never scripted),
 # 1 = scripted host. Anything else (70 = gate crash, …) is logged + alerted and retried.
 if [ $g -ne 10 ] && [ $g -ne 11 ] && [ $g -ne 1 ]; then
   crashes=$(( ${crashes:-0} + 1 ))
   echo "$(date -Is) KEYDAY_GATE_ERROR rc=$g id=$id day=$day try=$crashes" | tee -a /workspace/hs/keyday_gate_alerts.log
   [ $crashes -ge 10 ] && { echo "KEYDAY_GATE_FAILING $id $day (runner left waiting; not restarted)"; exit 5; }
   sleep 60; continue
 fi
 crashes=0
 if [ $g -eq 11 ]; then
   echo "$(date -Is) KEYDAY_DEFER $id $day (quota reserve; stopping runner cleanly, no scripted fallback)" | tee -a /workspace/hs/keyday_defer_stop.log
   /workspace/hs/keyday_defer_stop.sh
   exit 0
 fi
 if [ $g -eq 10 ]; then
   pgrep -f 'scripts.historical_sim.advanced' >/dev/null || { echo "RUNNER_GONE"; exit 2; }
   [ -f /workspace/hs/STOP_DRAIN ] && exit 0
   # D-157: an existing defer hold also surfaces as DEFER on re-entry; if a hold file says defer, stop.
   if [ -f "studies/historical_sim/advanced_lived/host_queue/requests/${id}.hold" ] \
      && grep -q 'defer_until_reset' "studies/historical_sim/advanced_lived/host_queue/requests/${id}.hold" 2>/dev/null; then
     echo "$(date -Is) KEYDAY_DEFER_HOLD $id $day"; /workspace/hs/keyday_defer_stop.sh; exit 0
   fi
   echo "$(date -Is) KEYDAY_HELD $id $day"; sleep 30; continue
 fi
 mapfile -t args < <(python3 /workspace/hs/choose_answer.py "$id")
 rc=${PIPESTATUS[0]}
 [ $rc -eq 3 ] || [ ${#args[@]} -eq 0 ] && { echo "NOTARGETS $id $day"; echo "$o"; exit 3; }
 [ $rc -ne 0 ] && { echo "CHOOSEFAIL $id $day rc=$rc"; echo "$o"; exit 4; }
 if [[ "${args[0]}" == *"BASE_M0_RECAL"* ]]; then
   obj="No packet contradiction; COT descriptive only; BASE_M0_RECAL selected from bt:cumulative brier better"
   les="Use PIT-recalibrated BASE/M0 p while its Brier is better; weight 0 unless pnl is also better; cite promoted ML channels only"
 elif [[ "${args[0]}" == *"ROLE_host_QNT"* ]]; then
   obj="No packet contradiction; COT descriptive only; QNT channel selected from bt:cumulative pnl better"
   les="Use ROLE_host_QNT p while pnl is better and Brier is not worse; keep draft weights; cite promoted ML channels only"
 else
   obj="No packet contradiction; COT descriptive only; no edge beyond base rate"
   les="Hold climatology absent a demonstrated second channel"
 fi
 r=$(python3 /workspace/hs/ans.py $id "${args[@]}" -o "$obj" -l "$les" -m 000)
 echo "$day $id $(echo $r|head -c 150)"; i=$((i+1))
done
