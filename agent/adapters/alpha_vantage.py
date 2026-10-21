"""Alpha Vantage price adapter — CANDIDATE source (owner decision 3, t10u). Stdlib only.

Status: BLOCKED for storage, AI use and historical evaluation until the provider confirms the terms (contract
`alpha_vantage`: allowed_storage None, allowed_ai_use None). What works without that confirmation:
  * reading the key from env ALPHAVANTAGE_API_KEY only (never from files, never logged; URLs are redacted
    everywhere this module returns or records them);
  * fail-closed status `blocked_config` when the key is unset (no network access);
  * request rate limiting (minimum interval) and daily quota tracking in a JSON state file (no secrets in it);
  * parsing TIME_SERIES_DAILY, detecting provider throttle/information messages and error messages;
  * staleness detection against the expected last US business day;
  * cross-validation against a second source; a series is NEVER marked validated merely because the API answered.
Persisting responses goes through SnapshotStore, which refuses storage while allowed_storage is not True."""
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from ..core import contracts as C

ENV_KEY = "ALPHAVANTAGE_API_KEY"
BASE_URL = "https://www.alphavantage.co/query"
FREE_DAILY_QUOTA = 25          # provider support page (via search, 20 Oct 2026); configurable
MIN_INTERVAL_S = 15.0          # conservative spacing; free tier also limits bursts
_KEY_RE = re.compile(r"(apikey=)[^&\s]+", re.I)


def redact(text: str | None) -> str | None:
    return _KEY_RE.sub(r"\1REDACTED", text) if text else text


def key_status() -> str:
    return "configured" if os.environ.get(ENV_KEY) else f"blocked_config: {ENV_KEY} not set"


@dataclass
class Quota:
    """Daily request counter persisted to a small JSON file (date in UTC, counts only)."""
    path: Path
    daily_limit: int = FREE_DAILY_QUOTA
    min_interval_s: float = MIN_INTERVAL_S
    clock: callable = time.time
    sleep: callable = time.sleep
    state: dict = field(default_factory=dict)

    def _load(self):
        if self.path.exists():
            self.state = json.loads(self.path.read_text())
        today = datetime.fromtimestamp(self.clock(), timezone.utc).date().isoformat()
        if self.state.get("date") != today:
            self.state = {"date": today, "requests": 0, "last_request_epoch": self.state.get("last_request_epoch")}

    def acquire(self) -> str | None:
        """Return None when a request may proceed (after waiting for the minimum interval), else a refusal reason."""
        self._load()
        if self.state["requests"] >= self.daily_limit:
            return f"quota_exhausted: {self.state['requests']}/{self.daily_limit} requests today (UTC)"
        last = self.state.get("last_request_epoch")
        if last is not None:
            wait = self.min_interval_s - (self.clock() - last)
            if wait > 0:
                self.sleep(wait)
        self.state["requests"] += 1
        self.state["last_request_epoch"] = self.clock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.state, sort_keys=True))
        return None

    def remaining(self) -> int:
        self._load()
        return self.daily_limit - self.state["requests"]


def daily_url(symbol: str, key: str, outputsize: str = "compact") -> str:
    return f"{BASE_URL}?{urlencode({'function': 'TIME_SERIES_DAILY', 'symbol': symbol, 'outputsize': outputsize, 'apikey': key})}"


