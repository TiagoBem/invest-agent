"""Prefetch the morning GDELT ArtList metadata into the same-day cache, away from the packet freeze.

    .venv/bin/python scripts/gdelt_prefetch.py --as-of 2026-11-03

GDELT DOC answers HTTP 429 for bursts from shared egress. The morning build and `scripts/dac_repack.py` call it once
each at the freeze; when that call is still 429 after the backoff, they cite the newest same-day cache retrieved
before the cutoff (agent.daily.free_evidence.latest_gdelt_cache). Run this in the 09:00-09:25 slot together with the
X narrative drop, before the repack. METADATA ONLY: titles, links, seen dates, domains; no article text is fetched.
Exit 0 cached, 3 GDELT still unavailable (the freeze keeps its explicit gap).

D-137: `--window-minutes N` keeps retrying (one full backoff cycle, then a 90 s pause) until a cache is written or the
window closes, so a routine started at 09:00 can cover the whole 09:00-09:25 slot. `--as-of` defaults to today
(Europe/Lisbon). If every attempt fails, the freeze may still cite a cache from up to GDELT_STALE_DAYS earlier days,
labelled STALE in the gap list."""
from __future__ import annotations

import argparse, sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: today in Europe/Lisbon)")
    ap.add_argument("--attempts", type=int, default=6)
    ap.add_argument("--window-minutes", type=float, default=0.0,
                    help="keep retrying (90 s between cycles) until this many minutes have passed")
    a = ap.parse_args(argv)
    import time
    from zoneinfo import ZoneInfo
    from agent.adapters import gdelt as G
    from agent.common.fetch import fetch
    from agent.daily import free_evidence as F
    as_of = a.as_of or datetime.now(ZoneInfo("Europe/Lisbon")).date().isoformat()
    url = G.artlist_url(F.GDELT_QUERY, timespan="1d", maxrecords=25)
    deadline = time.monotonic() + max(0.0, a.window_minutes) * 60
    cycle = 0
    while True:
        cycle += 1
        got = F.fetch_gdelt(fetch, url, attempts=a.attempts)
        if getattr(got, "status", None) == "ok" and getattr(got, "body", None):
            break
        print(f"gdelt_prefetch: cycle {cycle} unavailable ({got.status}, HTTP {got.http_status})", file=sys.stderr)
        if time.monotonic() + 90 >= deadline:
            print("gdelt_prefetch: window closed; freeze keeps the gap (or cites a STALE cache)", file=sys.stderr)
            return 3
        time.sleep(90)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = F.save_gdelt_cache(REPO, as_of, url, got.body, now)
    if out is None:
        print("gdelt_prefetch: HTTP 200 with an empty result set; nothing cached", file=sys.stderr)
        return 3
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
