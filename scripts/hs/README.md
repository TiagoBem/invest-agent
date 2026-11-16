# Lived Westworld host-drain scripts (runtime: `/workspace/hs/`)

Canonical copies for git. After pull/edit, install with:

```bash
cp scripts/hs/clim_loop.sh scripts/hs/keyday_defer_stop.sh scripts/hs/drain_forever.sh /workspace/hs/
chmod +x /workspace/hs/*.sh
```

D-157: `clim_loop.sh` handles gate rc 11 (DEFER); `keyday_defer_stop.sh` stops the runner between days.
