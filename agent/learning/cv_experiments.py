"""Forecast experiments evaluated with PURGED k-fold CV (+ embargo) and a single forward hold-out.

Every experiment is declared in an ExperimentRegistry (hash-chained) before it runs; every configuration run is
recorded (trial count disclosed). Purged CV uses future folds for training, so it is labelled 'cross-validated
(purged)' and is NOT forward out-of-sample evidence; the forward hold-out (train strictly before, gap >= label
horizon, looked at once) is the only out-of-sample number. Stdlib only."""
import math
import random

from ..backtest.validation import leakage, purged_kfold

EPS = 1e-9


def brier(p, y):
    return (p - y) ** 2


def log_loss(p, y):
    p = min(max(p, EPS), 1 - EPS)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


# ---- models: fit(train_samples) -> predict(sample) -> P(label == 1)
def coin(train):
    return lambda s: 0.5


def base_rate(train):
    k, n = sum(s["y"] for s in train), len(train)
    p = (k + 1) / (n + 2)
    return lambda s: p


def sign_conditional(train):
    """P(up | sign of the trailing change), Laplace-smoothed, estimated on the training samples only."""
    cnt = {}
    for s in train:
        g = s["x"] > 0
        a, b = cnt.get(g, (0, 0))
        cnt[g] = (a + s["y"], b + 1)
    probs = {g: (a + 1) / (b + 2) for g, (a, b) in cnt.items()}
    return lambda s: probs.get(s["x"] > 0, 0.5)


MODELS = {"coin": coin, "base_rate": base_rate, "sign_conditional": sign_conditional}


def block_bootstrap_mean_ci(x, block: int, n_boot: int = 2000, level: float = 0.9, seed: int = 7) -> dict:
    """Moving-block bootstrap CI of the mean (overlapping labels are serially dependent)."""
    n = len(x)
    if n < 2 * block:
        return {"mean": sum(x) / n if n else None, "lo": None, "hi": None, "note": "too few samples for blocks"}
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        out = []
        while len(out) < n:
            i = rng.randrange(0, n - block + 1)
            out += x[i:i + block]
        means.append(sum(out[:n]) / n)
    means.sort()
    a = (1 - level) / 2
    return {"mean": sum(x) / n, "lo": means[int(a * n_boot)], "hi": means[int((1 - a) * n_boot) - 1], "level": level,
            "block": block, "n_boot": n_boot, "seed": seed}


def purged_cv(samples, model, baseline, k: int, horizon: int, embargo: int, loss=brier) -> dict:
    splits = purged_kfold(len(samples), k, label_horizon=horizon, embargo=embargo)
    bad = leakage(splits, horizon)
    if bad:
        raise AssertionError(f"leakage in splits: {bad[:3]}")
    diffs, folds = [], []
    for tr, te in splits:
        trs = [samples[i] for i in tr]
        m, b = MODELS[model](trs), MODELS[baseline](trs)
        lm = [loss(m(samples[i]), samples[i]["y"]) for i in te]
        lb = [loss(b(samples[i]), samples[i]["y"]) for i in te]
        diffs += [x - y for x, y in zip(lm, lb)]
        folds.append({"test": [samples[te[0]]["t"][:10], samples[te[-1]]["t"][:10]], "n_train": len(tr), "n_test": len(te),
                      "loss_model": sum(lm) / len(lm), "loss_baseline": sum(lb) / len(lb)})
    return {"folds": folds, "mean_loss_diff": sum(diffs) / len(diffs), "ci": block_bootstrap_mean_ci(diffs, max(horizon, 1)),
            "n": len(diffs), "label": "cross-validated (purged k-fold + embargo); NOT forward out-of-sample"}


def forward_holdout(samples, model, baseline, split_index: int, horizon: int, loss=brier) -> dict:
    """Train on samples whose label window ends before the test start (purged), test on samples >= split_index."""
    train = [s for i, s in enumerate(samples) if i + horizon < split_index]
    test = samples[split_index:]
    m, b = MODELS[model](train), MODELS[baseline](train)
    lm = [loss(m(s), s["y"]) for s in test]
    lb = [loss(b(s), s["y"]) for s in test]
    d = [x - y for x, y in zip(lm, lb)]
    return {"train": [train[0]["t"][:10], train[-1]["t"][:10]], "test": [test[0]["t"][:10], test[-1]["t"][:10]],
            "n_train": len(train), "n_test": len(test), "loss_model": sum(lm) / len(lm), "loss_baseline": sum(lb) / len(lb),
            "mean_loss_diff": sum(d) / len(d), "ci": block_bootstrap_mean_ci(d, max(horizon, 1)),
            "label": "forward hold-out (single look); overlapping labels -> effective n ~ n_test / horizon"}


def direction_samples(obs, horizon: int, lookback: int):
    """From one daily observation series (sorted, observed values): sample i at decision time = publication_time of
    obs i; x = value_i - value_{i-lookback} (known at t_i); y = 1 if value_{i+horizon} > value_i. Asserts PIT."""
    xs = [o for o in obs if o.value is not None]
    xs.sort(key=lambda o: o.observation_time)
    out = []
    for i in range(lookback, len(xs) - horizon):
        t = xs[i].publication_time
        assert xs[i - lookback].publication_time <= t and xs[i].publication_time <= t
        out.append({"t": t, "x": xs[i].value - xs[i - lookback].value, "y": int(xs[i + horizon].value > xs[i].value),
                    "label_end": xs[i + horizon].observation_time})
    return out
