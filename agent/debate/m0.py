"""Metacognition M0 (D-114). Deterministic gate for blind pre-debate vs post-debate probabilities.

No language model is consulted. If the post-debate probability is higher than the pre-debate probability
and no new evidence ids are listed, sizing uses the pre-debate probability.
"""
from __future__ import annotations


def sizing_probability(pre_p, post_p, change_reason="", new_evidence=None) -> dict:
    """Return {ok, sizing_p, anti_escalation, reasons}.

    `sizing_p` is the probability the position sizer must use. `ok` is false when the fields themselves
    are unusable (out of range, or a probability change with no reason). Anti-escalation is not a failure:
    the order stands, but at the starting probability.
    """
    try:
        pre = float(pre_p)
        post = float(post_p)
    except (TypeError, ValueError):
        return {"ok": False, "sizing_p": None, "anti_escalation": False, "reasons": ["probabilities must be numbers"]}
    if not (0.0 <= pre <= 1.0) or not (0.0 <= post <= 1.0):
        return {"ok": False, "sizing_p": None, "anti_escalation": False, "reasons": ["probability outside [0, 1]"]}
    evidence = []
    for item in (new_evidence or []):
        if item is None:
            continue
        text = str(item).strip()
        if text:
            evidence.append(text)
    reason = (change_reason or "").strip()
    changed = abs(post - pre) > 1e-12
    if changed and not reason:
        return {"ok": False, "sizing_p": None, "anti_escalation": False,
                "reasons": ["change_reason required when pre-debate and post-debate probabilities differ"]}
    rose = post > pre + 1e-12
    if rose and not evidence:
        return {"ok": True, "sizing_p": pre, "anti_escalation": True,
                "reasons": ["confidence rose without new evidence; sizing uses the pre-debate probability"]}
    return {"ok": True, "sizing_p": post, "anti_escalation": False, "reasons": []}
