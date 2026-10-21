"""H-AUC (pre-registered 21 Oct 2026): Treasury note/bond auction bid-to-cover vs subsequent par-yield changes.

Source: US Treasury FiscalData `auctions_query` (public domain; contract `fiscaldata`). Fetched once, auction dates
2008-01-01..2023-12-31 only (2024+ never requested), raw JSON pages + sha256 kept in /workspace/data-cache/fiscaldata.
Event: auction results (~13:00 ET on the auction date). Weak = bid-to-cover below the mean of the previous 8 auctions of
the same original term (strictly earlier dates). Outcome: par yield of the matching tenor 5 Treasury business days after
the auction date minus the auction-date close (end-of-day curve, published after the 13:00 ET results -> no look-ahead
in the signal; the close already includes the immediate reaction, so this tests DRIFT after the result)."""
import hashlib, json, time, urllib.request
from collections import defaultdict
from pathlib import Path
from statistics import fmean

ROOT = Path("/workspace/data-cache/fiscaldata/auctions/2026-10-21")
URL = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
       "?fields=auction_date,security_type,security_term,original_security_term,bid_to_cover_ratio,high_yield,reopening,"
       "inflation_index_security,floating_rate,cusip&filter=auction_date:gte:2008-01-01,auction_date:lte:2023-12-31,"
       "security_type:in:(Note,Bond)&sort=auction_date&page%5Bsize%5D=1000&page%5Bnumber%5D={p}")
TENOR = {"2-Year": "2Yr", "3-Year": "3Yr", "5-Year": "5Yr", "7-Year": "7Yr", "10-Year": "10Yr", "20-Year": "20Yr", "30-Year": "30Yr"}


def fetch():
    ROOT.mkdir(parents=True, exist_ok=True)
    rows, p, sums = [], 1, []
    while True:
        f = ROOT / f"page_{p:03d}.json"
        if not f.exists():
            req = urllib.request.Request(URL.format(p=p), headers={"User-Agent": "invest-agent research (public data)"})
            f.write_bytes(urllib.request.urlopen(req, timeout=60).read()); time.sleep(1.0)
        b = f.read_bytes(); sums.append(f"{hashlib.sha256(b).hexdigest()}  {f.name}")
        d = json.loads(b)
        rows += d["data"]
        if p >= int(d["meta"]["total-pages"]):
            break
        p += 1
    (ROOT / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    return rows


def events(rows):
    ok = [r for r in rows if r["inflation_index_security"] != "Yes" and r["floating_rate"] != "Yes"
          and r["original_security_term"] in TENOR and r["bid_to_cover_ratio"] not in (None, "null", "")]
    ok.sort(key=lambda r: r["auction_date"])
    hist, out = defaultdict(list), []
    for r in ok:
        t = r["original_security_term"]
        prev = [b for d, b in hist[t] if d < r["auction_date"]][-8:]
        btc = float(r["bid_to_cover_ratio"])
        if len(prev) == 8:
            out.append({"date": r["auction_date"], "term": t, "tenor": TENOR[t], "btc": btc, "weak": btc < fmean(prev), "reopening": r["reopening"]})
        hist[t].append((r["auction_date"], btc))
    return out


def outcome(ev, curve, h=5):
    s = curve[ev["tenor"]]
    ds = sorted(s)
    if ev["date"] not in s:
        return None
    i = ds.index(ev["date"])
    if i + h >= len(ds) or ds[i + h] > "2023-12-31":
        return None
    return s[ds[i + h]] - s[ev["date"]]


def cluster_diff(evs, key="month"):
    """OLS dy = a + b*weak with month-clustered SE -> (b, t)."""
    x = [1.0 if e["weak"] else 0.0 for e in evs]; y = [e["dy"] for e in evs]
    n = len(x); mx, my = fmean(x), fmean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    g = defaultdict(float)
    for e, xi, yi in zip(evs, x, y):
        g[e["date"][:7]] += (xi - mx) * (yi - a0 - b * xi)
    G = len(g)
    v = sum(v * v for v in g.values()) / sxx ** 2 * G / (G - 1)
    return b, b / v ** 0.5, G
