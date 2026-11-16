# D-149 — optional, calibrated live probability channels

This implements the next experiments, **not a claim of improvement or leadership**.
Viral Instagram trading-bot claims, dashboards, RankIC and MAE are not Brier evidence.
Kronos' reported calibration problems are a reason to test, not to assume skill.

## What is connected

`agent/evaluation/ml_channels.py` reuses D-146/D-148 question builders, features,
labels, `Clim`, `metrics.brier_skill`, `score_rows` and the existing HAC verdict.
RF and XGBoost use exactly the same harness as sampled-path probabilities.
Fed trees use calendar features where available; the `_pool` name denotes the
existing **question**, not a new tree ensemble. No new target/scoring system.

* Fixed expanding folds of 20 observations. Trees fit only on labels settled
  **strictly before** the fold starts (purges overlapping horizons).
* Isotonic calibration fits only **previous out-of-fold raw predictions** whose
  outcomes settled strictly before that fold. Never fitted training scores,
  same-fold labels, random splits or full-data calibration.
* Before 60 train / 30 calibration rows, p stays at the existing climatology;
  warm-up forecasts cannot establish skill. Probabilities are strictly in (0,1).
* Climatology is the existing D-146 rule (empirical settled frequency, clipped
  .02–.98, .5 only during its original <30-label warm-up), not a new .5 baseline.
* Promote only for that **question AND backend** when unrounded walk-forward
  **BSS > 0**, n >= 30, and the original D-148 HAC verdict is `better` (|t| >= 2).
  The stricter existing statistical gate is NOT weakened to a positive point
  estimate. Volatility cannot rescue a failed direction channel.
* Gate evaluation includes only labels settled before the forecast's made-day.
  This is a research walk-forward gate, not proof of post-selection live skill;
  channel live BSS is also recorded prospectively in the existing ledger.
* Packets carry p/raw p, horizon, BSS, n, made/as-of, fit/calibration cutoffs,
  `promoted` and `p_use`. Unpromoted p_use = printed climatology, **not .5**;
  unpromoted evidence is excluded from `evidence_keys.model_channels` and does
  not count as D-144's second channel. DAC/native D-148 p is never overwritten.

`model_questions.register/settle/scoreboard` use the same append-only hashed
ledger. Channel forecast ids include backend; labels come from the original
question learner. Candidate scores appear under `scoreboard.channels[question]
[backend]`, never in the native portfolio numerator/denominator. `bss_model`
measures the candidate; `bss` measures the gated p_use.

## Run without weights / optional dependencies

All channels are **off by default**. Stdlib tests and `dummy` need no ML packages.
The deterministic empirical dummy proves the sampling interface only; it is
marked demo and **can never be promoted**, even with positive synthetic BSS.

```sh
python3 -m unittest discover -s tests -p 'test_ml_channels_d149.py' -v
python3 -m scripts.evaluate_ml_channels --as-of 2026-11-08 \
  --models dummy --question eurusd_vol_5d --from-day 2024-01-01 \
  --output /tmp/ml-dummy.json
# Install only in an isolated environment if the tree experiments are desired:
python3 -m pip install scikit-learn xgboost
python3 -m scripts.evaluate_ml_channels --as-of 2026-11-08 \
  --models rf,xgb --from-day 2024-01-01 --output /tmp/ml-trees.json
```

The CLI reads the existing approved cache, truncates it before as-of, and does
not refresh data, register past forecasts, write lived artifacts or alter DAC.
`--from-day` fixes the evaluation window **including warm-up**; its climatology
is based on that window. Do not compare it to full-corpus BSS as if identical,
choose a date after seeing results, or promote the best of a tuned grid.

To collect channels in future daily packets, explicitly enable e.g.
`INVEST_AGENT_ML_CHANNELS=rf,xgb` in the live process environment. This can be
expensive on the full corpus and requires those optional packages in that
process's Python. Failures become channel gaps; the six native questions remain.
This change does not edit daily cron scripts or enable any model in production.

## Hist-sim (Westworld, D-150)

The lived runner attaches the same gated channels to each *new* host packet
(`model_questions.channels`) from the next process start. It uses the hist-sim
cache truncated at the day before as-of, `context="hist_sim"`, and a process
walk-forward cache so later days only refit the current fold. Hist-sim defaults
to `rf,xgb` unless `INVEST_AGENT_ML_CHANNELS` is set (empty disables them).
Pretrained Kronos is refused here and is never a 2006 oracle. Unpromoted
`p_use` remains the printed climatology and is not a second channel; DAC
probabilities are not overwritten. Already-lived days are not rewritten.

## Kronos single-draw adapter and real-weight evaluation

