# Dreaming job (D-131)

This job reads the last few `debate/<date>/` folders and, when a ledger path is passed, the count of Alpaca `mark` rows. It writes `docs/proposals/DREAM_<date>.md` or a file under `learning/`. The file is a proposal. It does not change a prompt, a schema, or a role brief.

It does not start the historical simulation and it does not drain a host queue. A `paused_quota` status stays as it is.

```bash
python3 scripts/dac_dreaming.py --debate debate --out docs/proposals --days 5
```

Optional cron text for ORQ, not enabled by this change:

```
0 18 * * 6  python3 scripts/dac_dreaming.py --debate debate --out docs/proposals --days 5
```

A person reviews each bullet before anything is copied into `debate/catalogo_objecoes.md` or a role brief.
