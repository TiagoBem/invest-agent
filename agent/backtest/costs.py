from dataclasses import dataclass


@dataclass(frozen=True)
class CostModel:
    """Per-trade cost on traded notional, in basis points. Defaults are ZERO on
    purpose: any non-zero value must be chosen and recorded by the experiment
    (no broker cost schedule has been calibrated)."""
    commission_bps: float = 0.0
    half_spread_bps: float = 0.0
    slippage_bps: float = 0.0
    min_commission: float = 0.0   # currency units per trade

    def cost(self, traded_notional: float) -> float:
        if traded_notional == 0:
            return 0.0
        c = abs(traded_notional) * (self.commission_bps + self.half_spread_bps + self.slippage_bps) / 10_000
        return max(c, self.min_commission)
