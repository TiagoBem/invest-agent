"""No-transaction band for protocol 002 core/buyback rebalancing (D-167).

Default `core_rebalance_band` is 0 (OFF). The live cycle must not enable a
non-zero band unless a later decision explicitly does so. See
`docs/protocols/NT_BAND_D167_PREREGISTRATION.json`.

The band applies only to an already-held core or dev_supported name with
target_weight > 0. Initial entries and target-0 exits are not skipped by the
band. `min_trade_usd` still applies in every case.
"""
from __future__ import annotations

CORE_BUYBACK_TIERS = frozenset({"core", "dev_supported"})


def dollar_band(*, protocol_id: str, tier: str, target_weight: float, current_qty: float,
                equity: float, min_trade_usd: float, core_rebalance_band: float = 0.0,
                rebalance_band: float = 0.25, target_value: float = 0.0) -> float:
    """Dollar notional below which a planned lot is skipped.

    Protocol 002 core/buyback: max(min_trade_usd, band * equity) when the name
    is already held and still targeted; otherwise min_trade_usd only.
    Other sleeves keep the legacy max(min_trade_usd, rebalance_band * target_value).
    """
    floor = float(min_trade_usd)
    if str(protocol_id) in ("002", "ALPACA-PAPER-002") and tier in CORE_BUYBACK_TIERS:
        if abs(float(current_qty)) > 1e-9 and float(target_weight) > 0:
            return max(floor, float(core_rebalance_band or 0.0) * float(equity))
        return floor
    return max(floor, float(rebalance_band) * float(target_value))


def should_skip_lot(*, target_weight: float, delta_qty: float, ref_price: float,
                    band_usd: float) -> bool:
    """True when a still-targeted name's notional drift is inside the dollar band."""
    if float(target_weight) > 0 and abs(float(delta_qty)) * float(ref_price) < float(band_usd):
        return True
    return False


def should_skip_cost_te(*, modelled_cost_usd: float, equity: float, weight_drift: float,
                        te_cost_frac: float | None) -> bool:
    """Diagnostic gate: skip if cost exceeds te_cost_frac * equity * drift^2.

    Pre-registered in D-167 as a non-promotional diagnostic. `te_cost_frac is
    None` disables the gate.
    """
    if te_cost_frac is None:
        return False
    return float(modelled_cost_usd) > float(te_cost_frac) * float(equity) * (float(weight_drift) ** 2)
