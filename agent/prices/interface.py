"""Provider-neutral price interface.

A provider returns RAW (as-traded) daily bars plus corporate-action events; total returns are built by
agent.prices.total_return from raw closes, splits and cash dividends, so results never depend on a vendor's
recomputed adjusted_close (which changes whenever a new dividend arrives). Survivorship: providers must expose
delisted securities and listing ranges (agent.prices.universe)."""
from dataclasses import dataclass, field
from typing import Protocol


class ProviderError(Exception):
    pass


class NotEntitled(ProviderError):
    """401/403: missing token, demo token outside its tickers, or plan without entitlement."""


class NotFound(ProviderError):
    pass


@dataclass(frozen=True)
class Bar:
    date: str            # YYYY-MM-DD exchange date
    open: float
    high: float
    low: float
    close: float         # raw, as traded
    volume: float        # provider's convention (EODHD: split-adjusted)
    adj_close: float | None = None   # informational only; never used for returns


@dataclass(frozen=True)
class Split:
    date: str            # ex-date
    ratio: float         # new shares per old share (4-for-1 -> 4.0)


@dataclass(frozen=True)
class Dividend:
    ex_date: str
    amount: float        # cash per share, in the price currency, on the ex-date share basis
    currency: str | None = None


@dataclass(frozen=True)
class Listing:
    symbol: str
    name: str | None
    exchange: str | None
    isin: str | None = None
    delisted: bool = False
    meta: dict = field(default_factory=dict)


class PriceProvider(Protocol):
    name: str
    licence: dict        # e.g. {"use": "personal_non_commercial", "redistribution": False}

    def daily_bars(self, symbol: str, start: str, end: str) -> list[Bar]: ...
    def splits(self, symbol: str, start: str = "1900-01-01") -> list[Split]: ...
    def dividends(self, symbol: str, start: str = "1900-01-01") -> list[Dividend]: ...
    def listings(self, exchange: str, delisted: bool) -> list[Listing]: ...
