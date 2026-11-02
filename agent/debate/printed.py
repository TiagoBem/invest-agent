"""Canonical number lines. A model quotes these strings and does not rewrite them."""
from __future__ import annotations


def print_rsk(doc: dict) -> str:
    return (
        f"RSK qty {doc['qty']} stop {doc['stop_price']} "
        f"max_loss_usd {float(doc['max_loss_usd']):.2f} "
        f"daily_loss_used_usd {float(doc['daily_loss_used_usd']):.2f}"
    )


def print_jui(doc: dict) -> str:
    return (
        f"JUI scoreable={str(bool(doc['scoreable'])).lower()} "
        f"pre={float(doc['pre_debate_p']):.4f} "
        f"post={float(doc['post_debate_p']):.4f} "
        f"baseline={float(doc['baseline']):.4f}"
    )


def print_timemachine(doc: dict) -> str:
    return "\n".join(doc.get("verdict_lines") or [])
