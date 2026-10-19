"""Forecast evaluation, benchmarks, backtesting and version comparison.

STATUS: pure scoring functions here and in evaluation.metrics are
implemented and unit-tested; the backtesting framework v0 lives in
agent.backtest. Everything marked
NOT IMPLEMENTED is an interface placeholder; calling it raises
NotImplementedError. Nothing in this module modifies methodology,
assumptions or registered records.
"""
import math
from dataclasses import dataclass
from typing import Protocol


# ---------------------------------------------------------------- implemented
def brier_score(p: float, outcome: bool) -> float:
    """(p - o)^2 for a binary event; lower is better; 0.25 = always saying 50 %."""
    if not 0.0 <= p <= 1.0:
        raise ValueError("p must be in [0,1]")
    return (p - (1.0 if outcome else 0.0)) ** 2


def log_score(p: float, outcome: bool, eps: float = 1e-12) -> float:
    """Negative log-likelihood of the realised outcome (lower is better)."""
    if not 0.0 <= p <= 1.0:
        raise ValueError("p must be in [0,1]")
    q = p if outcome else 1.0 - p
    return -math.log(max(q, eps))


def interval_hit(lo: float, hi: float, realised: float) -> bool:
    if lo > hi:
        raise ValueError("lo > hi")
    return lo <= realised <= hi


def simple_cost_bps(notional: float, commission_bps: float, half_spread_bps: float, slippage_bps: float) -> float:
    """Transaction cost = notional * (commission + half-spread + slippage) / 10_000.
    Implemented as arithmetic only; the bps inputs are NOT calibrated to any broker (e.g. any retail broker)."""
    return abs(notional) * (commission_bps + half_spread_bps + slippage_bps) / 10_000


# ------------------------------------------------------------ NOT IMPLEMENTED
@dataclass(frozen=True)
class EvaluationRecord:
    forecast_record_id: str
    evaluated_at_utc: str
    realised_outcome: object
    score: float | None
    score_null_reason: str | None
    price_sources: list


class PointInTimeData(Protocol):
    """Implemented for in-memory observations in agent.core.pit (leakage guard
    tested); NOT yet wired to facts/prices from snapshots. Contract: every query takes `as_of`
    and returns only data that was published (filed / released) on or before it.
    Facts already follow this rule via agent.facts.extract_annual(as_of=...).
    Prices need a validated source with as-of semantics; macro needs vintages
    (e.g. ALFRED) to avoid revised-data leakage."""
    def facts(self, ticker: str, as_of: str) -> dict: ...
    def prices(self, ticker: str, start: str, end: str, as_of: str) -> list: ...


def evaluate_due_forecasts(registry_path, today: str) -> list[EvaluationRecord]:
    """NOT IMPLEMENTED. Will: find forecasts with evaluation_date <= today, compute
    outcomes from validated data, append 'evaluation' records (never edit the
    forecast), score only if a probability/interval was registered."""
    raise NotImplementedError("forecast evaluation not implemented")


def benchmark_total_return(ticker: str, start: str, end: str) -> float:
    """NOT IMPLEMENTED: needs validated prices AND dividends."""
    raise NotImplementedError("benchmark returns need a validated price+dividend source")


class Backtester(Protocol):   # superseded by agent.backtest.simulator (v0); kept as the contract
    """NOT IMPLEMENTED. Contract: walk-forward over rebalancing dates t; at each t
    the strategy sees only PointInTimeData(as_of=t); fills at the next tradable
    price with simple_cost_bps (or a calibrated model); reports net returns,
    benchmark-relative returns, drawdown, turnover; out-of-sample window
    fixed before any run; every run registered with parameters (multiple-testing log)."""
    def run(self, strategy, start: str, end: str, oos_start: str) -> dict: ...


def compare_versions(baseline_version: str, candidate_version: str, case_ids: list[str]) -> dict:
    """NOT IMPLEMENTED. Will: run both methodology versions on identical frozen
    cases (same snapshots), report metric deltas, and require a pre-registered
    acceptance rule. Never switches the production version by itself."""
    raise NotImplementedError("controlled version comparison not implemented")