def parse_daily(body: bytes) -> dict:
    """-> {"status": ok|throttled|provider_error|parse_error, "rows": [{date, open, high, low, close, volume}], ...}"""
    try:
        d = json.loads(body)
    except (ValueError, TypeError) as e:
        return {"status": "parse_error", "error": f"not JSON: {e}", "rows": []}
    if "Error Message" in d:
        return {"status": "provider_error", "error": str(d["Error Message"])[:300], "rows": []}
    for k in ("Note", "Information"):
        if k in d and "Time Series (Daily)" not in d:
            return {"status": "throttled", "error": str(d[k])[:300], "rows": []}
    ts = d.get("Time Series (Daily)")
    if not isinstance(ts, dict):
        return {"status": "parse_error", "error": "no 'Time Series (Daily)' object", "rows": []}
    rows = []
    for day, v in ts.items():
        try:
            rows.append({"date": day, "open": float(v["1. open"]), "high": float(v["2. high"]), "low": float(v["3. low"]),
                         "close": float(v["4. close"]), "volume": int(float(v["5. volume"]))})
        except (KeyError, ValueError):
            return {"status": "parse_error", "error": f"bad row {day}", "rows": []}
    rows.sort(key=lambda r: r["date"])
    meta = d.get("Meta Data", {})
    return {"status": "ok", "rows": rows, "symbol": meta.get("2. Symbol"), "last_refreshed": meta.get("3. Last Refreshed"),
            "time_zone": meta.get("5. Time Zone"),
            "adjusted": False, "note": "unadjusted closes: splits/dividends NOT applied (corporate actions must come from another source)"}


def expected_last_session(today: date) -> date:
    """Last weekday strictly before `today` (holidays not modelled -> staleness check is conservative by <=1 day)."""
    d = today - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def staleness(rows: list, today: date, max_business_days: int = 2) -> dict:
    if not rows:
        return {"stale": True, "reason": "no rows"}
    last = date.fromisoformat(rows[-1]["date"])
    exp = expected_last_session(today)
    lag, d = 0, last
    while d < exp:
        d += timedelta(days=1)
        if d.weekday() < 5:
            lag += 1
    return {"stale": lag > max_business_days, "last_date": last.isoformat(), "expected": exp.isoformat(), "business_days_lag": lag}


def cross_validate(rows: list, other: dict | None, other_source_id: str | None, rel_tol: float = 0.005,
                   min_overlap: int = 5) -> dict:
    """Compare closes with a second source {date: close}. Validated only if the second source's contract permits
    storage AND ai use, overlap >= min_overlap and every |diff|/close <= rel_tol."""
    if not other or not other_source_id:
        return {"validated": False, "reason": "no second permitted source configured"}
    try:
        c = C.get(other_source_id)
    except C.LicenceError as e:
        return {"validated": False, "reason": str(e)}
    if c.allowed_storage is not True or c.allowed_ai_use is not True:
        return {"validated": False, "reason": f"second source {other_source_id} not licence-cleared"}
    pairs = [(r["date"], r["close"], other[r["date"]]) for r in rows if r["date"] in other]
    if len(pairs) < min_overlap:
        return {"validated": False, "reason": f"overlap {len(pairs)} < {min_overlap}"}
    bad = [(d, a, b) for d, a, b in pairs if abs(a - b) / b > rel_tol]
    return {"validated": not bad, "overlap": len(pairs), "max_rel_diff": max(abs(a - b) / b for _, a, b in pairs),
            "mismatches": bad[:5], "reason": None if not bad else f"{len(bad)} closes differ by > {rel_tol:.1%}"}


def fetch_daily(symbol: str, fetcher, quota: Quota, today: date | None = None) -> dict:
    """One request (if key set and quota allows). Returns a record with a REDACTED url; never stores bytes."""
    key = os.environ.get(ENV_KEY)
    if not key:
        return {"symbol": symbol, "status": "blocked_config", "error": f"{ENV_KEY} not set", "network": 0}
    refusal = quota.acquire()
    if refusal:
        return {"symbol": symbol, "status": "quota_refused", "error": refusal, "network": 0}
    url = daily_url(symbol, key)
    r = fetcher(url)
    rec = {"symbol": symbol, "url": redact(url), "network": 1, "http_status": r.http_status,
           "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if r.status != "ok":
        return {**rec, "status": r.status, "error": redact(r.error)}
    p = parse_daily(r.body)
    out = {**rec, **p, "error": redact(p.get("error"))}
    if p["status"] == "ok":
        out["staleness"] = staleness(p["rows"], today or date.today())
    out["validation"] = {"validated": False, "reason": "API response alone is never validation"}
    out["licence"] = {"storage": C.get("alpha_vantage").allowed_storage, "ai_use": C.get("alpha_vantage").allowed_ai_use,
                      "status": "BLOCKED for storage/AI/backtests pending provider confirmation"}
    return out