[Kronos](https://github.com/shiyu-coder/Kronos) is MIT; no weights or third-party
code are vendored. `KronosSampler` takes an explicit local inference callable:

```python
# local_kronos.py — factory contract, not a fabricated OHLCV implementation
from agent.evaluation.ml_channels import Provenance

def factory():
    # Your audited integration loads optional tokenizer/model ONCE here.
    # draw receives prefix [(obs, close), ...], horizon=5, and seed.
    # It must align real, licence-approved OHLCV(A) rows to that prefix,
    # check publication availability <= the made-day, set its model's RNG,
    # and return ONE stochastic path of 5 future CLOSES.
    # N individual draws are requested by our wrapper with distinct seeds.
    # Never return the upstream predictor's sample_count-averaged path.
    return {"eurusd": (draw, Provenance(
        source="ecb_fx", pretrained=True,
        weights_available_on="YYYY-MM-DD"))}
```

`draw` is intentionally supplied by the caller: the present Treasury/ECB corpus
contains daily levels, **not genuine OHLCV**. Do not fabricate candles, high/low
or volume, smuggle Yahoo/Stooq/Alpaca IEX bar files into the Time Machine, or
pretend a deterministic demo is Kronos. If your existing approved source lacks
the required real OHLCV, keep Kronos off pending a licence/PIT-reviewed adapter.
IEX is allowed only through the stack's existing licensed equity path; there
is no existing IEX equity question in the six-question live set, so adding one
requires its own target/registration decision, not relabelling ECB/Treasury bars.

```sh
python3 -m scripts.evaluate_ml_channels --as-of 2026-11-08 \
  --models kronos --question eurusd_vol_5d \
  --kronos-adapter local_kronos:factory --output /tmp/kronos-eval.json
# Only after supplying/reviewing that adapter, optional future live packets:
INVEST_AGENT_ML_CHANNELS=kronos \
INVEST_AGENT_KRONOS_ADAPTER=local_kronos:factory \
python3 -m agent.evaluation.model_questions --as-of 2026-11-08 --dry-run
```

No automatic download occurs; actual-weight evaluation is deliberately not part
of CI. The wrapper is tested with an injected deterministic single-draw backend.
Trajectory direction = final close > made close. Volatility = sum of next five
squared changes > the **same** trailing-250 median five-change variance threshold
in D-146. Treasury changes are absolute; EUR/USD changes logarithmic.

## Leakage and Westworld constraints

The paper's pretraining cutoff is June 2024 (maintainer elsewhere said February).
We conservatively enforce June 30; the actual weights' release/availability date
must also be supplied. Kronos calibration/evaluation starts **no earlier than
that availability date**, never using pre-release predictions to seed the gate.
Every pretrained Kronos use in `hist_sim` is rejected outright, including 2006.
Changing its context string to live does not bypass the made-day date guard.

RF/XGB can be evaluated on historical prefixes only with as-of training and
availability-correct source features; they are **not wired into the lived
runner** here. A future fine-tuned model needs a separate audited adapter with
explicit `trained_through < made` and no future pretrained initialization.
This feature neither restarts the runner nor changes any lived day/state,
D-143 counterfactual strategy, D-145 recalibration or D-146 combiner. Those
continue to own their existing gates; no fitted-in-hindsight probabilities are
injected into their records.

## Initial read-only tree experiment — 8 November 2026

Fixed experiment: existing cache only (no refresh), as-of 2026-11-08,
`--from-day 2024-01-01 --models rf,xgb`, defaults above; all six questions,
no parameter search. First 60 train / 30 calibration observations are warm-up.
Sources last observed 2 November (Treasury/FX) and 30 October (Fed target).
The Fed tail is stale for a live 8 November packet and is not eligible evidence.
These scores are window-specific research estimates, **not earned live skill**.

| Question | Scored n | RF BSS | XGBoost BSS |
| --- | ---: | ---: | ---: |
| ust10y_dir_5d | 584 | -0.1321 | -0.0676 |
| ust10y_vol_5d | 584 | -0.0878 | -0.0758 |
| eurusd_dir_5d | 600 | -0.0728 | -0.0338 |
| eurusd_vol_5d | 600 | +0.0156 | +0.0482 |
| fed_cut_20d_pool | 551 | -0.1358 | -0.0525 |
| fed_hike_20d_pool | 551 | -0.0298 | -0.0298 |

**Nothing promoted.** Both EUR/USD-vol candidates have positive point BSS but
`not_demonstrated` HAC verdicts; the existing statistical gate keeps them off.
Direction remains at climatology, not rescued by volatility. This is exactly
why adding a model is not automatically an improvement. Full-corpus and
prospective live records remain separate future experiments, not grounds to
tune this table. Real Kronos weights were not downloaded or evaluated.

Validation: 24 D-149 tests including actual RF and XGBoost, plus D-148 live
registration/settlement/packet regressions, D-144–146 Brier regressions, D-143
counterfactual tests and scoring tests. A weight-free CLI smoke evaluation ran;
`--context hist_sim --models kronos --as-of 2006-08-29` exited with the intended
explicit refusal before importing a model or writing any output.


## D-151 — maturation-safe cache and live default (8 November 2026)

Walk-forward resume now copies labels that mature after a fold was frozen
(`y` and `settle` only). Issued probabilities, raw scores, climatology,
eligibility and the fold's train/cal cutoffs stay as they were on the
forecast day. Scoring and later-fold isotonic calibration can then see
settled 5-day and 20-day outcomes instead of keeping early unresolved
rows forever. A cached walk must match a from-scratch walk on the same
as-of rows after hydration.

Unset `INVEST_AGENT_ML_CHANNELS` enables RF/XGB for **live** as well as
hist-sim; an empty value still disables both. Promotion is unchanged:
per-question BSS > 0 and HAC `better` with n ≥ 30; unpromoted `p_use`
remains climatology; DAC p is never overwritten automatically.
Pretrained Kronos stays live-only and blocked in hist-sim.

Geometric-mean-of-odds pooling lives in `agent.evaluation.odds_pool` for
combining independent probabilities. It is not an automatic replacement
of DAC or of the lived BASE_M0_RECAL / ROLE_host_QNT host policy, and it
refuses extremizing of overlapping roles.
