"""D-149: optional channels for D-148 questions; no downloads or lived-runner writes.

Expanding, purged walk-forward folds. Calibration sees only *previous out-of-fold*
raw predictions with labels settled strictly before the fold, not fitted scores.
The score/gate is per (question, backend), using the existing Brier/HAC tooling.
"""
from __future__ import annotations

import bisect
import math
import random
from dataclasses import dataclass

from .metrics import brier_skill

VERSION = "mq-ml-1"
PRETRAIN_CUTOFF = "2024-06-30"  # conservative: paper June, maintainer February
ALLOWED_SOURCES = {"treasury", "ecb_fx", "iex"}


def clip(p):
    if not math.isfinite(p):
        raise ValueError("non-finite probability")
    return min(1 - 1e-6, max(1e-6, float(p)))


@dataclass(frozen=True)
class Provenance:
    source: str
    pretrained: bool = False
    weights_available_on: str | None = None
    trained_through: str | None = None

    def check(self, made, context="live"):
        from datetime import date
        for value in (made, self.weights_available_on, self.trained_through):
            if value is not None:
                date.fromisoformat(value)
        if self.source not in ALLOWED_SOURCES:
            raise ValueError("D-102: unapproved source (no Yahoo/Stooq/Alpaca IEX bars)")
        if context not in {"live", "hist_sim"}:
            raise ValueError("unknown evaluation context")
        if self.pretrained:
            if context != "live":
                raise ValueError("pretrained Kronos is live-only; never a hist-sim oracle")
            if made <= PRETRAIN_CUTOFF or not self.weights_available_on or made < self.weights_available_on:
                raise ValueError("pretrained weights not available point-in-time")
        if self.trained_through and self.trained_through >= made:
            raise ValueError("training must end strictly before made-day")


class Isotonic:
    """Stdlib PAV, constant extrapolation. Input is previous OOF (raw p, y)."""
    def __init__(self, pairs):
        grouped = {}
        for p, y in pairs:
            a = grouped.setdefault(clip(p), [0.0, 0])
            a[0] += y
            a[1] += 1
        blocks = []
        for p, (s, n) in sorted(grouped.items()):
            blocks.append([p, p, s, n])
            while len(blocks) > 1 and blocks[-2][2] / blocks[-2][3] > blocks[-1][2] / blocks[-1][3]:
                b = blocks.pop()
                a = blocks.pop()
                blocks.append([a[0], b[1], a[2] + b[2], a[3] + b[3]])
        self.blocks = blocks

    def predict(self, p):
        if not self.blocks:
            raise ValueError("calibration requires previous OOF labels")
        i = min(bisect.bisect_left([b[1] for b in self.blocks], p), len(self.blocks) - 1)
        b = self.blocks[i]
        return clip(b[2] / b[3])


class TreeBackend:
    """Lazy optional dependencies, fixed hyperparameters; no tuning on held-out folds."""
    def __init__(self, kind="rf"):
        if kind not in {"rf", "xgb"}:
            raise ValueError("tree must be rf or xgb")
        self.name = kind
        self.model = None

    def fit(self, rows):
        if self.name == "rf":
            from sklearn.ensemble import RandomForestClassifier
            model = RandomForestClassifier(n_estimators=64, max_depth=4, min_samples_leaf=20,
                                           random_state=149, n_jobs=1)
        else:
            from xgboost import XGBClassifier
            model = XGBClassifier(n_estimators=64, max_depth=2, learning_rate=0.05,
                                  reg_lambda=10, subsample=1, colsample_bytree=1,
                                  random_state=149, n_jobs=1, eval_metric="logloss")
        # A one-class fold is represented by its PIT base rate, not a failed fit.
        self.constant = (1 + sum(r["y"] for r in rows)) / (2 + len(rows))
        self.model = None
        if len({r["y"] for r in rows}) > 1:
            model.fit([r["x"] for r in rows], [r["y"] for r in rows])
            self.model = model

    def predict(self, row):
        return clip(float(self.model.predict_proba([row["x"]])[0][1]) if self.model is not None else self.constant)


