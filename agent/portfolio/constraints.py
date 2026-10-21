"""Declarative risk constraints for research portfolios; check() lists violations, it never 'fixes' a portfolio."""
from dataclasses import dataclass, field, asdict

from .exposure import exposures


@dataclass(frozen=True)
class Constraints:
    constraints_id: str
    long_only: bool = True
    max_weight: float = 0.10
    max_gross: float = 1.0
    min_cash: float = 0.0
    max_by_sector: float | None = 0.30
    max_by_asset_class: dict = field(default_factory=dict)      # e.g. {"equity": 0.8}
    max_by_currency: dict = field(default_factory=dict)         # e.g. {"USD": 0.6} for a EUR investor
    min_effective_n: float | None = None

    def to_dict(self):
        return asdict(self)


def check(weights: dict, meta: dict, c: Constraints) -> list[str]:
    e = exposures(weights, meta)
    v = []
    for i, w in sorted(weights.items()):
        if c.long_only and w < 0:
            v.append(f"{i}: short position {w:.4f} under long_only")
        if abs(w) > c.max_weight + 1e-12:
            v.append(f"{i}: |weight| {abs(w):.4f} > max_weight {c.max_weight}")
    if e["gross"] > c.max_gross + 1e-12:
        v.append(f"gross {e['gross']:.4f} > max_gross {c.max_gross}")
    if e["cash"] < c.min_cash - 1e-12:
        v.append(f"cash {e['cash']:.4f} < min_cash {c.min_cash}")
    if c.max_by_sector is not None:
        for k, w in e["by_sector"].items():
            if abs(w) > c.max_by_sector + 1e-12:
                v.append(f"sector {k}: {w:.4f} > {c.max_by_sector}")
    for k, lim in c.max_by_asset_class.items():
        if abs(e["by_asset_class"].get(k, 0.0)) > lim + 1e-12:
            v.append(f"asset class {k}: {e['by_asset_class'][k]:.4f} > {lim}")
    for k, lim in c.max_by_currency.items():
        if abs(e["by_currency"].get(k, 0.0)) > lim + 1e-12:
            v.append(f"currency {k}: {e['by_currency'][k]:.4f} > {lim}")
    if c.min_effective_n and (e["concentration"]["effective_n"] or 0) < c.min_effective_n:
        v.append(f"effective N {e['concentration']['effective_n']} < {c.min_effective_n}")
    return v
