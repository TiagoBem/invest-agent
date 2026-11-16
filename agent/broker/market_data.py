"""Alpaca market-data adapter (Basic/free plan: IEX real-time for US equities, SIP only older than 15 min; crypto).

LICENCE VERDICT (D-102, DATA_SOURCES_AND_LICENSES.md): Alpaca Terms & Conditions allow Content (incl. market data)
"exclusively for personal and noncommercial access and use"; no copying/republishing "to any other computer, server,
web site or other medium for publication or distribution"; redistribution of API data is not allowed (Alpaca support).
=> IN-MEMORY ONLY. This module never writes market data to disk and has no cache. The only Alpaca prices persisted
are the reference/limit prices and fills of OUR OWN paper orders inside the broker ledger (own account records).
No bulk series, no snapshot files, nothing under data/."""
from __future__ import annotations

from . import guard
from .http import Client

DATA = guard.MARKET_DATA


class AlpacaData:
    def __init__(self, creds: dict | None = None, transport=None, feed: str = "iex"):
        self.creds = creds or guard.load_credentials()
        self.http = Client(self.creds, transport)
        self.feed = feed

    def stock_snapshots(self, symbols):
        out = {}
        syms = list(symbols)
        for i in range(0, len(syms), 100):
            r = self.http.request("GET", f"{DATA}/v2/stocks/snapshots", params={"symbols": ",".join(syms[i:i + 100]), "feed": self.feed})
            out.update(r or {})
        return out

    def stock_bars(self, symbols, start, end=None, timeframe="1Day", limit=10000):
        out, token = {}, None
        while True:
            r = self.http.request("GET", f"{DATA}/v2/stocks/bars", params={"symbols": ",".join(symbols), "timeframe": timeframe,
                                                                        "start": start, "end": end, "limit": limit, "feed": self.feed,
                                                                        "adjustment": "raw", "page_token": token})
            for s, bars in (r.get("bars") or {}).items():
                out.setdefault(s, []).extend(bars)
            token = r.get("next_page_token")
            if not token:
                return out

    def crypto_latest_quotes(self, symbols):
        r = self.http.request("GET", f"{DATA}/v1beta3/crypto/us/latest/quotes", params={"symbols": ",".join(symbols)})
        return (r or {}).get("quotes", {})

    def crypto_snapshots(self, symbols):
        r = self.http.request("GET", f"{DATA}/v1beta3/crypto/us/snapshots", params={"symbols": ",".join(symbols)})
        return (r or {}).get("snapshots", {})

    def news(self, symbols, limit=50, start=None, end=None):
        """Benzinga headlines via the Alpaca news endpoint. In-memory only: callers must drop titles before any write
        (see agent.broker.news.metadata_only). include_content is false so article bodies are not requested."""
        params = {"symbols": ",".join(symbols), "limit": limit, "include_content": "false", "exclude_contentless": "true",
                  "start": start, "end": end}
        r = self.http.request("GET", f"{DATA}/v1beta1/news", params=params)
        return (r or {}).get("news") or []


def reference_price(snap: dict) -> tuple[float | None, str]:
    """Reference for a limit: today's IEX daily close if present, else latest IEX trade, else previous daily close."""
    if not snap:
        return None, "none"
    db, lt, pdb = snap.get("dailyBar") or {}, snap.get("latestTrade") or {}, snap.get("prevDailyBar") or {}
    if db.get("c"):
        return float(db["c"]), f"IEX dailyBar close {db.get('t', '')[:10]}"
    if lt.get("p"):
        return float(lt["p"]), f"IEX latest trade {lt.get('t', '')[:19]}"
    if pdb.get("c"):
        return float(pdb["c"]), f"IEX prevDailyBar close {pdb.get('t', '')[:10]}"
    return None, "none"


def quote_for_risk(snap: dict, side: str = "buy") -> tuple[float | None, str | None, str]:
    """Live IEX touch for risk math (D-158/D-159): ask on a buy, bid on a sell.

    Returns (price, iso_timestamp, note). price is None when the snapshot has no usable quote.
    A wide spread (>2% of mid) is refused so a stale one-sided book cannot invent an entry.
    The limit reference (`reference_price`) stays on dailyBar/trade; only stop / max-loss math
    should use this touch so a thin dailyBar print cannot put a valid stop above the book.
    """
    if not snap or side not in ("buy", "sell"):
        return None, None, "no quote"
    q = snap.get("latestQuote") or {}
    try:
        bid, ask = float(q["bp"]), float(q["ap"])
    except (KeyError, TypeError, ValueError):
        return None, None, "no quote"
    if bid <= 0 or ask <= 0 or ask < bid - 1e-12:
        return None, None, "no quote"
    mid = 0.5 * (bid + ask)
    if mid > 0 and (ask - bid) / mid > 0.02 + 1e-12:
        return None, None, "quote spread > 2%"
    px = ask if side == "buy" else bid
    ts = q.get("t")
    if not ts:
        return None, None, "quote missing timestamp"
    return px, str(ts), f"IEX latestQuote {'ask' if side == 'buy' else 'bid'}"