def event_probability(paths, last, family, *, threshold=None, logret=False, horizon=5):
    """Individual close paths -> SAME event as D-146/D-148 (variance, not stddev).

    Paths contain only future closes; never use an averaged Kronos trajectory as N draws.
    Treasury uses absolute changes, EUR/USD log changes, strict > threshold/tie=not-up.
    """
    if family not in {"direction", "vol"} or not paths:
        raise ValueError("need paths and direction/vol question")
    hits = 0
    for path in paths:
        if len(path) != horizon or any(not math.isfinite(v) for v in [last] + list(path)):
            raise ValueError("need finite complete future paths")
        if family == "direction":
            hit = path[-1] > last
        else:
            if threshold is None or not math.isfinite(threshold) or threshold < 0:
                raise ValueError("vol needs the question's trailing PIT variance threshold")
            values = [last] + list(path)
            if logret and min(values) <= 0:
                raise ValueError("log returns require positive closes")
            changes = [math.log(b / a) if logret else b - a for a, b in zip(values, values[1:])]
            hit = sum(x * x for x in changes) > threshold
        hits += bool(hit)
    return clip(hits / len(paths))


class DummySampler:
    """Deterministic empirical increment sampler: plumbing/tests ONLY, never promotable."""
    name = "dummy"
    pretrained = False
    demo = True

    def sample(self, history, horizon, n, logret=False):
        v = [p[1] for p in history]
        changes = [math.log(b / a) if logret else b - a for a, b in zip(v, v[1:])][-60:]
        rng = random.Random("149:" + history[-1][0])
        paths = []
        for _ in range(n):
            path, last = [], v[-1]
            for _ in range(horizon):
                c = rng.choice(changes)
                last = last * math.exp(c) if logret else last + c
                path.append(last)
            paths.append(path)
        return paths


class KronosSampler:
    """Injected real-weight single-draw callable, avoiding a hard torch/model dependency.

    draw(history, horizon, seed) -> sequence of future closes from ONE stochastic draw.
    The caller owns OHLCV alignment/tokenizer/inference and must NOT return predict's
    sample_count-averaged output. We call it N times with distinct deterministic seeds.
    No weights are imported/downloaded by this module.
    """
    name = "kronos"
    pretrained = True
    demo = False

    def __init__(self, draw):
        self.draw = draw

    def sample(self, history, horizon, n, logret=False):
        return [self.draw(history, horizon, seed=149 + i) for i in range(n)]


