"""Federal Reserve Bank of New York Markets Data API: administered reference rates (D-118).

Series: SOFR, EFFR, OBFR, TGCR, BGCR (rate, 1st/25th/75th/99th volume-weighted percentiles, volume; EFFR also carries
the FOMC target range) and SOFRAI (30/90/180-day SOFR averages and the SOFR Index). Public, keyless JSON endpoints;
no secrets. One request per run (`/api/rates/all/search.json` over a date window), cached per day with a sha256
manifest, the same pattern as `fed_ddp.py`.

Licence: newyorkfed.org Terms of Use, "Reference Rates" section: use and distribution are permitted, provided the
prescribed notice and disclaimer accompany the presentation (`NOTICE` below), no endorsement is implied, and modified
or derived values are labelled as such and not attributed to the New York Fed. The terms do not address AI use;
Tiago authorised AI use in invest-agent on 28 Oct 2026 (D-118).

What this is NOT: the API publishes realised overnight rates, not futures or options, so nothing here is a policy
probability. FedWatch-style odds are not derived from it."""
from __future__ import annotations

import hashlib, json, os, urllib.request
from datetime import date, datetime, time as dtime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = "https://markets.newyorkfed.org"
URL = BASE + "/api/rates/all/search.json?startDate={start}&endDate={end}"
CACHE = Path(os.environ.get("NYFED_CACHE", "/workspace/data-cache/nyfed"))
NY = ZoneInfo("America/New_York")
TYPES = ("SOFR", "EFFR", "OBFR", "TGCR", "BGCR", "SOFRAI")
TERMS_URL = "https://www.newyorkfed.org/privacy/termsofuse"
NOTICE = ("The SOFR, EFFR, OBFR, TGCR, BGCR and SOFR Averages and Index data are subject to the Terms of Use posted at "
          "newyorkfed.org. The New York Fed is not responsible for publication of these data by invest-agent, does not "
          "sanction or endorse any particular republication, and has no liability for your use. invest-agent is not "
          "affiliated with the New York Fed. Derived values (spreads, changes, forwards) are invest-agent calculations, "
          "not New York Fed content.")
LICENCE = {"source": "Federal Reserve Bank of New York Markets Data API", "terms_url": TERMS_URL, "storage": True,
           "derived": "allowed, labelled as derived", "ai_use": True, "redistribution": "with the reference-rate notice",
           "decision": "D-118"}
FIELDS = {"percentRate": "rate", "percentPercentile1": "p1", "percentPercentile25": "p25", "percentPercentile75": "p75",
          "percentPercentile99": "p99", "volumeInBillions": "volume_bn", "targetRateFrom": "target_from",
          "targetRateTo": "target_to", "average30day": "avg30", "average90day": "avg90", "average180day": "avg180",
          "index": "index"}


def _get(url: str, timeout: float = 60.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "invest-agent research (public reference rates)",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(10_000_000)


def fetch(days: int = 120, *, today: date | None = None, refresh: bool = False, get=_get,
          cache: Path | None = None) -> Path:
    """Fetch the last `days` calendar days of all reference rates. Cached as rates_all_<today>.json."""
    root = Path(cache) if cache is not None else CACHE
    today = today or datetime.now(NY).date()
    p = root / f"rates_all_{today.isoformat()}.json"
    if p.exists() and not refresh:
        return p
    url = URL.format(start=(today - timedelta(days=days)).isoformat(), end=today.isoformat())
    body = get(url)
    j = json.loads(body)
    if not isinstance(j.get("refRates"), list):
        raise ValueError("nyfed: response has no refRates list")
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".{p.name}.tmp"
    tmp.write_bytes(body)
    os.replace(tmp, p)
    with open(root / "manifest.jsonl", "a") as f:
        f.write(json.dumps({"file": p.name, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                            "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "url": url,
                            "licence": "D-118"}) + "\n")
    return p


def latest_cached(cache: Path | None = None) -> Path | None:
    root = Path(cache) if cache is not None else CACHE
    files = sorted(root.glob("rates_all_????-??-??.json")) if root.exists() else []
    return files[-1] if files else None


def _next_weekday(d: date) -> date:
    n = d + timedelta(days=1)
    while n.weekday() >= 5:
        n += timedelta(days=1)
    return n


def available_at(rate_type: str, effective: str) -> str:
    """Conservative publication time. Overnight rates for business day D are published the next business day
    (SOFR/TGCR/BGCR ~08:00 ET, EFFR/OBFR ~09:00 ET): next weekday 09:30 New York. SOFR Averages/Index dated D are
    published on D ~08:00 ET: D 08:30 New York. US holidays are not modelled; the record cannot be seen before it is
    fetched, so this matters only for replays with an earlier cutoff."""
    d = date.fromisoformat(effective)
    if rate_type == "SOFRAI":
        return datetime.combine(d, dtime(8, 30), NY).isoformat()
    return datetime.combine(_next_weekday(d), dtime(9, 30), NY).isoformat()


def parse(body: bytes | str) -> dict[str, list[dict]]:
    """-> {TYPE: [ {date, available_at, rate, p1, p25, p75, p99, volume_bn, target_from, target_to, avg30, ..., revised}
    sorted by date]}. Unknown types are dropped; non-numeric fields are skipped."""
    j = json.loads(body)
    out: dict[str, dict[str, dict]] = {}
    for r in j.get("refRates") or []:
        t = str(r.get("type") or "").upper()
        d = r.get("effectiveDate")
        if t not in TYPES or not d:
            continue
        row = {"date": d, "available_at": available_at(t, d), "revised": bool(str(r.get("revisionIndicator") or "").strip())}
        for k, name in FIELDS.items():
            v = r.get(k)
            if v in (None, ""):
                continue
            try:
                row[name] = float(v)
            except (TypeError, ValueError):
                continue
        out.setdefault(t, {})[d] = row
    return {t: [rows[d] for d in sorted(rows)] for t, rows in out.items()}
