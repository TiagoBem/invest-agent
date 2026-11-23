"""Shadow factor channels (D-173). A factor from a pre-registered factor plan (e.g. ML4T-2026-11-22) reaches a
hist-sim or live packet ONLY if every pre-registered gate passed in its study, and then only as a labelled shadow
channel: informational, never sized, never traded, never promoted automatically (owner decision required, and the
locked holdout stays untouched until the owner decides). This module only reads candidate files written by the
studies; it never computes or changes a verdict. Wiring into a packet builder is a separate, explicit step."""
from __future__ import annotations

import json
from pathlib import Path

from ..studies import STUDIES_BASE

CANDIDATE_FILES = (STUDIES_BASE / "factor_channels/ml4t_2026-11-22.json",)


def _load(p: Path):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return None


def eligible_channels(files=CANDIDATE_FILES) -> list[dict]:
    out = []
    for p in files:
        d = _load(p)
        if not d:
            continue
        for c in d.get("candidates", []):
            g = c.get("gates") or {}
            if c.get("status") == "shadow_candidate" and g and all(g.values()):
                out.append({**c, "plan": d.get("plan")})
    return out


def packet_block(files=CANDIDATE_FILES) -> dict:
    return {"mode": "shadow", "tradable": False, "label": "pre-registered factor channels that passed every development "
            "gate; shadow only, not evidence for sizing", "channels": eligible_channels(files)}