class PathBackend:
    def __init__(self, sampler, points, family, provenance, *, context="live", logret=False, n=64):
        if n < 2:
            raise ValueError("need at least two trajectories")
        self.sampler, self.points, self.family = sampler, points, family
        self.provenance, self.context, self.logret, self.n = provenance, context, logret, n
        self.name, self.demo = sampler.name, sampler.demo
        if sampler.pretrained and context != "live":
            raise ValueError("pretrained Kronos is live-only; never a hist-sim oracle")
        if sampler.pretrained != provenance.pretrained:
            raise ValueError("sampler/pretrained provenance mismatch")
        self.keys = [p[0] for p in points]
        if self.keys != sorted(set(self.keys)):
            raise ValueError("points must be unique and chronological")

    def validate(self, made):
        self.provenance.check(made, self.context)

    def fit(self, rows):
        pass  # frozen sampler; a fine-tune needs a separately audited PIT training adapter

    def predict(self, row):
        self.provenance.check(row["made"], self.context)
        end = bisect.bisect_right(self.keys, row["made"])
        history = self.points[:end]
        if not history or history[-1][0] != row["made"]:
            raise ValueError("missing made-day source observation")
        # Exact D-146 definition (WINDOW=250, median of trailing five-change sums).
        from scripts.historical_sim import brier_levers as bl
        v = [p[1] for p in history]
        ch = bl._chg(v, self.logret)
        rv = [sum(x * x for x in ch[k - 4:k + 1]) for k in range(4, len(ch))]
        tail = rv[-bl.WINDOW:]
        threshold = sorted(tail)[len(tail) // 2] + 1e-18 if tail else None
        paths = self.sampler.sample(history, 5, self.n, logret=self.logret)
        if len(paths) != self.n:
            raise ValueError("sampler must return N individual paths")
        return event_probability(paths, v[-1], self.family, threshold=threshold, logret=self.logret)


def question_rows(corpus):
    """Reuse D-146 features/labels; no second definition of a scoreable question."""
    from scripts.historical_sim import brier_levers as bl
    qs = {}
    for series, logs in (("ust10y", False), ("eurusd", True)):
        rows = bl.series_questions(series, corpus[series], logs, corpus.get("ust2y"), open_tail=True)
        for suffix in ("dir_5d", "vol_5d"):
            qs[f"{series}_{suffix}"] = rows[f"{series}_{suffix}"]
    fed = bl.fed_questions(corpus["fed_target_hi"], corpus["ust3m"], corpus["ust2y"],
                           fomc=corpus.get("fomc"), open_tail=True)
    for side in ("cut", "hike"):
        q = f"fed_{side}_20d"
        # Keep the registered D-148 question/label, use the available calendar features.
        qs[q + "_pool"] = fed.get(q + "_cal", fed[q])
    return qs



def hydrate_forecast_labels(forecasts, rows):
    """Copy matured labels onto cached forecasts without changing issued probabilities."""
    by_made = {r["made"]: r for r in rows}
    out = []
    for fc in forecasts:
        item = dict(fc)
        src = by_made.get(item["made"])
        if src is None:
            out.append(item)
            continue
        src_y, src_settle = src.get("y"), src.get("settle")
        if item.get("y") is None:
            if src_y is not None:
                item["y"] = src_y
                item["settle"] = src_settle
        elif src_y is not None and (item["y"] != src_y or item.get("settle") != src_settle):
            raise ValueError("cached forecast label disagrees with row")
        out.append(item)
    return out


def walk_forward(rows, backend, *, fold_size=20, min_train=60, min_cal=30, resume=None):
    """Purged expanding folds; label release strictly < fold start, OOF isotonic.

    Returns probabilities + audit cutoffs. A fold is frozen before any of its labels
    are read. Current/future labels never enter features, training or calibration.
    `resume` is a prefix of a previous walk; the last (possibly incomplete) fold is
    recomputed so a growing hist-sim clock does not refit the entire history.
    Labels that later mature are copied onto that frozen prefix (y and settle only).
    Issued p/raw/clim/eligible and fold audit fields stay unchanged (D-151).
    """
    if fold_size < 1 or min_train < 1 or min_cal < 1:
        raise ValueError("invalid fold/minimum sizes")
    if [r["made"] for r in rows] != sorted({r["made"] for r in rows}):
        raise ValueError("rows must be unique chronological made-days")
    for row in rows:
        if row["y"] is not None and (row["y"] not in (0, 1) or not row["settle"] or row["settle"] <= row["made"]):
            raise ValueError("binary forward labels require settle > made")
        if hasattr(backend, "validate"):
            backend.validate(row["made"])  # enforce PIT even during climatology-only warm-up
    from scripts.historical_sim import brier_levers as bl
    out = []
    start0 = 0
    if resume:
        resume = list(resume)
        if [r["made"] for r in resume] != [r["made"] for r in rows[:len(resume)]]:
            raise ValueError("resume prefix mismatch")
        start0 = (len(resume) // fold_size) * fold_size
        out = hydrate_forecast_labels(resume[:start0], rows)
    for start in range(start0, len(rows), fold_size):
        day = rows[start]["made"]
        train = [r for r in rows[:start] if r["y"] is not None and r["settle"] and r["settle"] < day]
        known = [r for r in out if r["raw"] is not None and r["y"] is not None and r["settle"] < day]
        ready = len(train) >= min_train
        if ready:
            backend.fit(train)
        cal = Isotonic([(r["raw"], r["y"]) for r in known]) if len(known) >= min_cal else None
        for offset, row in enumerate(rows[start:start + fold_size]):
            # Reference updates on released labels only, independently of fold fitting.
            released = [r for r in rows[:start + offset] if r["y"] is not None and r["settle"] and r["settle"] <= row["made"]]
            reference = bl.Clim()
            for known_row in released:
                reference.add(known_row["y"])
            clim = reference.p()
            raw = clip(backend.predict(row)) if ready else None
            eligible = ready and cal is not None
            out.append({"made": row["made"], "settle": row["settle"], "y": row["y"],
                        "clim": clim, "raw": raw, "p": cal.predict(raw) if eligible else clim,
                        "eligible": eligible, "fold_start": day, "train_n": len(train), "cal_n": len(known),
                        "train_through": max((r["settle"] for r in train), default=None),
                        "cal_through": max((r["settle"] for r in known), default=None)})
    return out


def score(rows, before):
    """Existing Brier/BSS and HAC verdict, never a pooled score across questions."""
    from scripts.historical_sim import brier_levers as bl
    sel = [r for r in rows if r["eligible"] and r["y"] is not None and r["settle"] < before]
    if not sel:
        return {"n": 0, "bss": None, "verdict": "not_demonstrated"}
    # Preserve unrounded BSS for gate decisions near zero.
    metrics = brier_skill([r["p"] for r in sel], [r["y"] for r in sel], [r["clim"] for r in sel])
    audit = bl.score_rows(sel, "0001-01-01", None)
    return {**audit, **metrics, "through": max(r["settle"] for r in sel)}


def promotion_gate(s, *, demo=False):
    """D-148/D-145 statistical gate is retained, BSS > 0 is additionally mandatory."""
    bss = s.get("bss")
    return bool(not demo and s.get("n", 0) >= 30 and bss is not None and math.isfinite(bss)
                and bss > 0 and s.get("verdict") == "better")


def channel_packet(question, backend, forecasts, as_of, *, require_open=True):
    from .model_questions import LIVE_QUESTIONS
    series, horizon, family = LIVE_QUESTIONS[question]
    chosen = [row for row in forecasts if row["made"] < as_of]
    if not chosen:
        raise ValueError("live channel needs an unknown label, made before as-of")
    r = chosen[-1]
    if r["made"] >= as_of or (require_open and r["y"] is not None):
        raise ValueError("live channel needs an unknown label, made before as-of")
    # Even evidence used on the newest made-day must not see subsequent settlements.
    s = score(forecasts, r["made"])
    from datetime import date
    from .model_questions import MAX_STALE_DAYS
    stale = (date.fromisoformat(as_of) - date.fromisoformat(r["made"])).days > MAX_STALE_DAYS
    promoted = not stale and r["eligible"] and promotion_gate(s, demo=getattr(backend, "demo", False))
    provenance = getattr(backend, "provenance", None)
    return {"evidence_id": f"mqml:{question}:{backend.name}:{r['made']}", "channel": backend.name,
            "version": VERSION, "learner": question, "family": family, "source_series": series,
            "horizon_obs": horizon, "made": r["made"], "as_of": as_of, "stale": stale, "p": r["p"],
            "provenance": dict(vars(provenance)) if provenance else {"training": "purged_as_of_rows"},
            "p_model": r["p"], "p_raw": r["raw"], "pit_climatology": r["clim"],
            "p_use": r["p"] if promoted else r["clim"], "promoted": bool(promoted),
            "verdict_vs_climatology": s.get("verdict"), "bss_so_far": s.get("bss"),
            "n_scored": s.get("n", 0), "evaluation": {k: v for k, v in s.items() if k != "_d"},
            "calibration": "isotonic_previous_oof", "fold_start": r["fold_start"],
            "train_through": r["train_through"], "cal_through": r["cal_through"],
            "rule": "Unpromoted is NOT a second channel: use printed climatology, not 0.5. "
                    "Promotion needs per-question BSS > 0 AND D-148 HAC verdict better (n >= 30). "
                    "No automatic overwrite of DAC or D-148 probabilities."}


def load_kronos_adapter(spec):
    """Explicit local factory -> {series: (draw, Provenance)}; never fetches weights itself."""
    import importlib
    module, factory = spec.split(":", 1)
    return getattr(importlib.import_module(module), factory)()


def kronos_backend(adapter, corpus, series, family, context="live"):
    draw, provenance = adapter[series]
    expected = "treasury" if series == "ust10y" else "ecb_fx"
    if provenance.source != expected:
        raise ValueError("Kronos source does not match this registered question")
    # Historical windows before the actual release are excluded, not used to seed calibration.
    provenance.check(max(PRETRAIN_CUTOFF, provenance.weights_available_on or "0001-01-01"), context)
    return PathBackend(KronosSampler(draw), corpus[series], family, provenance,
                       context=context, logret=series == "eurusd")


def live_channels(corpus, as_of, enabled, context="live", *, require_open=None, use_walk_cache=False):
    """Optional daily hook. Dependency errors are isolated per channel; never block DAC."""
    from datetime import date
    import os
    from .model_questions import LIVE_QUESTIONS, MAX_STALE_DAYS
    if context not in {"live", "hist_sim"}:
        raise ValueError("unknown evaluation context")
    if require_open is None:
        require_open = context == "live"
    # Never expose observations or labels that arrive after the packet's clock.
    from scripts.historical_sim import brier_levers as bl
    corpus = bl.truncate(corpus, bl.prev_day(as_of))
    qs = question_rows(corpus)
    out, gaps = {}, []
    adapter = None
    enabled = list(enabled)
    if "kronos" in enabled and context != "live":
        gaps.append("kronos: pretrained Kronos is live-only; never a hist-sim oracle")
        enabled = [kind for kind in enabled if kind != "kronos"]
    if "kronos" in enabled:
        try:
            spec = os.environ.get("INVEST_AGENT_KRONOS_ADAPTER", "")
            if not spec:
                raise ValueError("set INVEST_AGENT_KRONOS_ADAPTER=module:factory (explicit approved OHLCV)")
            adapter = load_kronos_adapter(spec)
        except (ImportError, OSError, ValueError, AttributeError) as e:
            gaps.append(f"kronos adapter: {type(e).__name__}: {e}"[:200])
    for q, rows in qs.items():
        series, _, family = LIVE_QUESTIONS[q]
        if not rows or (date.fromisoformat(as_of) - date.fromisoformat(rows[-1]["made"])).days > MAX_STALE_DAYS:
            gaps.append(f"{q}: stale or missing observations")
            continue
        for kind in enabled:
            try:
                candidate_rows = rows
                if kind in {"rf", "xgb"}:
                    backend = TreeBackend(kind)
                elif kind == "kronos" and family in {"direction", "vol"}:
                    if adapter is None:
                        continue
                    backend = kronos_backend(adapter, corpus, series, family, context=context)
                    candidate_rows = [r for r in rows if r["made"] >= backend.provenance.weights_available_on]
                    if not candidate_rows:
                        raise ValueError("no observations after weight availability")
                elif kind == "dummy" and family in {"direction", "vol"}:
                    backend = PathBackend(DummySampler(), corpus[series], family,
                                          Provenance("treasury" if series == "ust10y" else "ecb_fx"),
                                          context=context, logret=series == "eurusd")
                else:
                    gaps.append(f"{q}/{kind}: unsupported automatic backend (Kronos needs explicit OHLCV adapter)")
                    continue
                if use_walk_cache:
                    fc = _cached_walk_forward((context, q, kind), candidate_rows, backend)
                else:
                    fc = walk_forward(candidate_rows, backend)
                packet = channel_packet(q, backend, fc, as_of, require_open=require_open)
                # Label lookup by existing D-148 learner (pool can fall back without calendar).
                if q.startswith("fed_") and not corpus.get("fomc"):
                    packet["learner"] = q.removesuffix("_pool")
                out.setdefault(q, {})[kind] = packet
            except Exception as e:  # optional runtime must not disable D-148
                gaps.append(f"{q}/{kind}: {type(e).__name__}: {e}"[:200])
    return {"version": VERSION, "questions": out, "gaps": gaps,
            "rule": "Separate per-question/per-channel BSS only. No automatic DAC override; dummy never promoted."}

_WF_CACHE = {}
# D-171: the walk-forward prefix cache also lives on disk so a runner restart does not refit every fold
# from 1999 (cold start ~10 min of RF/XGB fits per restart, observed 22 Nov 23:37 UTC as an apparent stall).
WF_DISK_SCHEMA = "ml-wf-cache/1"
_WF_DISK = {"path": None, "loaded": False, "dirty": 0, "save_every": 10}


def _wf_fingerprint():
    """Anything that changes issued forecasts invalidates the disk cache (code version + tree libraries)."""
    libs = {}
    for mod in ("sklearn", "xgboost", "numpy"):
        try:
            libs[mod] = __import__(mod).__version__
        except Exception:  # optional dependency absent
            libs[mod] = None
    return {"schema": WF_DISK_SCHEMA, "version": VERSION, "libs": libs}


def wf_disk_load(path):
    """Seed the in-memory prefix cache from disk once per process; mismatched fingerprints are ignored."""
    import pickle
    from pathlib import Path
    path = Path(path)
    _WF_DISK["path"] = path
    if _WF_DISK["loaded"]:
        return 0
    _WF_DISK["loaded"] = True
    try:
        with path.open("rb") as fh:
            blob = pickle.load(fh)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ValueError):
        return 0
    if not isinstance(blob, dict) or blob.get("fingerprint") != _wf_fingerprint():
        return 0
    n = 0
    for key, val in (blob.get("entries") or {}).items():
        if key not in _WF_CACHE and isinstance(val, dict) and "mades" in val and "fc" in val:
            _WF_CACHE[key] = val
            n += 1
    return n


def wf_disk_save(force=False):
    """Atomic write of the prefix cache (every `save_every` updates, or when forced)."""
    import os
    import pickle
    path = _WF_DISK.get("path")
    if path is None or not _WF_CACHE or (not force and _WF_DISK["dirty"] < _WF_DISK["save_every"]):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.part")
    with tmp.open("wb") as fh:
        pickle.dump({"fingerprint": _wf_fingerprint(), "entries": dict(_WF_CACHE)}, fh,
                    protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)
    _WF_DISK["dirty"] = 0
    return True


def _cached_walk_forward(key, rows, backend, **kwargs):
    """Reuse a matching prefix so subsequent hist-sim days only refit the current fold.

    Matured labels are hydrated on the cached prefix before resume so scoring and
    later-fold calibration see settled outcomes. Forecasts stay immutable.
    """
    prev = _WF_CACHE.get(key)
    resume = None
    if prev:
        n = 0
        for made, row in zip(prev["mades"], rows):
            if made != row["made"]:
                break
            n += 1
        if n:
            resume = hydrate_forecast_labels(prev["fc"][:n], rows)
    fc = hydrate_forecast_labels(walk_forward(rows, backend, resume=resume, **kwargs), rows)
    _WF_CACHE[key] = {"mades": [r["made"] for r in fc], "fc": fc}
    return fc


def enabled_backends(context="hist_sim"):
    """RF/XGB default on for live and hist-sim; empty env disables. Kronos stays explicit."""
    import os
    if context not in {"live", "hist_sim"}:
        raise ValueError("unknown evaluation context")
    raw = os.environ.get("INVEST_AGENT_ML_CHANNELS")
    if raw is None:
        return ["rf", "xgb"]
    return [item.strip() for item in raw.split(",") if item.strip()]


def hist_sim_enabled():
    return enabled_backends(context="hist_sim")


def attach_to_host_packet(pk, ch):
    """Merge channel evidence into the lived host packet without overriding DAC p."""
    if not ch:
        return pk
    block = dict(pk.get("model_questions") or {"id": "mq:ml-hist", "questions": {}})
    block["channels"] = ch
    pk["model_questions"] = block
    ids = list(pk.get("evidence_ids") or [])
    for candidates in (ch.get("questions") or {}).values():
        for item in candidates.values():
            eid = item.get("evidence_id")
            if item.get("promoted") and eid and eid not in ids:
                ids.append(eid)
    pk["evidence_ids"] = ids
    return pk


def hist_sim_channel_block(cache, as_of_day, enabled=None, wf_cache_path=None):
    """Westworld daily hook: PIT RF/XGB on the hist-sim cache; pretrained Kronos stays off.

    D-171: `wf_cache_path` (default `<cache>/ml_wf_cache/hist_sim.pkl`; "" disables) persists the
    walk-forward prefix cache across runner restarts. Only already-issued folds are reused; the same
    prefix check and label hydration as the in-memory cache apply, so outputs are unchanged.
    """
    import atexit
    from pathlib import Path
    from scripts.historical_sim.brier_levers import load_corpus
    enabled = list(enabled) if enabled is not None else hist_sim_enabled()
    if not enabled:
        return None
    if wf_cache_path is None:
        wf_cache_path = Path(cache) / "ml_wf_cache" / "hist_sim.pkl"
    if wf_cache_path:
        first = not _WF_DISK["loaded"]
        seeded = wf_disk_load(wf_cache_path)
        if first:
            atexit.register(lambda: wf_disk_save(force=True))
            # a cold start is the expensive case: persist right after it, not 10 days later
            _WF_DISK["dirty"] = _WF_DISK["save_every"] - 1 if not seeded else 0
    out = live_channels(load_corpus(Path(cache)), as_of_day, enabled, context="hist_sim",
                        use_walk_cache=True)
    if wf_cache_path:
        _WF_DISK["dirty"] += 1
        try:
            wf_disk_save()
        except OSError:
            pass  # a cache write must never block a lived day
    return out
