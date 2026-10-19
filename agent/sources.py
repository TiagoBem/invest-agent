"""Source definitions and parsers for SEC EDGAR, FRED and the (unvalidated)
Yahoo chart endpoint. Parsers are pure and raise ParseError; they never fill in
missing values."""
import csv
import io
import json
from datetime import date, datetime
from zoneinfo import ZoneInfo


class ParseError(Exception):
    pass


def cik10(cik: str | int) -> str:
    return str(int(str(cik))).zfill(10)


def sec_companyfacts_url(cik) -> str:
    return f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10(cik)}.json"


def sec_submissions_url(cik) -> str:
    return f"https://data.sec.gov/submissions/CIK{cik10(cik)}.json"


SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FRED_DGS10_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd={start}"


def yahoo_chart_url(ticker: str, rng: str = "15y") -> str:
    return (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
            f"?range={rng}&interval=1d&events=div%2Csplits")


STOOQ_URL = "https://stooq.com/q/d/l/?s={t}.us&i=d"
NASDAQ_URL = "https://api.nasdaq.com/api/quote/{t}/info?assetclass=stocks"


def parse_json(b: bytes) -> dict:
    try:
        return json.loads(b)
    except ValueError as e:
        raise ParseError(f"not JSON: {e}") from e


def parse_fred_latest(b: bytes, series: str = "DGS10") -> dict:
    try:
        rows = list(csv.reader(io.StringIO(b.decode("utf-8"))))
    except UnicodeDecodeError as e:
        raise ParseError("FRED body not UTF-8") from e
    if not rows or len(rows[0]) != 2 or rows[0][1] != series:
        raise ParseError(f"unexpected FRED header {rows[:1]}")
    for r in reversed(rows[1:]):
        if len(r) == 2 and r[1].strip() not in ("", "."):
            try:
                v = float(r[1])
            except ValueError as e:
                raise ParseError(f"bad FRED value {r[1]!r}") from e
            return {"series": series, "observation_date": date.fromisoformat(r[0]).isoformat(),
                    "value_percent": v, "value_raw": r[1].strip()}
    raise ParseError("no numeric FRED observation")


def parse_yahoo_chart(b: bytes) -> dict:
    d = parse_json(b)
    try:
        res = d["chart"]["result"][0]
        meta = res["meta"]
        tz = ZoneInfo(meta.get("exchangeTimezoneName") or "America/New_York")
        ts = res["timestamp"]
        q = res["indicators"]["quote"][0]
        closes = q["close"]
    except (KeyError, IndexError, TypeError) as e:
        raise ParseError(f"unexpected Yahoo chart structure: {e}") from e
    if d["chart"].get("error"):
        raise ParseError(f"Yahoo error: {d['chart']['error']}")
    series = []
    for t, c in zip(ts, closes):
        if c is None:
            continue
        series.append((datetime.fromtimestamp(t, tz).date().isoformat(), float(c)))
    if not series:
        raise ParseError("no closes")
    splits = []
    for s in (res.get("events", {}) or {}).get("splits", {}).values():
        splits.append({"date": datetime.fromtimestamp(s["date"], tz).date().isoformat(),
                       "ratio": float(s["numerator"]) / float(s["denominator"]),
                       "label": s.get("splitRatio")})
    price = meta.get("regularMarketPrice")
    pt = meta.get("regularMarketTime")
    return {
        "symbol": meta.get("symbol"), "currency": meta.get("currency"),
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName"),
        "regular_market_price": float(price) if price is not None else None,
        "regular_market_time_local": datetime.fromtimestamp(pt, tz).isoformat() if pt else None,
        "regular_market_date": datetime.fromtimestamp(pt, tz).date().isoformat() if pt else None,
        "closes": series,                      # split-adjusted closes (Yahoo convention, not dividend-adjusted)
        "splits": sorted(splits, key=lambda s: s["date"]),
    }


def close_on_or_before(closes: list, day: str) -> tuple[str, float] | None:
    best = None
    for d, c in closes:
        if d <= day:
            best = (d, c)
        else:
            break
    return best


def split_factor_after(splits: list, day: str) -> float:
    """Cumulative split ratio for splits strictly after `day`. Per-share values
    reported on `day` must be divided by this (share counts multiplied) to be
    comparable with today's split-adjusted prices."""
    f = 1.0
    for s in splits:
        if s["date"] > day:
            f *= s["ratio"]
    return f
