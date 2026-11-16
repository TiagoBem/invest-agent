"""IEX HIST adapter (free, no sign-up): daily bars built from IEX Exchange trade reports in the TOPS pcap files.

Licence (IEX Historical Data Terms of Use, https://www.iex.io/legal/hist-data-terms, read 2026-10-21):
the only obligations are attribution when distributing ("Data provided for free by IEX. By accessing or using IEX
Historical Data, you agree to the IEX Historical Data Terms of Use."), lawful use, and acceptance that the data are
"as is" and reflect IEX trading only ("a reference point only, rather than as a basis for making trading decisions").
No storage, derived-data, backtest or AI restriction. Verdict: PERMITTED for private research (D-095).

What a bar is: IEX venue trades only (about 2-3 % of US volume), regular session 09:30-16:00 America/New_York,
excluding extended-hours (0x20) and odd-lot (0x40) sale conditions. `close` = last such IEX trade, NOT the official
consolidated close (closing auctions run on the listing exchange). Measured gap vs official close: see
reports/iex_hist_validation_*.json. Use for monthly/weekly returns of liquid names; flag illiquid names via `trades`.

Files are huge (0.4-16 GB per day), so raw pcaps are streamed and discarded; only per-day bar CSVs (~200 KB gz) are
kept in /workspace/data-cache/iex/daily/ (outside git) with a manifest line per day (source URL, size, generation)."""
from __future__ import annotations

import csv, gzip, hashlib, io, json, os, shutil, subprocess, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

INDEX_URL = "https://iextrading.com/api/1.0/hist"
CACHE = Path(os.environ.get("IEX_CACHE", "/workspace/data-cache/iex"))
PUBLISH_NOTE = "T+1 upload, seen 04:50-09:48 Lisbon; re-run before the DAC"
SRC_C = Path(__file__).resolve().parent / "native" / "iex_tops_daily.c"
LICENCE = {"source": "IEX HIST", "terms_url": "https://www.iex.io/legal/hist-data-terms", "storage": True,
           "derived": True, "ai_use": True, "redistribution": "attribution required", "decision": "D-095"}
NY = ZoneInfo("America/New_York")


def _binary() -> Path:
    out = CACHE / "bin" / "iex_tops_daily"
    if not out.exists() or out.stat().st_mtime < SRC_C.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["gcc", "-O2", "-o", str(out), str(SRC_C)], check=True)
    return out


def _gunzip() -> str:
    """ISA-L igzip (python-isal, ~2.7x faster than gzip on these files) when available, else gzip."""
    import sys
    try:
        import isal  # noqa: F401
        return f"{sys.executable} -m isal.igzip -d -c"
    except ImportError:
        return "gzip -dc"


def index(refresh: bool = False) -> dict:
    p = CACHE / "hist_index.json"
    if refresh or not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(INDEX_URL, headers={"User-Agent": "invest-agent research"})
        with urllib.request.urlopen(req, timeout=60) as r:
            p.write_bytes(r.read())
    return json.loads(p.read_text())


def tops_entry(d: str, idx: dict | None = None) -> dict | None:
    idx = idx or index()
    tops = [e for e in idx.get(d.replace("-", ""), []) if e.get("feed") == "TOPS"]
    # some days carry a stub (e.g. 243-byte TOPS1.5 next to the real TOPS1.6): take the largest file
    return max(tops, key=lambda e: int(e.get("size") or 0)) if tops else None


def session_bounds_ns(d: str) -> tuple[int, int]:
    y, m, dd = map(int, d.split("-"))
    o = datetime(y, m, dd, 9, 30, tzinfo=NY).timestamp()
    c = datetime(y, m, dd, 16, 0, tzinfo=NY).timestamp()
    return int(o * 1e9), int(c * 1e9)


def bar_path(d: str) -> Path:
    return CACHE / "daily" / f"{d}.csv.gz"


