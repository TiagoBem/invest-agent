#!/usr/bin/env python3
"""ONE real Alpha Vantage request (TIME_SERIES_DAILY compact, IBM by default) to validate the key and the schema.

- Key: ALPHAVANTAGE_API_KEY from process env, else the box env file (agent.common.settings). Never printed; every
  string written or raised is passed through `scrub`, which removes the key value and any apikey= parameter.
- Classifies: ok | invalid_key | throttled (AV 'Note'/'Information' payloads, incl. daily-cap messages) |
  premium_only | provider_error | http_error | network_error | parse_error | blocked_config.
- By default NOTHING from the response body is persisted (AV terms are silent on storage, contract alpha_vantage
  allowed_storage=None). Only metadata goes to reports/av_check_<UTC>.json: status, HTTP code, latency, fields
  present, row count, first/last date, quota counter. --dry-run validates configuration without network."""
import argparse
import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.adapters import alpha_vantage as AV  # noqa: E402
from agent.common import settings  # noqa: E402
from agent.common.fetch import fetch  # noqa: E402

STATE = Path.home() / ".local" / "state" / "invest-agent" / "av_quota.json"   # counts only, outside git


def scrub(s, key):
    s = AV.redact(str(s)) if s is not None else s
    return s.replace(key, "***") if (s and key) else s


def classify(body: bytes) -> tuple[str, dict]:
    try:
        d = json.loads(body)
    except ValueError:
        return "parse_error", {}
    msg = " ".join(str(d.get(k, "")) for k in ("Error Message", "Information", "Note")).lower()
    if "apikey" in msg and ("invalid" in msg or "missing" in msg):
        return "invalid_key", d
    if "premium" in msg and "Time Series (Daily)" not in d:
        return "premium_only", d
    if ("Note" in d or "Information" in d) and "Time Series (Daily)" not in d:
        return "throttled", d
    if "Error Message" in d:
        return "provider_error", d
    return ("ok" if "Time Series (Daily)" in d else "parse_error"), d


def run(symbol: str, fetcher=fetch, quota_path: Path = STATE, out_dir: Path = ROOT / "reports", dry_run: bool = False) -> dict:
    origin = settings.load(["ALPHAVANTAGE_API_KEY"])["ALPHAVANTAGE_API_KEY"]
    import os
    key = os.environ.get(AV.ENV_KEY, "")
    rec = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "symbol": symbol, "key_origin": origin,
           "key_length": len(key) if key else 0, "persisted_body": False}
    if not key:
        rec.update(status="blocked_config", network=0)
    elif dry_run:
        rec.update(status="dry_run_ok", network=0)
    else:
        q = AV.Quota(quota_path)
        refusal = q.acquire()
        if refusal:
            rec.update(status="quota_refused", error=refusal, network=0)
        else:
            t0 = time.monotonic()
            try:
                r = fetcher(AV.daily_url(symbol, key), attempts=1)
            except Exception as e:                     # scrub before anything leaves this function
                r = None
                rec.update(status="network_error", error=scrub(f"{type(e).__name__}: {e}", key))
            rec.update(network=1, latency_ms=round((time.monotonic() - t0) * 1000), quota=q.state)
            if r is not None:
                rec.update(http_status=r.http_status, url=scrub(r.url, key))
                if r.status != "ok":
                    rec.update(status="http_error" if r.http_status else r.status, error=scrub(r.error, key))
                else:
                    st, d = classify(r.body)
                    rec.update(status=st, top_level_fields=sorted(d), message=scrub(
                        next((d[k] for k in ("Error Message", "Information", "Note") if k in d), None), key))
                    if st == "ok":
                        p = AV.parse_daily(r.body)
                        rows = p["rows"]
                        rec.update(rows=len(rows), first_date=rows[0]["date"] if rows else None,
                                   last_date=rows[-1]["date"] if rows else None, meta_symbol=p.get("symbol"),
                                   row_fields=["open", "high", "low", "close", "volume"],
                                   staleness=AV.staleness(rows, date.today()), schema="TIME_SERIES_DAILY/compact")
                    del d                               # body discarded: nothing persisted
    text = json.dumps(rec, indent=1, default=str)
    if key:
        assert key not in text, "key would leak"
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"av_check_{rec['run_utc'][:19].replace(':', '').replace('-', '')}Z.json"
    p.write_text(text)
    rec["written"] = str(p)
    return rec


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--symbol", default="IBM")
    a.add_argument("--dry-run", action="store_true")
    x = a.parse_args(argv)
    r = run(x.symbol, dry_run=x.dry_run)
    print(json.dumps({k: r.get(k) for k in ("status", "http_status", "latency_ms", "rows", "last_date", "key_origin",
                                             "message", "written")}, default=str))
    return 0 if r["status"] in ("ok", "dry_run_ok") else 1


if __name__ == "__main__":
    sys.exit(main())
