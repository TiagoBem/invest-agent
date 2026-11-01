"""Round-0 dispatch: QNT and MAC do not wait on each other (D-131).

Packet reduction is plain Python so the model calls stay on ADV and JUI.
"""
from __future__ import annotations


def reduce_packet(packet: dict) -> dict:
    """Short block index. No model, no new facts."""
    if not isinstance(packet, dict):
        raise TypeError("packet must be an object")
    blocks = []
    for key, value in packet.items():
        if str(key).startswith("_"):
            continue
        kind = type(value).__name__
        length = len(value) if isinstance(value, (list, dict, str)) else None
        blocks.append({"id": str(key), "type": kind, "n": length})
    return {"blocks": blocks, "n_blocks": len(blocks)}


def round0_tasks(packet: dict) -> list[dict]:
    """Two independent tasks. Neither depends_on the other."""
    facts = reduce_packet(packet)
    return [
        {"role": "QNT", "depends_on": [], "schema": "thesis", "packet_facts": facts},
        {"role": "MAC", "depends_on": [], "schema": "thesis", "packet_facts": facts},
    ]
