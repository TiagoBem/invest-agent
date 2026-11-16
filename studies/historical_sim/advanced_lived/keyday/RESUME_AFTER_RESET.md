# Resume after Sunday 15 Nov 2026 16:40 Europe/Lisbon (D-157)

1. `CheckSubscriptionUsage` → record usage with
   `python3 -m agent.ops.quota_reserve --usage-pct <n> --source "owner panel"`
   Confirm `state/QUOTA_RESERVE_PAUSE` is gone (or pause=false).
2. `python3 -m scripts.historical_sim.keyday status`
3. Clear stop / defer markers:
   ```bash
   rm -f /workspace/hs/STOP_DRAIN
   rm -f studies/historical_sim/advanced_lived/keyday/DEFER_UNTIL_RESET.json
   # orphan defer holds (old request ids) — safe to remove; runner will issue a new id
   rm -f studies/historical_sim/advanced_lived/host_queue/requests/*.hold
   ```
4. Start runner + drain (loads D-153 / D-154 / D-155):
   ```bash
   cd /workspace/invest-agent
   nohup .venv/bin/python3 -m scripts.historical_sim.advanced \
     --out-dir studies/historical_sim/advanced_lived \
     --host-queue studies/historical_sim/advanced_lived/host_queue \
     --host-wait 300 --host-hold-max 21600 --target 2026-10-27 \
     >> studies/historical_sim/advanced_lived/run.log 2>&1 &
   echo $! > studies/historical_sim/advanced_lived/runner.pid
   rm -f /workspace/hs/STOP_DRAIN
   nohup /workspace/hs/drain_forever.sh >/dev/null 2>&1 &
   ```
5. On each new `held` key day: run the tournament (`keyday_tournament`), then `keyday answer`.
   One debate at a time under the reserve; if the reserve trips again, D-157 defers automatically.
