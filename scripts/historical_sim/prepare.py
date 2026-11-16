"""Build the local corpus from files already allowed by the repo contracts.

GDELT is read from a local zip only (the 1979 sample). This module does not probe
GDELT URLs. Treasury, BLS CPI-U NSA and ECB EURUSD are fetched when the network
works; a failure leaves that channel empty and is recorded. Nothing is invented.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from agent.adapters import bls as bls_adapter
from agent.adapters import ecb_fx, treasury
from agent.common.config import GENERIC_USER_AGENT

from .clock import CACHE
from .gdelt_parse import aggregate_zip, write_agg

BLOCKED_HOSTS = frozenset({
    "fred.stlouisfed.org", "www.stlouisfed.org",
    "finance.yahoo.com", "query1.finance.yahoo.com", "query2.finance.yahoo.com",
    "stooq.com", "api.tiingo.com", "www.tiingo.com",
})
ALLOWED_HOSTS = frozenset({
    "jkpfactors-data.s3.amazonaws.com",
    "api.bls.gov",
    "home.treasury.gov",
    "www.ecb.europa.eu",
})

JKP_URL = "https://jkpfactors-data.s3.amazonaws.com/public/%5Busa%5D_%5Bmkt%5D_%5Bmonthly%5D_%5Bvw_cap%5D.zip"
ECB_HIST = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml"


class RefusedSource(RuntimeError):
    pass


def fetch_url(url: str, timeout: float = 60.0) -> bytes:
    host = urllib.request.urlparse(url).hostname or ""
    if host in BLOCKED_HOSTS or host not in ALLOWED_HOSTS:
        raise RefusedSource(f"refused host {host}")
    req = urllib.request.Request(url, headers={"User-Agent": GENERIC_USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _write_points(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf-8")


def ensure_jkp(cache: Path) -> str:
    dest = cache / "raw" / "jkp" / "usa_mkt_monthly_vw_cap.zip"
    if dest.exists() and dest.stat().st_size > 1000:
        return "jkp_present"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(fetch_url(JKP_URL, timeout=60))
    return "jkp_downloaded"


def parse_gdelt_sample(cache: Path) -> dict:
    """Earliest window already on disk: data-cache/.../1979.zip. No network."""
    src = cache / "raw" / "gdelt" / "1979.zip"
    dest = cache / "agg" / "gdelt_1979.jsonl"
    if dest.exists() and dest.stat().st_size > 0:
        summary_path = dest.with_suffix(".summary.json")
        if summary_path.exists():
            return json.loads(summary_path.read_text(encoding="utf-8"))
    if not src.exists():
        return {"file": None, "kept": 0, "note": "1979.zip not on disk; news channel left empty"}
    rows, summary = aggregate_zip(src)
    write_agg(rows, summary, dest)
    return summary


def fetch_cpi(cache: Path) -> dict:
    """BLS CPI-U NSA (unrevised). Publication = first day of month+2 (repo assumption)."""
    dest = cache / "agg" / "cpi_nsa.json"
    if dest.exists() and dest.stat().st_size > 10:
        rows = json.loads(dest.read_text(encoding="utf-8"))
        return {"ok": True, "n": len(rows), "cached": True, "first": rows[0]["obs"], "last": rows[-1]["obs"]}
    chunks = []
    windows = [(1970, 1979), (1980, 1989), (1990, 1999), (2000, 2009), (2010, 2019), (2020, 2026)]
    for a, b in windows:
        payload = bls_adapter.payload(["CUUR0000SA0"], a, b)
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            bls_adapter.API, data=body,
            headers={"User-Agent": GENERIC_USER_AGENT, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                raw = resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            return {"ok": False, "error": str(e), "windows_done": len(chunks)}
        bls_adapter.check(raw)
        chunks.append(json.loads(raw))
    rows = []
    for blob in chunks:
        for series in blob.get("Results", {}).get("series", []):
            if series.get("seriesID") != "CUUR0000SA0":
                continue
            for d in series.get("data", []):
                per = d.get("period") or ""
                if not (per.startswith("M") and per != "M13"):
                    continue
                month = f"{d['year']}-{per[1:]}"
                try:
                    val = float(d["value"])
                except (TypeError, ValueError):
                    continue
                pub = bls_adapter.assumed_available("BLS:CUUR0000SA0", month)
                rows.append({"obs": f"{month}-01", "value": val, "pub": pub.replace("+00:00", "Z")})
    rows.sort(key=lambda r: r["obs"])
    _write_points(cache / "agg" / "cpi_nsa.json", rows)
    return {"ok": True, "n": len(rows), "pit": "first day of month+2 UTC; CUUR0000SA0 unrevised NSA",
            "first": rows[0]["obs"] if rows else None, "last": rows[-1]["obs"] if rows else None}


def fetch_treasury(cache: Path) -> dict:
    rows = []
    empty = []
    errors = []
    for year in range(1990, 2027):
        try:
            raw = fetch_url(treasury.url(year), timeout=30)
        except (urllib.error.URLError, TimeoutError, OSError, RefusedSource) as e:
            errors.append(f"{year}:{e}")
            continue
        if not raw.strip():
            empty.append(year)
            continue
        try:
            obs = treasury.parse(raw)
        except Exception as e:  # adapter raises AdapterError; keep the year gap rather than invent
            errors.append(f"{year}:{type(e).__name__}")
            continue
        for o in obs:
            if o.series_id == "UST:PAR:10Yr" and o.value is not None:
                rows.append({"obs": o.observation_time[:10], "value": o.value,
                             "pub": o.publication_time.replace("+00:00", "Z") if o.publication_time.endswith("+00:00")
                             else o.publication_time})
    rows.sort(key=lambda r: r["obs"])
    if rows:
        _write_points(cache / "agg" / "ust_10y.json", rows)
    return {"ok": bool(rows), "n": len(rows), "empty_years": empty, "errors": errors[:5],
            "first": rows[0]["obs"] if rows else None, "last": rows[-1]["obs"] if rows else None,
            "note": "Treasury daily par-yield CSV is empty before 1990 (verified 1980 and earlier return 0 bytes). Not filled from FRED."}


def fetch_ecb(cache: Path, force: bool = False) -> dict:
    """force (D-148 live refresh): re-download the full ECB history; a failed fetch keeps the previous file."""
    dest = cache / "agg" / "eurusd.json"
    if not force and dest.exists() and dest.stat().st_size > 10:
        rows = json.loads(dest.read_text(encoding="utf-8"))
        return {"ok": True, "n": len(rows), "cached": True, "first": rows[0]["obs"], "last": rows[-1]["obs"]}
    try:
        raw = fetch_url(ECB_HIST, timeout=90)
    except (urllib.error.URLError, TimeoutError, OSError, RefusedSource) as e:
        return {"ok": False, "error": str(e)}
    obs = ecb_fx.parse(raw)
    rows = [{"obs": o.observation_time[:10], "value": o.value, "pub": o.publication_time} for o in obs
            if o.series_id == "FX:EURUSD" and o.value is not None]
    rows.sort(key=lambda r: r["obs"])
    if rows:
        _write_points(cache / "agg" / "eurusd.json", rows)
    return {"ok": bool(rows), "n": len(rows), "first": rows[0]["obs"] if rows else None,
            "last": rows[-1]["obs"] if rows else None}


def ensure_pit_ext(cache: Path, max_age_hours: float = 20.0) -> dict:
    """D-141 extra PIT channels (curve, FX crosses, EFFR/target, CFTC TFF). Rebuilt at most once per ~day."""
    dest = cache / "agg" / "pit_ext.json"
    if dest.exists() and (datetime.now(timezone.utc).timestamp() - dest.stat().st_mtime) < max_age_hours * 3600:
        return {"ok": True, "cached": True, "file": str(dest)}
    try:
        from .prepare_pit import build
        rep = build(cache)
    except Exception as e:  # a failure keeps the previous file (if any) and is reported
        return {"ok": False, "error": f"{type(e).__name__}: {e}"[:300]}
    return {"ok": True, "report": {k: v.get("ok") for k, v in rep["report"].items() if isinstance(v, dict)}}


def prepare(cache: Path | None = None) -> dict:
    cache = Path(cache or CACHE)
    cache.mkdir(parents=True, exist_ok=True)
    report = {
        "prepared_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "jkp": ensure_jkp(cache),
        "gdelt_1979": parse_gdelt_sample(cache),
    }
    try:
        report["cpi"] = fetch_cpi(cache)
    except Exception as e:
        report["cpi"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    try:
        report["treasury"] = fetch_treasury(cache)
    except Exception as e:
        report["treasury"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    try:
        report["ecb"] = fetch_ecb(cache)
    except Exception as e:
        report["ecb"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    report["pit_ext"] = ensure_pit_ext(cache)
    (cache / "agg" / "prepare_report.json").write_text(json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8")
    return report
