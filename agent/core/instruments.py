"""Instrument / asset model. Asset-class-specific required attributes are
validated; nothing is inferred (a bond without a maturity is invalid, not
'perpetual by default')."""
from dataclasses import dataclass, field
from datetime import date

ASSET_CLASSES = ("equity", "etf", "index", "govt_bond", "corp_bond", "fx", "commodity", "crypto", "cash")

REQUIRED = {
    "equity": ("currency", "identifiers"),
    "etf": ("currency", "identifiers"),
    "index": ("currency",),
    "govt_bond": ("currency", "issuer", "maturity"),
    "corp_bond": ("currency", "issuer", "maturity", "coupon_rate"),
    "fx": ("base_currency", "quote_currency"),
    "commodity": ("unit", "currency"),
    "crypto": ("base_currency", "quote_currency"),
    "cash": ("currency",),
}


class InstrumentError(ValueError):
    pass


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    asset_class: str
    name: str
    currency: str | None = None
    identifiers: dict = field(default_factory=dict)   # e.g. {"sec_cik": "0000320193", "ticker": "AAPL", "isin": ...}
    issuer: str | None = None
    maturity: str | None = None                        # ISO date
    coupon_rate: float | None = None                   # decimal per annum
    base_currency: str | None = None
    quote_currency: str | None = None
    unit: str | None = None                            # commodity unit, e.g. "troy_oz"
    exchange: str | None = None

    def __post_init__(self):
        if self.asset_class not in ASSET_CLASSES:
            raise InstrumentError(f"unknown asset_class {self.asset_class!r}")
        missing = [a for a in REQUIRED[self.asset_class] if not getattr(self, a) and getattr(self, a) != 0]
        if missing:
            raise InstrumentError(f"{self.instrument_id}: {self.asset_class} requires {missing}")
        for c in (self.currency, self.base_currency, self.quote_currency):
            if c is not None and not (len(c) == 3 and c.isupper()) and self.asset_class != "crypto":
                raise InstrumentError(f"{self.instrument_id}: currency code {c!r} must be ISO-4217-like")
        if self.maturity is not None:
            date.fromisoformat(self.maturity)
        if self.coupon_rate is not None and not (0 <= self.coupon_rate < 1):
            raise InstrumentError("coupon_rate is a decimal fraction in [0,1)")
        if self.asset_class in ("fx", "crypto") and self.base_currency == self.quote_currency:
            raise InstrumentError("base and quote must differ")


def fx_pair(base: str, quote: str) -> Instrument:
    return Instrument(f"FX:{base}{quote}", "fx", f"{base}/{quote}", base_currency=base, quote_currency=quote)


def ust_constant_maturity(tenor: str) -> dict:
    """Treasury par-curve points are not tradable instruments (no single CUSIP);
    they are modelled as rate SERIES, not Instruments. Returns the series descriptor."""
    return {"series_id": f"UST:PAR:{tenor}", "asset_class": "govt_bond", "kind": "rate_series",
            "unit": "percent_pa", "currency": "USD", "tenor": tenor}


# Honest per-class status, used by PROJECT_STATUS and tests (keep in sync with docs).
ASSET_CLASS_STATUS = {
    "equity": "US fundamentals via SEC (tested on fixture + AAPL); prices only from unvalidated Yahoo; EU via ESEF exploratory",
    "etf": "model only; no holdings/NAV source",
    "index": "model only; no licensed index level source",
    "govt_bond": "US Treasury par yield curve adapter (rates, not bond prices); no bond price/total-return data",
    "corp_bond": "model only; no free price source identified",
    "fx": "ECB reference rates adapter (EUR base, information-only rates)",
    "commodity": "model only; no source with verified terms",
    "crypto": "model only; Kraken public API identified, terms not read, no adapter",
    "cash": "model only; Treasury bill points usable as proxy rate",
}
