"""SEC Fails-to-Deliver data as a FREE, public-domain source of official previous-day closing prices (D-095).

Source: https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data (half-month zip files, 2004-2026).
SEC: "Information presented on sec.gov is considered public information and may be copied or further distributed
by users of the web site without the SEC's permission." The page itself: "The price field includes the closing price
of the security on the previous day as long as the price is available and is greater than one penny ... we cannot
guarantee that this price matches closing prices available from other sources."

Coverage is SPARSE: a security appears only on settlement dates with a non-zero aggregate fail balance (all balances
from 2008-09-16; >= 10,000 shares before). Each row gives (settlement date D, CUSIP, symbol, name, close of the
trading day before D). Uses here: (1) independent validation of IEX-derived closes, (2) point-in-time
CUSIP <-> ticker mapping, (3) sparse official closes for names IEX misses. Raw files stay in
/workspace/data-cache/sec/ftd (outside git)."""
from __future__ import annotations

import io, zipfile
from collections import defaultdict
from pathlib import Path

CACHE = Path("/workspace/data-cache/sec/ftd")
LICENCE = {"source": "SEC fails-to-deliver", "terms_url": "https://www.sec.gov/privacy", "storage": True,
           "derived": True, "ai_use": True, "redistribution": True, "decision": "D-095"}


def files(cache=CACHE):
    return sorted(cache.glob("cnsfails*.zip"))


def rows(path):
    """Yield dicts: settle (YYYY-MM-DD), cusip, symbol, fails (int), name, prev_close (float|None)."""
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            with z.open(n) as f:
                for i, line in enumerate(io.TextIOWrapper(f, encoding="latin-1")):
                    p = line.rstrip("\r\n").split("|")
                    if i == 0 or len(p) < 6 or not p[0].isdigit():
                        continue
                    try:
                        px = float(p[5]) if p[5] not in (".", "") else None
                    except ValueError:
                        px = None
                    try:
                        q = int(p[3])
                    except ValueError:
                        q = None
                    yield {"settle": f"{p[0][:4]}-{p[0][4:6]}-{p[0][6:8]}", "cusip": p[1], "symbol": p[2].strip().upper(),
                           "fails": q, "name": p[4].strip(), "prev_close": px}


def closes_for_months(months: set[str], cache=CACHE):
    """-> {settle_date: {symbol: prev_close}} for settlement dates in the given YYYY-MM months (and the month after,
    since the close of a month's last trading day appears on the next settlement date)."""
    want = set(months)
    for m in list(months):
        y, mm = int(m[:4]), int(m[5:7])
        want.add(f"{y + (mm == 12)}-{mm % 12 + 1:02d}")
    out = defaultdict(dict)
    for p in files(cache):
        tag = p.stem.replace("cnsfails", "")[:6]
        if len(tag) == 6 and tag.isdigit() and f"{tag[:4]}-{tag[4:]}" not in want:
            continue
        for r in rows(p):
            if r["settle"][:7] in want and r["prev_close"]:
                out[r["settle"]][r["symbol"]] = r["prev_close"]
    return out
