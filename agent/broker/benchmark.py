"""SPY benchmark for the Alpaca PAPER cycle report (D-119).

Source: Alpaca Market Data API, Basic (free) plan, IEX feed (D-102). Licence: in-memory only, personal non-commercial use.
SPY prices are fetched per run and never stored; only derived returns (percentages) and the base dates leave this module.
Basis: price return on raw (unadjusted) IEX prices, no dividends. The paper account does not simulate dividends either,
so both legs are on the same basis.

Windows (account leg vs SPY leg):
- since_start: ledger `open.start_equity` vs SPY close of the last regular session that ended (16:00 New York) at or
  before the ledger `open` timestamp (book opened 21 Oct 2026 22:17 UTC -> base = SPY close of 21 Oct 2026).
- since_prior_close: Alpaca account `last_equity` ("equity as of previous trading day at 16:00 ET") vs the SPY close
  of the last session before the current one. Both legs are 16:00 New York closes. Fallback when `last_equity` is
  absent: the last ledger `mark` of an earlier trading date vs the SPY close of that date (marks are taken by the
  cycle, possibly intraday, so the fallback base is labelled).
Current session = New York date of `now` while open, else the date of the latest IEX daily bar.
SPY "now": latest IEX trade while the session is open, otherwise the snapshot reference (IEX daily bar close)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from ..common.timeutil import LISBON
from .market_data import reference_price

NY = ZoneInfo("America/New_York")
SYMBOL = "SPY"
SOURCE = "Alpaca Market Data IEX (Basic plan, in-memory only, D-102)"
BASIS = "price return, raw IEX prices, no dividends (paper account has no dividends either)"


def _ts(s: str) -> datetime:
    import re
    return datetime.fromisoformat(re.sub(r"(\.\d+)", "", s.strip()).replace("Z", "+00:00"))


def _bar_date(b: dict) -> str:
    return _ts(b["t"]).astimezone(NY).date().isoformat()


def _session_end(d: str) -> datetime:
    y, m, dd = map(int, d.split("-"))
    return datetime(y, m, dd, 16, 0, tzinfo=NY)


def closes_by_date(bars: list[dict]) -> dict[str, float]:
    return {_bar_date(b): float(b["c"]) for b in bars or [] if b.get("c")}


def base_close_at(closes: dict[str, float], at: datetime) -> tuple[str | None, float | None]:
    """Close of the last session that ended at or before `at`."""
    ok = [d for d in closes if _session_end(d) <= at]
    if not ok:
        return None, None
    d = max(ok)
    return d, closes[d]


def spy_now(snap: dict, is_open: bool) -> tuple[float | None, str]:
    lt = (snap or {}).get("latestTrade") or {}
    if is_open and lt.get("p"):
        when = _ts(lt["t"]).astimezone(LISBON).strftime("%d/%m %H:%M Lisboa") if lt.get("t") else "n/d"
        return float(lt["p"]), f"IEX latest trade {when}"
    return reference_price(snap)


def _leg(acct_base, acct_now, spy_base, spy_cur, base_date, account_base_label):
    a = acct_now / acct_base - 1
    s = spy_cur / spy_base - 1
    return {"base_date": base_date, "account_base": account_base_label, "account_return": round(a, 6),
            "spy_return": round(s, 6), "excess_pp": round((a - s) * 100, 4)}


def compute(st: dict, equity: float, sess: dict, bars: list[dict], snap: dict, last_equity: float | None = None,
            now: datetime | None = None) -> dict:
    """Pure function: ledger state + current equity + session + in-memory SPY bars/snapshot -> derived returns only."""
    out = {"id": SYMBOL, "source": SOURCE, "basis": BASIS, "since_start": None, "since_prior_close": None, "spy_asof": None, "gaps": []}
    cur, src = spy_now(snap, bool(sess.get("is_open")))
    if not cur:
        out["gaps"].append("no current SPY price from IEX snapshot")
        return out
    out["spy_asof"] = src
    closes = closes_by_date(bars)
    op = st.get("open") or {}
    start_eq = op.get("start_equity", op.get("start_cash"))
    if start_eq and op.get("created_at_utc"):
        d, c = base_close_at(closes, _ts(op["created_at_utc"]))
        if c:
            out["since_start"] = _leg(float(start_eq), equity, c, cur, d, f"ledger open start_equity ({op['created_at_utc'][:10]})")
        else:
            out["gaps"].append("since_start: no SPY close at or before ledger open in the fetched bars")
    else:
        out["gaps"].append("since_start: ledger has no open record with start_equity/created_at_utc")
    if sess.get("is_open") and now is not None:
        cur_day = now.astimezone(NY).date().isoformat()
    else:
        db = (snap or {}).get("dailyBar") or {}
        cur_day = _bar_date(db) if db.get("t") else max(closes, default=None)
    before = [d for d in closes if cur_day and d < cur_day]
    td = sess.get("trading_date")
    prior = [m for m in st.get("marks") or [] if m.get("trading_date") and m.get("equity") and td and m["trading_date"] < td]
    if last_equity and before:
        d = max(before)
        out["since_prior_close"] = _leg(float(last_equity), equity, closes[d], cur, d, "Alpaca account last_equity (16:00 ET)")
    elif prior:
        pm = prior[-1]
        d = pm["trading_date"]
        c = closes.get(d)
        if c:
            out["since_prior_close"] = _leg(float(pm["equity"]), equity, c, cur, d, f"last ledger mark of {d} (fallback)")
        else:
            out["gaps"].append(f"since_prior_close: no SPY daily bar for {d}")
    else:
        out["gaps"].append("since_prior_close: no mark from an earlier trading date yet")
    return out


def fetch_and_compute(data, st: dict, equity: float, sess: dict, now: datetime, last_equity: float | None = None) -> dict:
    """Fetch SPY bars + snapshot in memory and compute. Never raises: failures become a disclosed gap."""
    try:
        op = st.get("open") or {}
        t0 = _ts(op["created_at_utc"]) if op.get("created_at_utc") else now
        marks = [m["trading_date"] for m in st.get("marks") or [] if m.get("trading_date")]
        first = min([t0.astimezone(NY).date()] + [datetime.fromisoformat(d).date() for d in marks[:1]])
        start = (first - timedelta(days=10)).isoformat()
        bars = (data.stock_bars([SYMBOL], start=start) or {}).get(SYMBOL) or []
        snap = (data.stock_snapshots([SYMBOL]) or {}).get(SYMBOL) or {}
    except Exception as e:  # network/HTTP error: report the gap, never block the cycle
        return {"id": SYMBOL, "source": SOURCE, "basis": BASIS, "since_start": None, "since_prior_close": None, "spy_asof": None,
                "gaps": [f"SPY data unavailable: {type(e).__name__}"]}
    return compute(st, equity, sess, bars, snap, last_equity=last_equity, now=now)


def ledger_view(b: dict) -> dict:
    """What the hash-chained mark keeps: derived returns and base dates only, no SPY price levels (D-102)."""
    keep = ("base_date", "account_return", "spy_return", "excess_pp")
    return {"id": b["id"], "source": b["source"], "basis": b["basis"],
            "since_start": {k: b["since_start"][k] for k in keep} if b.get("since_start") else None,
            "since_prior_close": {k: b["since_prior_close"][k] for k in keep} if b.get("since_prior_close") else None,
            "gaps": list(b.get("gaps") or [])}
