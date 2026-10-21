"""M2 (started): forecast lifecycle, scoring vs the pre-registered baseline, error
diagnosis and point-in-time memory retrieval.

Pure functions over forecast/outcome dicts (forecast/2-like fields). Not yet wired
to the registry as an automatic runner; no real forecast exists to feed it."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from agent.core.pit import LeakageError
from agent.evaluation.metrics import brier, directional_accuracy

MIN_N_CONCLUSIVE = 30


def state(fc: dict, today: str, outcome: dict | None = None, grace_days: int = 7) -> str:
    """open → due → scored | unscorable. A missing outcome is never dropped."""
    ev = date.fromisoformat(fc["evaluation_date"])
    t = date.fromisoformat(today)
    if outcome is not None and outcome.get("value") is not None:
        if t < ev:
            raise ValueError("outcome recorded before the evaluation date")
        return "scored"
    if t < ev:
        return "open"
    if outcome is not None and outcome.get("missing_outcome_reason"):
        return "unscorable"
    return "unscorable" if (t - ev).days > grace_days else "due"


def score_vs_baseline(pairs: list[tuple[dict, dict]]) -> dict:
    """pairs of (forecast, outcome). Binary probability: Brier skill vs the forecast's
    pre-registered baseline_probability. Direction: accuracy vs the baseline direction."""
    kinds = {fc["scoring_method"] for fc, _ in pairs}
    if len(kinds) != 1:
        raise ValueError("score one scoring_method at a time")
    kind = kinds.pop()
    scored = [(f, o) for f, o in pairs if o.get("value") is not None]
    missing = len(pairs) - len(scored)
    if not scored:
        return {"method": kind, "n": 0, "missing": missing, "verdict": "no_scored_forecasts"}
    if kind == "brier":
        model = brier([f["probability"] for f, _ in scored], [o["value"] for _, o in scored])["brier"]
        base = brier([f["baseline_probability"] for f, _ in scored], [o["value"] for _, o in scored])["brier"]
        skill = None if base == 0 else 1 - model / base
        res = {"model_brier": model, "baseline_brier": base, "brier_skill": skill}
        better = skill is not None and skill > 0
    elif kind == "directional_accuracy":
        m = directional_accuracy([f["direction"] for f, _ in scored], [o["value"] for _, o in scored])
        b = directional_accuracy([f["baseline_direction"] for f, _ in scored], [o["value"] for _, o in scored])
        res = {"model": m, "baseline": b}
        better = m["accuracy"] is not None and b["accuracy"] is not None and m["accuracy"] > b["accuracy"]
    else:
        raise ValueError(f"unsupported scoring_method {kind}")
    n = len(scored)
    verdict = "inconclusive_small_n" if n < MIN_N_CONCLUSIVE else ("beats_baseline" if better else "does_not_beat_baseline")
    return {"method": kind, "n": n, "missing": missing, "verdict": verdict, **res}


def diagnose(pairs: list[tuple[dict, dict]], confident: float = 0.7) -> dict:
    """Per-forecast error categories plus aggregate bias for binary probability forecasts.
    Categories are descriptive; they do not identify causes."""
    cats, gaps = [], []
    for f, o in pairs:
        if o.get("value") is None:
            cats.append((f["forecast_id"], "unscorable", o.get("missing_outcome_reason")))
            continue
        p, y = f["probability"], bool(o["value"])
        gaps.append(p - y)
        if (p >= confident and not y) or (p <= 1 - confident and y):
            c = "confident_wrong"
        elif (p >= confident and y) or (p <= 1 - confident and not y):
            c = "confident_right"
        elif abs(p - f["baseline_probability"]) < 0.05:
            c = "no_information_vs_baseline"
        else:
            c = "hedged"
        cats.append((f["forecast_id"], c, None))
    mean_gap = sum(gaps) / len(gaps) if gaps else None
    bias = None if mean_gap is None else ("over_forecasting" if mean_gap > 0.05 else "under_forecasting" if mean_gap < -0.05 else "no_material_bias")
    counts = {}
    for _, c, _ in cats:
        counts[c] = counts.get(c, 0) + 1
    return {"per_forecast": cats, "counts": counts, "mean_probability_minus_outcome": mean_gap,
            "bias": bias, "n_scored": len(gaps), "small_sample": len(gaps) < MIN_N_CONCLUSIVE}


@dataclass
class MemoryEntry:
    entry_id: str
    asset: str
    kind: str            # past_evaluation | past_diagnosis | past_abstention
    summary: str
    available_at: str    # ISO with offset: when this knowledge existed
    refs: list = field(default_factory=list)


class Memory:
    """Temporal-filtered retrieval: a run with cutoff C sees only entries available at or before C."""

    def __init__(self, entries: list[MemoryEntry] | None = None):
        self.entries = list(entries or [])

    def add(self, e: MemoryEntry):
        if datetime.fromisoformat(e.available_at).tzinfo is None:
            raise ValueError("available_at must carry a UTC offset")
        self.entries.append(e)

    def retrieve(self, cutoff: str, asset: str | None = None, kinds: tuple | None = None, k: int = 10) -> list[MemoryEntry]:
        c = datetime.fromisoformat(cutoff)
        out = [e for e in self.entries if datetime.fromisoformat(e.available_at) <= c
               and (asset is None or e.asset == asset) and (kinds is None or e.kind in kinds)]
        out.sort(key=lambda e: datetime.fromisoformat(e.available_at), reverse=True)
        out = out[:k]
        for e in out:   # defence in depth
            if datetime.fromisoformat(e.available_at) > c:
                raise LeakageError(f"memory entry {e.entry_id} after cutoff")
        return out