def build_day(d: str, idx: dict | None = None) -> Path:
    """Stream the day's TOPS file through the C parser; write bars + manifest line. Idempotent."""
    out = bar_path(d)
    if out.exists():
        return out
    e = tops_entry(d, idx)
    if not e:
        raise FileNotFoundError(f"no IEX HIST TOPS file for {d}")
    out.parent.mkdir(parents=True, exist_ok=True)
    t0, t1 = session_bounds_ns(d)
    tmp = out.with_suffix(".tmp")
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cmd = f"curl -sf --retry 3 '{e['link']}' | {_gunzip()} | {_binary()} {t0} {t1}"
    res = subprocess.run(["bash", "-o", "pipefail", "-c", cmd], capture_output=True, timeout=7200)
    if res.returncode != 0 or res.stdout.count(b"\n") < 50:
        raise RuntimeError(f"IEX build failed for {d}: rc={res.returncode} {res.stderr[-400:]!r}")
    with gzip.open(tmp, "wb") as f:
        f.write(res.stdout)
    tmp.replace(out)
    rec = {"date": d, "url": e["link"], "feed": e["feed"], "version": e["version"], "protocol": e["protocol"],
           "source_bytes": int(e["size"]), "bars": res.stdout.count(b"\n") - 1,
           "output_sha256": hashlib.sha256(res.stdout).hexdigest(), "started_utc": started,
           "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "licence": LICENCE}
    with open(CACHE / "manifest.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    return out


def load_day(d: str) -> dict[str, dict]:
    p = bar_path(d)
    if not p.exists():
        return {}
    out = {}
    with gzip.open(p, "rt") as f:
        for r in csv.DictReader(f):
            if r["close"]:
                out[r["symbol"]] = {"open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]),
                                    "close": float(r["close"]), "volume": float(r["volume"]), "trades": int(r["trades"]),
                                    "vwap": float(r["vwap"]), "official_close": float(r["official_close"]) if r["official_close"] else None}
    return out


def available_days(idx: dict | None = None, min_bytes: int = 50_000_000) -> list[str]:
    """Weekdays with a real TOPS file (the index also lists weekend/test stubs of a few bytes)."""
    idx = idx or index()
    out = []
    for k, v in idx.items():
        d = date(int(k[:4]), int(k[4:6]), int(k[6:]))
        if d.weekday() < 5 and any(e.get("feed") == "TOPS" and int(e.get("size") or 0) >= min_bytes for e in v):
            out.append(d.isoformat())
    return sorted(out)


def month_end_days(idx: dict | None = None) -> list[str]:
    days = available_days(idx)
    last = {}
    for d in days:
        last[d[:7]] = d
    return [last[m] for m in sorted(last)]


def cached_days() -> list[str]:
    p = CACHE / "daily"
    return sorted(x.name[:10] for x in p.glob("*.csv.gz")) if p.exists() else []


def last_completed_session(day: str) -> str:
    """Last weekday before `day`. The 07:30 Lisbon run is before that day's US close, so today's pcap is not due."""
    y, m, d = map(int, day.split("-"))
    cur = date(y, m, d) - timedelta(days=1)
    while cur.weekday() >= 5:
        cur -= timedelta(days=1)
    return cur.isoformat()


def forward_gap(through: str, have: list[str] | None = None, *, max_new: int = 6) -> list[str]:
    """Weekdays after the last cached session, up to `through`, at most `max_new`.

    An empty cache returns nothing. The morning run must not start a multi-year download.
    """
    have = list(have if have is not None else cached_days())
    if not have:
        return []
    last = have[-1]
    end = last_completed_session(through)
    if end <= last:
        return []
    y, m, d = map(int, last.split("-"))
    cur = date(y, m, d) + timedelta(days=1)
    stop = date.fromisoformat(end)
    out = []
    while cur <= stop and len(out) < max_new:
        if cur.weekday() < 5:
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def ensure_day(d: str, *, fetch: bool = False) -> dict:
    """Ensure one session's bars are in the cache.

    Does not start a download unless `fetch` is true *and* the day is already in the IEX HIST
    index (T+1 upload). Used by settlement so a thesis can resolve once the pcap is published
    without waiting for the next 07:30 forward-fill (D-163).
    """
    if bar_path(d).exists():
        return {"status": "cached", "day": d}
    if not fetch:
        return {"status": "missing", "day": d}
    try:
        idx = index(refresh=True)
    except Exception as exc:
        return {"status": "error", "day": d, "error": f"{type(exc).__name__}: {exc}"[:200]}
    if d not in set(available_days(idx)):
        return {"status": "pending", "day": d, "note": PUBLISH_NOTE}
    try:
        build_day(d, idx)
        return {"status": "built", "day": d}
    except Exception as exc:
        return {"status": "error", "day": d, "error": f"{type(exc).__name__}: {exc}"[:200]}


def ensure_recent(through: str, *, fetch: bool = False, max_new: int = 6) -> dict:
    """Build missing IEX HIST daily bars after the last cached session.

    `fetch=False` only reports the gap. The pcap is streamed and not stored (D-095).
    Alpaca bars are not involved (D-102).
    """
    missing = forward_gap(through, max_new=max_new)
    doc = {"through": last_completed_session(through), "missing": missing, "built": [], "errors": [], "pending": [],
           "cached_last": (cached_days() or [None])[-1]}
    if not missing:
        if not cached_days():
            doc["errors"].append("no IEX HIST cache; the morning run does not start a history download")
        return doc
    if not fetch:
        return doc
    try:
        idx = index(refresh=True)
    except Exception as exc:
        doc["errors"].append(f"index: {type(exc).__name__}: {exc}"[:200])
        return doc
    published = set(available_days(idx))
    for day in missing:
        if day not in published:
            # D-149: IEX uploads a session's TOPS pcap on T+1 at a variable hour (observed 04:50-09:48 Lisbon), so the
            # newest session missing at the 07:30 run is a publication lag, not a failure. Older days still count as errors.
            if day == doc["through"]:
                doc["pending"].append(f"{day}: not in the IEX HIST index yet ({PUBLISH_NOTE})")
            else:
                doc["errors"].append(f"{day}: not in the IEX HIST index yet")
            continue
        try:
            build_day(day, idx)
            doc["built"].append(day)
        except Exception as exc:
            doc["errors"].append(f"{day}: {type(exc).__name__}: {exc}"[:200])
    doc["cached_last"] = (cached_days() or [None])[-1]
    return doc
