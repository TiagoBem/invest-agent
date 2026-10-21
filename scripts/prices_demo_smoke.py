#!/usr/bin/env python3
"""Contract smoke test of the EODHD adapter with the PUBLIC demo token on ONE demo ticker (no registration, no
account). Per the EODHD terms nothing price-like is stored: only HTTP outcome, row count, field names and structural
checks. Writes reports/prices_demo_smoke_<date>.json. Manual only; not part of the test suite or the daily path."""
import json, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.prices import eodhd
from agent.prices.interface import NotEntitled

fields = {}


def spy(url, timeout=30):
    st, body = eodhd._http_get(url, timeout)
    try:
        j = json.loads(body)
        fields[url.split("/api/")[1].split("?")[0]] = sorted(j[0].keys()) if isinstance(j, list) and j else type(j).__name__
    except ValueError:
        pass
    return st, body


p = eodhd.EODHD(demo=True, fetch=spy, min_interval_s=1.0)
out = {"run": datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds"), "token": "public demo", "ticker": "AAPL.US"}
b = p.daily_bars("AAPL.US", "2026-09-01", "2026-09-30")
out["eod"] = {"rows": len(b), "ascending": all(x.date < y.date for x, y in zip(b, b[1:])), "dates_in_range": all("2026-09-01" <= x.date <= "2026-09-30" for x in b),
              "ohlc_consistent": all(x.low <= min(x.open, x.close) and x.high >= max(x.open, x.close) for x in b), "adj_present": all(x.adj_close is not None for x in b)}
out["splits_rows"] = len(p.splits("AAPL.US", "2000-01-01"))
out["dividends_rows"] = len(p.dividends("AAPL.US", "2026-01-01"))
try:
    p.daily_bars("NVDA.US", "2026-09-01", "2026-09-30"); out["non_demo_blocked_locally"] = False
except NotEntitled:
    out["non_demo_blocked_locally"] = True
out["fields"], out["http_calls"] = fields, p.calls
out["stored_values"] = "none (counts, field names and booleans only)"
d = out["run"][:10]
(ROOT / f"reports/prices_demo_smoke_{d}.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
