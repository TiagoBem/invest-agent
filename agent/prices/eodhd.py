"""EODHD adapter, coded against the public documentation (https://eodhd.com/financial-apis/, llms.txt verified
2026-09-28). NOT ACTIVE: needs Tiago's approval of a plan + cost and a token in env EODHD_API_TOKEN (never in files,
never logged; URLs are redacted in every error/log line). The only use without approval is the public demo token
('demo') on the documented demo tickers, for a contract test whose values are NOT stored.

Endpoints: /api/eod/{SYM}?fmt=json&period=d&order=a&from&to ; /api/splits/{SYM}?fmt=json&from ; /api/div/{SYM}?fmt=json&from ;
/api/exchange-symbol-list/{EX}?fmt=json[&delisted=1]. Documented pitfalls handled: fmt/period/order typos silently fall
back to defaults -> validated locally; dates must be YYYY-MM-DD -> validated; 404s are billed -> callers should check
listings first; demo token returns 403 for other tickers; OHLC raw, adjusted_close recomputed (ignored for returns);
renamed tickers return [] under the old symbol (FB -> META) -> use universe symbol history.
Licence (Terms & Conditions): personal non-commercial use may store/analyse privately; no redistribution or display
of the data -> every derived artefact carries licence['redistribution'] = False and is excluded from publication."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .interface import Bar, Dividend, Listing, NotEntitled, NotFound, ProviderError, Split

BASE = "https://eodhd.com/api"
DEMO_TICKERS = ("AAPL.US", "MSFT.US", "TSLA.US", "VTI.US", "AMZN.US", "MCD.US", "EURUSD.FOREX", "BTC-USD.CC")
ENV = "EODHD_API_TOKEN"
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SYM = re.compile(r"^[A-Z0-9][A-Z0-9.\-_]*\.[A-Z]+$")


def redact(url: str) -> str:
    return re.sub(r"api_token=[^&]+", "api_token=REDACTED", url)


def _http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "invest-agent/0.2 personal research"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class EODHD:
    name = "eodhd"
    licence = {"use": "personal_non_commercial", "redistribution": False, "display": False,
               "source": "https://eodhd.com/financial-apis/terms-conditions"}

    def __init__(self, token=None, demo=False, min_interval_s=0.1, fetch=_http_get):
        self.demo = demo
        self._token = "demo" if demo else (token or os.environ.get(ENV))
        if not self._token:
            raise NotEntitled(f"{ENV} not set and demo=False (provider not approved/configured)")
        self.min_interval_s, self._last, self.fetch, self.calls = min_interval_s, 0.0, fetch, 0

    def _get(self, path, **params):
        if self.demo:
            sym = path.rsplit("/", 1)[-1]
            if path.startswith(("eod/", "splits/", "div/")) and sym not in DEMO_TICKERS:
                raise NotEntitled(f"demo token only covers {DEMO_TICKERS}")
            if path.startswith("exchange-symbol-list"):
                raise NotEntitled("demo token cannot list exchanges")
        for k in ("from", "to"):
            if k in params and params[k] is not None and not _DATE.match(params[k]):
                raise ValueError(f"{k} must be YYYY-MM-DD")
        q = {k: v for k, v in params.items() if v is not None}
        q.update(api_token=self._token, fmt="json")
        url = f"{BASE}/{path}?{urllib.parse.urlencode(q)}"
        wait = self.min_interval_s - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        self.calls += 1
        status, body = self.fetch(url)
        if status in (401, 403):
            raise NotEntitled(f"HTTP {status} for {redact(url)}")
        if status == 404:
            raise NotFound(f"HTTP 404 for {redact(url)}")
        if status != 200:
            raise ProviderError(f"HTTP {status} for {redact(url)}")
        try:
            return json.loads(body)
        except ValueError as e:
            raise ProviderError(f"non-JSON body for {redact(url)}") from e

    @staticmethod
    def _sym(symbol):
        if not _SYM.match(symbol):
            raise ValueError("symbol must be TICKER.EXCHANGE, e.g. AAPL.US")
        return symbol

    def daily_bars(self, symbol, start, end):
        rows = self._get(f"eod/{self._sym(symbol)}", **{"from": start, "to": end, "period": "d", "order": "a"})
        out = [Bar(r["date"], float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r.get("volume") or 0),
                   float(r["adjusted_close"]) if r.get("adjusted_close") is not None else None) for r in rows]
        if any(b.date <= a.date for a, b in zip(out, out[1:])):
            raise ProviderError("bars not strictly ascending")
        return out

    def splits(self, symbol, start="1900-01-01"):
        out = []
        for r in self._get(f"splits/{self._sym(symbol)}", **{"from": start}):
            a, b = (float(x) for x in str(r["split"]).split("/"))
            out.append(Split(r["date"], a / b))
        return out

    def dividends(self, symbol, start="1900-01-01"):
        return [Dividend(r["date"], float(r["value"]), r.get("currency")) for r in self._get(f"div/{self._sym(symbol)}", **{"from": start})]

    def listings(self, exchange="US", delisted=False):
        rows = self._get(f"exchange-symbol-list/{exchange}", delisted=1 if delisted else None)
        return [Listing(f"{r['Code']}.{exchange}", r.get("Name"), r.get("Exchange"), r.get("Isin"), delisted,
                        {"type": r.get("Type"), "country": r.get("Country"), "currency": r.get("Currency")}) for r in rows]
