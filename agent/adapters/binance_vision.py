"""Binance Vision (data.binance.vision) daily spot klines — crypto prices for research/backtests (D-095).

Licence: Binance Vision Dataset Terms v1.0 (last updated 26 Aug 2026, github.com/binance/binance-public-data
TERMS_AND_CONDITIONS.md): CC BY-NC-SA 4.0; §4.1 permits "algorithmic historical backtesting for purely personal
non-production research"; §4.2 forbids "live proprietary trading execution, automated commercial order generation,
or signal distribution to third parties for ... compensation". So: research, backtests and the PAPER portfolio only.
Using these data to drive Tiago's real-money crypto trades is NOT cleared (would need Binance's written view).
Attribution: "Source: Binance Vision (data.binance.vision), CC BY-NC-SA 4.0". Single venue (USDT quotes).

Files are verified against Binance's published .CHECKSUM (sha256) and cached in /workspace/data-cache/binance."""
from __future__ import annotations

import csv, hashlib, io, json, os, urllib.request, zipfile
from datetime import date, datetime, timezone
from pathlib import Path

BASE = "https://data.binance.vision/data/spot"
CACHE = Path(os.environ.get("BINANCE_CACHE", "/workspace/data-cache/binance"))
LICENCE = {"source": "Binance Vision", "licence": "CC BY-NC-SA 4.0 + Vision Dataset Terms v1.0 (2026-08-26)",
           "storage": True, "derived": True, "backtest": True, "ai_use": "not restricted (research purposes)",
           "live_trading": False, "decision": "D-095"}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "invest-agent research"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _fetch_verified(rel):
    p = CACHE / rel
    if p.exists():
        return p.read_bytes()
    body = _get(f"{BASE}/{rel}")
    want = _get(f"{BASE}/{rel}.CHECKSUM").decode().split()[0]
    got = hashlib.sha256(body).hexdigest()
    if got != want:
        raise ValueError(f"checksum mismatch for {rel}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(body)
    with open(CACHE / "manifest.jsonl", "a") as f:
        f.write(json.dumps({"file": rel, "sha256": got, "bytes": len(body), "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "licence": LICENCE["licence"]}) + "\n")
    return body


def _rows(body):
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        for n in z.namelist():
            for r in csv.reader(io.TextIOWrapper(z.open(n), encoding="utf-8")):
                if not r or not r[0].isdigit():
                    continue
                ts = int(r[0])
                ts = ts / 1e6 if ts > 1e14 else ts / 1e3          # ms until 2024, us from 2025
                yield {"date": datetime.fromtimestamp(ts, timezone.utc).date().isoformat(), "open": float(r[1]), "high": float(r[2]),
                       "low": float(r[3]), "close": float(r[4]), "volume": float(r[5]), "quote_volume": float(r[7]), "trades": int(r[8])}


def daily(symbol="BTCUSDT", start="2017-08", end=None):
    """Daily UTC bars (close = 23:59:59.999 UTC). Monthly archives for complete months, daily files for the current one."""
    end = end or date.today().isoformat()[:7]
    out = {}
    y, m = int(start[:4]), int(start[5:7])
    cur = date.today().isoformat()[:7]
    while f"{y}-{m:02d}" <= end:
        tag = f"{y}-{m:02d}"
        if tag < cur:
            try:
                for r in _rows(_fetch_verified(f"monthly/klines/{symbol}/1d/{symbol}-1d-{tag}.zip")):
                    out[r["date"]] = r
            except Exception:
                pass
        else:
            for dd in range(1, 32):
                ds = f"{tag}-{dd:02d}"
                if ds >= date.today().isoformat():
                    break
                try:
                    for r in _rows(_fetch_verified(f"daily/klines/{symbol}/1d/{symbol}-1d-{ds}.zip")):
                        out[r["date"]] = r
                except Exception:
                    continue
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return [out[d] for d in sorted(out)]
