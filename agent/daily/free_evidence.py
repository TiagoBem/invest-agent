"""D-111 free evidence for the morning bundle: IEX HIST prices, GDELT metadata, Benzinga metadata, paper holdings.

Live calls run only when the morning wrapper has set INVEST_AGENT_DAILY_BOX_ENV=1 (or a caller passes fixtures).
Alpaca SIP bars are compared in memory and then dropped. The stored flag is status plus the relative difference.
Benzinga headlines are dropped by agent.broker.news.metadata_only before anything is returned.

SEC fails-to-deliver remains the offline check of IEX (D-095). This module does not download it.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ..adapters import gdelt as G
from ..broker.ledger import PORTFOLIO_ID, BrokerLedger
from ..broker.news import evidence_item as benzinga_evidence, metadata_only
from ..debate.day_packet import calendar_block, calendar_for

NY = ZoneInfo("America/New_York")
REL_DIFF_MAX = 0.005
GDELT_QUERY_ID = "macro"
GDELT_QUERY = "(Federal Reserve OR ECB OR FOMC)"


def _aware(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def _le(ts: str | None, cutoff: str) -> bool:
    if not ts:
        return False
    try:
        return _aware(ts) <= _aware(cutoff)
    except ValueError:
        return False


def session_available_at(session: str) -> str:
    """Conservative publication time: midnight America/New_York on the next calendar day."""
    y, m, d = map(int, session.split("-"))
    nxt = date(y, m, d) + timedelta(days=1)
    return datetime(nxt.year, nxt.month, nxt.day, tzinfo=NY).isoformat()


def choose_session(days: list[str], as_of: str, cutoff: str) -> str | None:
    ok = []
    for d in days:
        if d > as_of:
            continue
        try:
            avail = session_available_at(d)
        except ValueError:
            continue
        if _le(avail, cutoff):
            ok.append(d)
    return ok[-1] if ok else None


def cross_check(iex_close: float, sip_close: float | None) -> dict:
    """Compare one IEX close with one in-memory SIP close. The SIP close is not copied into the result."""
    out = {"status": "unchecked", "threshold": REL_DIFF_MAX, "rel_diff": None, "feed": None}
    if sip_close is None or not iex_close:
        return out
    rel = abs(float(sip_close) - float(iex_close)) / abs(float(iex_close))
    out.update(status="fail" if rel > REL_DIFF_MAX else "pass", rel_diff=rel, feed="sip")
    return out


def price_records(session: str, bars: dict, sip: dict | None, cutoff: str) -> list[dict]:
    avail = session_available_at(session)
    if not _le(avail, cutoff):
        return []
    out = []
    for sym in sorted(bars):
        bar = bars[sym] or {}
        close = bar.get("close")
        if close is None or float(close) <= 0:
            continue
        sip_close = None if sip is None else sip.get(sym)
        out.append({"symbol": sym, "session": session, "close": float(close), "trades": bar.get("trades"),
                    "available_at": avail, "price_validation": cross_check(float(close), sip_close)})
    return out


def equity_symbols(holdings: dict | None) -> list[str]:
    if not holdings:
        return []
    out = []
    for p in holdings.get("positions") or []:
        s = str(p.get("symbol") or "").upper().replace("/", "")
        compact = s.replace(".", "").replace("-", "")
        # Class shares (BRK.B) stay. Crypto pairs such as ETHUSD are not IEX names.
        if compact.isalpha() and 1 <= len(compact) <= 5:
            out.append(s)
    return sorted(set(out))


def positions_from_api(rows) -> list[dict]:
    """Keep quantity and average entry (own-account records). Drop marks and last prices."""
    out = []
    for p in rows or []:
        sym = str(p.get("symbol") or "").replace("/", "")
        if not sym or p.get("qty") in (None, ""):
            continue
        avg = p.get("avg_entry_price")
        out.append({"symbol": sym, "qty": float(p["qty"]),
                    "avg_cost": float(avg) if avg not in (None, "") else None})
    return out


def holdings_from_ledger(path: Path) -> dict | None:
    if not path.exists():
        return None
    st = BrokerLedger(path).state()
    if not st.get("open"):
        return None
    positions = []
    for sym, p in sorted(st["positions"].items()):
        qty = float(p["qty"])
        positions.append({"symbol": sym, "qty": qty, "avg_cost": (p["cost"] / qty) if qty else None})
    return {"portfolio_id": PORTFOLIO_ID, "source": "broker_ledger", "cash": float(st["cash"]), "positions": positions}


def ledger_path(base: Path) -> Path | None:
    local = Path(base) / "studies" / "paper" / "broker_ALPACA-PAPER-001.jsonl"
    if local.exists():
        return local
    if os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1" and BrokerLedger.DEFAULT.exists():
        return BrokerLedger.DEFAULT
    return None


def gdelt_evidence(body: bytes, retrieved_at: str, cutoff: str) -> dict | None:
    rows = [r for r in G.parse_artlist(body) if _le(r.get("seendate"), cutoff)]
    if not rows:
        return None
    ev = G.to_evidence(GDELT_QUERY_ID, GDELT_QUERY, rows, "daily", retrieved_at)
    ev["kind"] = "news"
    ev["available_at"] = max(r["seendate"] for r in rows)
    return ev


def benzinga_rows(items, cutoff: str) -> list[dict]:
    return [r for r in metadata_only(items) if _le(r.get("time"), cutoff)]


def empty_free_evidence(as_of: str, gaps: list | None = None) -> dict:
    return {"schema": "free_evidence/1", "prices": [], "news": [], "holdings": None,
            "calendar": calendar_block(as_of, {}), "gaps": list(gaps or [])}


def _gap(gaps: list, label: str):
    gaps.append(label)


def _try_alpaca_creds():
    from ..broker import guard
    return guard.load_credentials()


def _sip_closes(symbols: list[str], session: str, creds) -> dict:
    from ..broker.market_data import AlpacaData
    data = AlpacaData(creds, feed="sip")
    closes = {}
    for i in range(0, len(symbols), 50):
        chunk = symbols[i:i + 50]
        bars = data.stock_bars(chunk, start=session, end=session, timeframe="1Day", limit=1000)
        for sym, rows in (bars or {}).items():
            if rows and rows[-1].get("c") is not None:
                closes[sym] = float(rows[-1]["c"])
    return closes


def _benzinga_items(symbols: list[str], creds):
    from ..broker.market_data import AlpacaData
    if not symbols:
        return []
    return AlpacaData(creds).news(symbols[:50], limit=30)


def _live_positions(creds):
    from ..broker.alpaca_paper import AlpacaPaper
    paper = AlpacaPaper(creds)
    acct = paper.account()
    rows = paper.positions()
    cash = acct.get("cash") if isinstance(acct, dict) else None
    return {"portfolio_id": PORTFOLIO_ID, "source": "alpaca_paper_positions",
            "cash": float(cash) if cash not in (None, "") else None,
            "positions": positions_from_api(rows)}


def collect_live(base: Path, as_of: str, fetcher, cutoff: str, *,
                 iex_days=None, iex_load=None, holdings=None, creds=None) -> dict:
    """Best-effort. A missing source becomes a gap, never an exception for the morning run."""
    gaps: list[str] = []
    if holdings is None:
        path = ledger_path(base)
        holdings = holdings_from_ledger(path) if path else None
        if holdings is None:
            _gap(gaps, "holdings: paper ledger not found")
    if creds is None:
        try:
            creds = _try_alpaca_creds()
        except Exception:
            creds = None
            _gap(gaps, "alpaca: credentials not configured")
    if creds is not None:
        try:
            live = _live_positions(creds)
            if holdings and live.get("cash") is None:
                live["cash"] = holdings.get("cash")
            holdings = live
        except Exception:
            _gap(gaps, "alpaca: positions unavailable; ledger kept when present")
    symbols = equity_symbols(holdings)
    prices: list[dict] = []
    if not symbols:
        _gap(gaps, "prices: no equity symbols in the paper book")
    else:
        try:
            from ..prices import iex_hist
            days = iex_days() if iex_days else iex_hist.cached_days()
            load = iex_load or iex_hist.load_day
            session = choose_session(list(days), as_of, cutoff)
            if not session:
                _gap(gaps, "prices: no IEX session available at the cutoff")
            else:
                bars = load(session) or {}
                picked = {s: bars[s] for s in symbols if isinstance(bars.get(s), dict) and bars[s].get("close")}
                missing = [s for s in symbols if s not in picked]
                if missing:
                    _gap(gaps, "prices: no IEX bar for " + ",".join(missing))
                sip = None
                if creds is not None and picked:
                    try:
                        sip = _sip_closes(list(picked), session, creds)
                    except Exception:
                        sip = None
                        _gap(gaps, "alpaca_sip: unavailable")
                prices = price_records(session, picked, sip, cutoff)
                del sip
        except Exception:
            _gap(gaps, "prices: IEX cache unavailable")
    news = []
    try:
        url = G.artlist_url(GDELT_QUERY, timespan="1d", maxrecords=25)
        got = fetcher(url, attempts=1)
        if getattr(got, "status", None) == "ok" and got.body:
            ev = gdelt_evidence(got.body, cutoff, cutoff)
            if ev:
                news.append(ev)
            else:
                _gap(gaps, "news: GDELT returned no articles at or before the cutoff")
        else:
            _gap(gaps, "news: GDELT fetch failed")
    except Exception:
        _gap(gaps, "news: GDELT fetch failed")
    if creds is not None and symbols:
        try:
            raw = _benzinga_items(symbols, creds)
            rows = benzinga_rows(raw, cutoff)
            del raw
            ev = benzinga_evidence(rows)
            if ev:
                news.append(ev)
            else:
                _gap(gaps, "news: Benzinga returned no items at or before the cutoff")
        except Exception:
            _gap(gaps, "news: Benzinga unavailable")
    try:
        calendar = calendar_for(base, as_of)
    except Exception:
        calendar = calendar_block(as_of, {})
        _gap(gaps, "calendar: vintage files unreadable")
    return {"schema": "free_evidence/1", "prices": prices, "news": news, "holdings": holdings,
            "calendar": calendar, "gaps": gaps}
