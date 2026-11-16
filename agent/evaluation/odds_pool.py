"""Geometric mean of odds (logarithmic opinion pool).

Convert each probability to odds, take a weighted geometric mean, and convert
back. Inputs are clipped away from {0, 1}. Extremizing (raising pooled odds to
a > 1) is refused: DAC roles share one packet and are not a naive crowd
(D-151 / Tetlock). This helper does not overwrite DAC probabilities by itself.
"""
from __future__ import annotations

import math


def clip_p(p, eps=1e-6):
    value = float(p)
    if not math.isfinite(value):
        raise ValueError("probability must be finite")
    if value < 0.0 or value > 1.0:
        raise ValueError("probability outside [0, 1]")
    return min(max(value, eps), 1.0 - eps)


def geometric_mean_odds(ps, weights=None, *, extremize=1.0):
    """Weighted geometric mean of odds. ``extremize`` must stay 1.0."""
    if float(extremize) != 1.0:
        raise ValueError("extremizing is disabled for overlapping sophisticated roles (D-151)")
    vals = [clip_p(p) for p in ps]
    if not vals:
        raise ValueError("no probabilities to pool")
    if weights is None:
        weights = [1.0] * len(vals)
    if len(weights) != len(vals):
        raise ValueError("weights must match probabilities")
    ws = [float(w) for w in weights]
    if any((not math.isfinite(w)) or w < 0.0 for w in ws):
        raise ValueError("weights must be finite and >= 0")
    total = sum(ws)
    if total <= 0.0:
        ws = [1.0] * len(vals)
        total = float(len(vals))
    log_odds = 0.0
    for p, w in zip(vals, ws):
        log_odds += (w / total) * math.log(p / (1.0 - p))
    return 1.0 / (1.0 + math.exp(-log_odds))


def track_record_weights(bss_list, n_list, *, min_n=30):
    """Positive BSS weights when every voice has n >= min_n; otherwise equal.

    A voice with n >= min_n and BSS <= 0 contributes weight 0 once everyone is
    eligible. If that would zero the pool, weights fall back to equal.
    """
    if len(bss_list) != len(n_list):
        raise ValueError("bss and n must match")
    if not bss_list:
        return []
    if any(n is None or int(n) < min_n for n in n_list):
        return [1.0] * len(n_list)
    weights = []
    for bss in bss_list:
        if bss is None or not math.isfinite(float(bss)) or float(bss) <= 0.0:
            weights.append(0.0)
        else:
            weights.append(float(bss))
    if sum(weights) <= 0.0:
        return [1.0] * len(n_list)
    return weights


def polymarket_model_disagreement(odds_rows, model_questions):
    """Pair Polymarket side probabilities with printed model p_use, per Fed meeting.

    Keys are ``T:odds:polymarket:<bank>:<YYYY-MM>:<bucket>``. Only Fed meetings are compared (the model questions
    are FOMC questions; ECB buckets are never added to them), and buckets are summed within ONE meeting only
    (mutually exclusive outcomes of that meeting); different meetings are separate rows, never added together
    (D-153 fix: the D-151 version summed cuts across all meetings and both central banks). ``in_model_window``
    says whether the meeting month can fall inside the model's 20-observation horizon (~28 calendar days from the
    model's made-day); a later meeting is shown for context only. The geo-odds pool is a cited hypothesis, not a DAC
    override and not a second channel by itself.
    """
    from datetime import date, timedelta
    questions = (model_questions or {}).get("questions") or {}
    sides = (("cut", "fed_cut_20d_pool"), ("hike", "fed_hike_20d_pool"))
    by_meeting: dict[str, dict[str, list[float]]] = {}
    for row in odds_rows or []:
        oid = str(row.get("output_id") or "")
        parts = oid.split(":")
        if not oid.startswith("T:odds:polymarket:") or len(parts) != 6:
            continue
        bank, meeting, tail = parts[3], parts[4], parts[5]
        if bank != "fed" or row.get("unit") != "probability" or row.get("value") is None:
            continue
        for side, _ in sides:
            if tail.startswith(side):
                by_meeting.setdefault(meeting, {}).setdefault(side, []).append(float(row["value"]))
    out = []
    for meeting in sorted(by_meeting):
        for side, qname in sides:
            matched = by_meeting[meeting].get(side)
            if not matched:
                continue
            market_p = sum(matched)
            if market_p <= 0.0:
                continue
            mq = questions.get(qname) or {}
            model_p = mq.get("p_use")
            if model_p is None:
                continue
            try:
                pool = geometric_mean_odds([min(market_p, 1.0), float(model_p)])
            except ValueError:
                continue
            in_window = None
            try:
                made = date.fromisoformat(str(mq.get("made")))
                in_window = meeting <= (made + timedelta(days=28)).isoformat()[:7]
            except ValueError:
                pass
            model_p = float(model_p)
            out.append({
                "question": qname,
                "bank": "fed",
                "meeting": meeting,
                "side": side,
                "market_p": market_p,
                "model_p": model_p,
                "in_model_window": in_window,
                "geo_odds_pool": pool,
                "delta": market_p - model_p,
                "rule": ("Hypothesis only: market-model disagreement is not truth "
                         "and does not overwrite DAC p or count as a second channel. Compared per meeting; "
                         "only in_model_window rows match the model's 20-observation horizon."),
            })
    return out
