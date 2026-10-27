# Debate queue moved

The lived file-queue pass writes:

```
studies/historical_sim/advanced_lived/debate_queue/<YYYY-MM-DD>/
```

The contract is `studies/historical_sim/advanced_lived/debate_queue/README.md`.

`studies/historical_sim/advanced/` is the rule_dac_v1 baseline. Do not point the lived runner at it. The 1979 weekly ledger is `ledger.jsonl` and `progress.json` in this directory's parent; the lived runner refuses those names.

Morning read (lived lesson when present, else the rule lesson):

```bash
python3 -m scripts.historical_sim.read_lessons --n 10 --kind day --root auto
```
