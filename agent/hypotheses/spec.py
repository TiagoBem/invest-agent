"""Hypothesis specification. A spec is frozen (hashed) at pre-registration; changing anything = a new version."""
import hashlib
import json
from dataclasses import asdict, dataclass, field

FAMILIES = ("rates_duration", "fx", "equity", "macro_regime")


@dataclass(frozen=True)
class HypothesisSpec:
    hypothesis_id: str
    version: int
    family: str
    thesis: str                      # economic rationale
    horizon: str                     # holding / rebalancing horizon
    universe: tuple                  # eligible instruments
    entry_rule: str
    exit_rule: str
    risks: tuple
    est_costs: dict                  # e.g. {"bps_per_unit_turnover": 5}
    invalidation: tuple              # conditions under which the thesis is considered refuted
    data_requirements: tuple         # source ids / series
    benchmark: str                   # id of the benchmark the active return is measured against
    param_grid: dict = field(default_factory=dict)   # every grid point is a counted trial
    signal: str = ""                 # implementation key in agent.hypotheses.strategies
    pit_basis: str = "strict"        # strict | assumption (documented availability assumption)
    status: str = "active"           # active | blocked
    blocked_by: tuple = ()
    notes: str = ""

    def __post_init__(self):
        if self.family not in FAMILIES:
            raise ValueError(f"family must be one of {FAMILIES}")
        if not (self.thesis and self.entry_rule and self.exit_rule and self.invalidation):
            raise ValueError("thesis, entry/exit rules and invalidation conditions are required")
        if self.status == "blocked" and not self.blocked_by:
            raise ValueError("blocked hypotheses must say what blocks them")

    def to_dict(self):
        return asdict(self)

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.to_dict(), sort_keys=True, default=list).encode()).hexdigest()

    def grid(self) -> list:
        keys = sorted(self.param_grid)
        out = [{}]
        for k in keys:
            out = [dict(o, **{k: v}) for o in out for v in self.param_grid[k]]
        return out
