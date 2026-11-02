"""Prefetch the morning GDELT ArtList metadata into the same-day cache, away from the packet freeze.

    .venv/bin/python scripts/gdelt_prefetch.py --as-of 2026-11-03

GDELT DOC answers HTTP 429 for bursts from shared egress. The morning build and `scripts/dac_repack.py` call it once
each at the freeze; when that call is still 429 after the backoff, they cite the newest same-day cache retrieved
before the cutoff (agent.daily.free_evidence.latest_gdelt_cache). Run this in the 09:00-09:25 slot together with the
X narrative drop, before the repack. METADATA ONLY: titles, links, seen dates, domains; no article text is fetched.
Exit 0 cached, 3 GDELT still unavailable (the freeze keeps its explicit gap)."""
from __future__ import annotations

import argparse, sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--attempts", type=int, default=6)
    a = ap.parse_args(argv)
    from agent.adapters import gdelt as G
    from agent.common.fetch import fetch
    from agent.daily import free_evidence as F
    url = G.artlist_url(F.GDELT_QUERY, timespan="1d", maxrecords=25)
    got = F.fetch_gdelt(fetch, url, attempts=a.attempts)
    if getattr(got, "status", None) != "ok" or not getattr(got, "body", None):
        print(f"gdelt_prefetch: unavailable ({got.status}, HTTP {got.http_status}); freeze keeps the gap", file=sys.stderr)
        return 3
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = F.save_gdelt_cache(REPO, a.as_of, url, got.body, now)
    if out is None:
        print("gdelt_prefetch: HTTP 200 with an empty result set; nothing cached", file=sys.stderr)
        return 3
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
