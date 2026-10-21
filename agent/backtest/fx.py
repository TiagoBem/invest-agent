"""Currency conversion for backtests (fixture-tested; real use needs licence-cleared FX — ECB reference rates are
cleared for storage and AI use from 2026-10-20T21:00 under the ESCB reuse policy, see contracts).

Rates are quoted as QUOTE currency per 1 BASE (ECB: USD per EUR). Conversion of a USD amount to EUR divides by the
rate. Point in time: the rate used for date t is the latest rate whose date is <= t AND whose publication time is
<= the decision time; if it is older than `max_age_days`, the conversion is refused (stale FX)."""
from bisect import bisect_right
from datetime import date


class StaleFX(Exception):
    pass


def rate_at(fx: dict, t: str, max_age_days: int = 4) -> tuple[str, float]:
    days = sorted(fx)
    i = bisect_right(days, t)
    if i == 0:
        raise StaleFX(f"no FX rate on or before {t}")
    d = days[i - 1]
    age = (date.fromisoformat(t) - date.fromisoformat(d)).days
    if age > max_age_days:
        raise StaleFX(f"latest FX rate {d} is {age} days older than {t}")
    return d, fx[d]


def convert_series(prices: dict, fx: dict, direction: str = "quote_to_base", max_age_days: int = 4) -> dict:
    """prices {date: value in quote ccy} -> {date: value in base ccy} (or the reverse). Records the FX date used."""
    out = {}
    for t, v in sorted(prices.items()):
        d, r = rate_at(fx, t, max_age_days)
        out[t] = {"value": v / r if direction == "quote_to_base" else v * r, "fx_date": d, "fx_rate": r}
    return out


def base_currency_return(r_local: float, fx_start: float, fx_end: float, direction: str = "quote_to_base") -> float:
    """Return in the investor's base currency for an asset priced in the quote currency.
    quote_to_base (e.g. USD asset, EUR investor, rates USD per EUR): (1+r_local) * fx_start/fx_end - 1."""
    f = fx_start / fx_end if direction == "quote_to_base" else fx_end / fx_start
    return (1 + r_local) * f - 1
