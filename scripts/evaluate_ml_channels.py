"""Read-only optional ML evaluation. Writes only the explicitly named output, never lived state.

python -m scripts.evaluate_ml_channels --as-of 2026-11-08 --models rf,xgb --output /tmp/ml.json
Kronos: --models kronos --kronos-adapter local_module:factory (see docs/evaluation/ML_CHANNELS.md).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent.evaluation import ml_channels as ml, model_questions as mq


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=mq._cache())
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--models", default="rf")
    ap.add_argument("--from-day", default="0001-01-01", help="fixed evaluation start; includes warm-up")
    ap.add_argument("--question", choices=tuple(mq.LIVE_QUESTIONS))
    ap.add_argument("--context", choices=("live", "hist_sim"), default="live")
    ap.add_argument("--fold-size", type=int, default=20)
    ap.add_argument("--kronos-adapter", help="module:factory -> {series: (single_draw_callable, Provenance)}")
    ap.add_argument("--output", type=Path, help="optional JSON file outside the lived tree")
    a = ap.parse_args(argv)
    if a.output and "historical_sim" in a.output.resolve().parts:
        ap.error("evaluation output must be outside historical_sim (no lived artifacts)")
    bl = mq._bl()
    corpus = bl.truncate(bl.load_corpus(a.cache), bl.prev_day(a.as_of))
    qs = ml.question_rows(corpus)
    adapter = None
    if "kronos" in a.models.split(","):
        if a.context != "live":
            ap.error("pretrained Kronos is forbidden in hist_sim")
        if not a.kronos_adapter:
            ap.error("real Kronos needs an explicit single-draw OHLCV adapter; no downloads by default")
        adapter = ml.load_kronos_adapter(a.kronos_adapter)
    result = {"version": ml.VERSION, "as_of": a.as_of, "context": a.context,
              "questions": {}, "errors": [], "note": "No DAC probability changed. Per-question BSS only."}
    for q, rows in qs.items():
        if a.question and q != a.question:
            continue
        rows = [r for r in rows if r["made"] >= a.from_day]
        if not rows:
            continue
        series, _, family = mq.LIVE_QUESTIONS[q]
        for kind in a.models.split(","):
            try:
                candidate_rows = rows
                if kind in {"rf", "xgb"}:
                    backend = ml.TreeBackend(kind)
                elif kind in {"dummy", "kronos"} and family in {"vol", "direction"}:
                    if kind == "kronos":
                        backend = ml.kronos_backend(adapter, corpus, series, family, context=a.context)
                        candidate_rows = [r for r in rows if r["made"] >= backend.provenance.weights_available_on]
                        if not candidate_rows:
                            raise ValueError("no observations after weight availability")
                        sampler, provenance = backend.sampler, backend.provenance
                    else:
                        sampler = ml.DummySampler()
                        provenance = ml.Provenance("treasury" if series == "ust10y" else "ecb_fx")
                    backend = ml.PathBackend(sampler, corpus[series], family, provenance,
                                             context=a.context, logret=series == "eurusd")
                else:
                    raise ValueError("unsupported model/question combination")
                forecasts = ml.walk_forward(candidate_rows, backend, fold_size=a.fold_size)
                score = {k: v for k, v in ml.score(forecasts, a.as_of).items() if k != "_d"}
                packet = ml.channel_packet(q, backend, forecasts, a.as_of) if forecasts[-1]["y"] is None else None
                result["questions"].setdefault(q, {})[kind] = {"score": score, "packet": packet,
                    "forecast_count": len(forecasts)}
            except (ImportError, OSError, ValueError, KeyError) as e:
                result["errors"].append(f"{q}/{kind}: {type(e).__name__}: {e}")
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(text)
    print(text, end="")
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
