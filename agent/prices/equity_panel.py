"""Monthly US equity panel from FREE, licence-cleared sources only (D-095):
  prices  : IEX HIST month-end bars (agent.prices.iex_hist; IEX venue trades, last regular-session trade)
  identity: point-in-time symbol -> SEC CIK from Form 3/4/5 'issuerTradingSymbol' (SEC insider data sets, public)
  shares  : dei:EntityCommonStockSharesOutstanding (SEC companyfacts, cover pages, with filing dates)

Survivorship: every symbol that traded on IEX at a month-end is included, whether or not it still exists today.
Splits: a month return with |log r| > log(1.8) is a split candidate; it is adjusted by the SEC cover-page share
ratio when that ratio is split-like and consistent with the price move, otherwise the stock-month is dropped
(counted in `stats`). Dividends are NOT included (price returns). Disappearing symbols: the return after the last
month-end is unknown; callers choose a delisting assumption (0 % or -30 %) and must report both.
No prices are written to git; the panel is rebuilt from the caches."""
from __future__ import annotations

import gzip, json, math
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import iex_hist

SEC_DERIVED = Path("/workspace/data-cache/sec/derived")
_COMMON = [1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 35, 40, 50, 60, 75, 80, 100, 150, 200]
SPLIT_FACTORS = sorted(set(_COMMON) | {1 / x for x in _COMMON} | {4 / 3, 3 / 4, 5 / 4, 4 / 5})


def month_ends(start="2016-12", end="2100-12") -> list[str]:
    return [d for d in iex_hist.cached_days() if start <= d[:7] <= end and _is_month_end(d)]


def _is_month_end(d):
    me = {m[:7]: m for m in iex_hist.cached_days()}
    return me.get(d[:7]) == d


def load_prices(days, min_trades=1):
    return {d: {s: b for s, b in iex_hist.load_day(d).items() if b["trades"] >= min_trades} for d in days}


class SymbolMap:
    """Point-in-time symbol -> CIK from insider filings (issuerTradingSymbol). A symbol maps to the CIK that most
    recently filed under it within `max_age_days` before the date; ambiguous recent reuse -> the most recent CIK."""

    def __init__(self, path=SEC_DERIVED / "insider_events_v1.jsonl.gz", max_age_days=730):
        self.by = defaultdict(list)
        self.max_age = max_age_days
        with gzip.open(path, "rt") as f:
            for line in f:
                r = json.loads(line)
                s = (r.get("symbol") or "").strip().upper().replace("-", ".").replace("/", ".")
                if s and s not in ("NONE", "N/A", "NA"):
                    self.by[s].append((r["filed"], str(int(r["cik"]))))
        for v in self.by.values():
            v.sort()
        self._dates = {s: [x[0] for x in v] for s, v in self.by.items()}

    def cik(self, symbol: str, d: str) -> str | None:
        s = symbol.upper()
        v = self.by.get(s)
        if not v:
            return None
        i = bisect_right(self._dates[s], d)
        if i == 0:
            return None
        filed, cik = v[i - 1]
        if (date.fromisoformat(d) - date.fromisoformat(filed)).days > self.max_age:
            return None
        return cik


class Shares:
    """dei cover-page shares outstanding per CIK, as (filed, value), point-in-time by filing date."""

    def __init__(self, path=SEC_DERIVED / "annual_v1.jsonl.gz"):
        self.s = {}
        with gzip.open(path, "rt") as f:
            for line in f:
                r = json.loads(line)
                dei = r.get("facts", {}).get("dei:SharesOutstanding")
                if dei and r.get("cik") is not None:
                    v = sorted({(x[3], float(x[2])) for x in dei if x[2] and x[3]})
                    self.s[str(int(r["cik"]))] = v
        self._d = {k: [x[0] for x in v] for k, v in self.s.items()}

    def asof(self, cik, d):
        v = self.s.get(cik)
        if not v:
            return None
        i = bisect_right(self._d[cik], d)
        return v[i - 1][1] if i else None

    def first_after(self, cik, d, within_days=150):
        v = self.s.get(cik)
        if not v:
            return None
        i = bisect_right(self._d[cik], d)
        if i < len(v) and (date.fromisoformat(v[i][0]) - date.fromisoformat(d)).days <= within_days:
            return v[i][1]
        return None


def _split_like(f, tol=0.08):
    """Nearest common split factor (forward or reverse) within `tol` in log terms, else None."""
    if not f or f <= 0:
        return None
    best = min(SPLIT_FACTORS, key=lambda x: abs(math.log(f / x)))
    return best if abs(math.log(f / best)) < tol else None


def monthly_returns(days, prices, symmap, shares, stats=None):
    """-> {symbol_cik_key: {month_end: return over (prev month_end, month_end]}} keyed by (cik or 'SYM:'+symbol).
    A return is only formed when the same identity is present at both ends (same CIK, or same symbol w/o CIK)."""
    st = stats if stats is not None else defaultdict(int)
    out = defaultdict(dict)
    for d0, d1 in zip(days, days[1:]):
        p0, p1 = prices[d0], prices[d1]
        for s, b1 in p1.items():
            b0 = p0.get(s)
            if not b0:
                continue
            c0, c1 = symmap.cik(s, d0), symmap.cik(s, d1)
            if c0 != c1:
                st["identity_change"] += 1
                continue
            r = b1["close"] / b0["close"]
            if abs(math.log(r)) > math.log(1.8):
                st["split_candidates"] += 1
                f = None
                if c1:
                    s0, s1 = shares.asof(c1, d0), shares.first_after(c1, d1) or shares.asof(c1, d1)
                    if s0 and s1:
                        f = _split_like(s1 / s0)
                if f and 0.5 < r * f < 2.0:
                    r = r * f
                    st["split_adjusted"] += 1
                elif _split_like(1 / r, tol=0.04):
                    # price moved by almost exactly a common split ratio but SEC shares do not confirm: ambiguous, drop
                    st["dropped_split_like_unconfirmed"] += 1
                    continue
                else:
                    st["kept_as_genuine_jump"] += 1
            key = c1 or f"SYM:{s}"
            out[key][d1] = r - 1
            st["returns"] += 1
    return out


def key_symbol_on(days, prices, symmap):
    """-> {month_end: {key: symbol}} identity key used by monthly_returns for each symbol on each date."""
    return {d: {(symmap.cik(s, d) or f"SYM:{s}"): s for s in prices[d]} for d in days}
