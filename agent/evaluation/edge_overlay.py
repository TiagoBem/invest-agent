"""Shadow edge-to-action overlays (D-151).

These helpers record counterfactual weights only. They never submit orders,
never rewrite lived hist-sim weights, and never treat a shadow P&L as a
sizing mandate. A volatility tilt is not directional alpha.
"""
from __future__ import annotations


def vol_risk_budget(weight, vol_p_use, vol_clim, *, shrink=0.5):
    """Shrink |weight| when a promoted vol channel exceeds its climatology."""
    if weight is None:
        return None
    w = float(weight)
    if vol_p_use is None or vol_clim is None:
        return w
    vp, vc = float(vol_p_use), float(vol_clim)
    if not (0.0 < vp < 1.0) or not (0.0 < vc < 1.0):
        raise ValueError("vol probabilities must be in (0, 1)")
    shrink = float(shrink)
    if not (0.0 < shrink <= 1.0):
        raise ValueError("shrink must be in (0, 1]")
    if vp > vc:
        return w * shrink
    return w


def apply_overlay(rows):
    """Attach ``shadow_weight`` beside each row; leave ``weight`` untouched."""
    out = []
    for row in rows:
        item = dict(row)
        item["shadow_weight"] = vol_risk_budget(
            row.get("weight"), row.get("vol_p_use"), row.get("vol_clim"))
        out.append(item)
    return out
