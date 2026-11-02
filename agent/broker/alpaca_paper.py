"""Alpaca PAPER trading adapter (D-100 design, D-101 implementation).

ONLY https://paper-api.alpaca.markets is reachable (guard.ALLOWED_HOSTS); there is no code path to a live host.
Order constraints enforced here (pre-trade gate lives in agent/broker/risk.py; this layer re-checks the basics):
  * entries are limit orders (type='limit'); tactical protective exits may be stop-limit sells,
  * side buy/sell, no short selling (sell qty <= held qty),
  * time_in_force: 'day' for US equities/ETFs, 'gtc' for crypto (Alpaca crypto accepts gtc/ioc),
  * client_order_id is mandatory (idempotency: a retry with the same id cannot double-submit)."""
from __future__ import annotations

from . import guard
from .http import Client


class AlpacaPaper:
    def __init__(self, creds: dict | None = None, transport=None):
        self.creds = creds or guard.load_credentials()
        self.base = self.creds["base_url"].rstrip("/")
        guard.check_url(self.base)
        self.http = Client(self.creds, transport)
        self._account = None

    def _url(self, path):
        return f"{self.base}/{path.lstrip('/')}"

    # ---- read-only ----
    def account(self):
        a = self.http.request("GET", self._url("account"))
        guard.assert_paper_account(a)
        self._account = a
        return a

    def clock(self):
        return self.http.request("GET", self._url("clock"))

    def asset(self, symbol: str):
        return self.http.request("GET", self._url(f"assets/{symbol.replace('/', '%2F')}"))

    def positions(self):
        return self.http.request("GET", self._url("positions"))

    def orders(self, status="open", limit=500, after=None, nested=False):
        return self.http.request("GET", self._url("orders"), params={"status": status, "limit": limit, "after": after,
                                                                    "direction": "asc", "nested": str(nested).lower()})

    def order_by_client_id(self, cid: str):
        return self.http.request("GET", self._url("orders:by_client_order_id"), params={"client_order_id": cid})

    def order(self, oid: str):
        return self.http.request("GET", self._url(f"orders/{oid}"))

    def activities(self, activity_types: str, after: str | None = None, page_size: int = 100, max_pages: int = 20):
        """Non-trade activities (e.g. 'CFEE,FEE'), ascending, all pages. Read-only."""
        out, token = [], None
        for _ in range(max_pages):
            page = self.http.request("GET", self._url("account/activities"),
                                     params={"activity_types": activity_types, "after": after, "direction": "asc",
                                             "page_size": page_size, "page_token": token}) or []
            out += page
            if len(page) < page_size:
                break
            token = page[-1].get("id")
        return out

    def calendar(self, start, end):
        return self.http.request("GET", self._url("calendar"), params={"start": start, "end": end})

    def portfolio_history(self, period="1M", timeframe="1D"):
        return self.http.request("GET", self._url("account/portfolio/history"), params={"period": period, "timeframe": timeframe})

    # ---- write (paper only) ----
    def submit_limit(self, symbol: str, side: str, qty: float, limit_price: float, tif: str, client_order_id: str,
                     extended_hours: bool = False):
        if side not in ("buy", "sell"):
            raise guard.BrokerGuardError("side must be buy/sell")
        if qty <= 0 or limit_price <= 0:
            raise guard.BrokerGuardError("qty and limit price must be positive")
        if tif not in ("day", "gtc", "opg", "cls", "ioc"):
            raise guard.BrokerGuardError(f"time_in_force {tif!r} not allowed")
        if not client_order_id:
            raise guard.BrokerGuardError("client_order_id required")
        body = {"symbol": symbol, "qty": _fmt_qty(qty), "side": side, "type": "limit", "time_in_force": tif,
                "limit_price": _fmt_px(limit_price), "client_order_id": client_order_id}
        if extended_hours:
            body["extended_hours"] = True
        return self.http.request("POST", self._url("orders"), body=body)

    def submit_stop_limit(self, symbol: str, qty: float, stop_price: float, limit_price: float, tif: str, client_order_id: str):
        """Sell stop-limit only. Paper host. Used for protocol 002 protective exits, never for entries."""
        if qty <= 0 or stop_price <= 0 or limit_price <= 0:
            raise guard.BrokerGuardError("qty, stop and limit must be positive")
        if limit_price > stop_price + 1e-9:
            raise guard.BrokerGuardError("stop-limit sell requires limit_price at or below stop_price")
        if tif not in ("day", "gtc"):
            raise guard.BrokerGuardError(f"time_in_force {tif!r} not allowed")
        if not client_order_id:
            raise guard.BrokerGuardError("client_order_id required")
        body = {"symbol": symbol, "qty": _fmt_qty(qty), "side": "sell", "type": "stop_limit", "time_in_force": tif,
                "stop_price": _fmt_px(stop_price), "limit_price": _fmt_px(limit_price), "client_order_id": client_order_id}
        return self.http.request("POST", self._url("orders"), body=body)

    def cancel(self, oid: str):
        return self.http.request("DELETE", self._url(f"orders/{oid}"))

    def cancel_all(self):
        return self.http.request("DELETE", self._url("orders"))

    def close_position(self, symbol: str):
        """Only used by the -30% auto-stop / kill flatten (Alpaca submits a market order for this; documented exception
        to limit-only, because flattening must not hang on a stale limit)."""
        return self.http.request("DELETE", self._url(f"positions/{symbol.replace('/', '%2F')}"))


def _fmt_qty(q: float) -> str:
    s = f"{q:.9f}".rstrip("0").rstrip(".")
    return s or "0"


def _fmt_px(p: float) -> str:
    # Alpaca: >= $1 -> max 2 decimals; < $1 -> max 4 decimals
    return f"{p:.2f}" if p >= 1 else f"{p:.4f}"


def round_limit(p: float, side: str) -> float:
    import math
    step = 0.01 if p >= 1 else 0.0001
    n = p / step
    return round((math.floor(n + 1e-9) if side == "buy" else math.ceil(n - 1e-9)) * step, 4)
