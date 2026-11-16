"""D-153 PIT channels for the hist-sim corpus and the live packet (git-ignored cache, derived values only).

Three licence-checked free sources, each written to `<cache>/agg/` with a sha256 of the raw input:

  cle_nowcast.json  Federal Reserve Bank of Cleveland, Inflation Nowcasting (`nowcast_month.json`, the chart feed of
                    https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting). One row per target month
                    (2013-07 onward): the dated daily nowcast vintages of CPI and core CPI m/m (SA, %), and the
                    actual print with its release date (the vintage file marks it on the release day). Terms
                    (clevelandfed.org/privacy, "Use of the Bank's Content", read 9 Nov 2026): reproduction allowed for
                    noncommercial, personal or educational purposes with credit to the Federal Reserve Bank of
                    Cleveland. Citation: Inflation Nowcasting, FRB Cleveland, doi:10.26509/frbc-inflationnowcast.
                    PIT: a vintage dated d is used only for made-days > d's publication (we use dates strictly before
                    the made-day + 0 lag; nowcasts are published ~10:00 ET on d). ASSUMPTION (unverified): the
                    "Actual" point is the first print as shown on its release day, not a later revision.
  gdpnow.json       Federal Reserve Bank of Atlanta, GDPNow (`GDPTrackingModelDataAndForecasts.xlsx`): dated
                    vintages of the GDP nowcast (TrackingArchives, 2014-05 onward, plus the current-quarter
                    TrackingHistory row) and the TrackRecord table (advance estimate and release date). Terms
                    (atlantafed.org/terms-of-use, read 9 Nov 2026): reproduction of Bank-owned content allowed when not
                    for commercial gain, with attribution to the Federal Reserve Bank of Atlanta. "GDPNow is not an
                    official forecast of the Atlanta Fed."
  sec_insider.json  SEC EDGAR Insider Transactions Data Sets (Forms 3/4/5, public domain; local quarterly zips
                    fetched by scripts/fetch_sec_form345.py under SEC fair-access rules). Per FILING_DATE: number of
                    distinct issuers with an open-market purchase (Form 4, non-derivative, code P) and sale (code S).
                    PIT by filing date (EDGAR makes filings public on acceptance). The quarterly data sets lag by up
                    to one quarter, so the live value is flagged stale beyond its last filing date.

Not used (D-153 licence review): Cboe VIX family (Cboe terms forbid storage / derivative works without consent;
already BLOCKED in docs/FREE_PRICE_DATA.md), Kalshi (Developer Agreement s.3 limits API use to facilitating one's own
Kalshi trading and forbids caching; Data Terms forbid AI/ML use), FRED/ALFRED (terms forbid storage; ADR-0001; no
key), NY Fed Staff Nowcast (no stable machine-readable vintage file found on the page).

Usage: python3 -m scripts.historical_sim.prepare_d153 [--cache DIR] [--only cle,gdpnow,insider] [--max-age-hours H]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
CLE_URL = "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en"
GDPNOW_URL = ("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/gdpnow/"
              "GDPTrackingModelDataAndForecasts.xlsx")
FORM345_DIR = Path(os.environ.get("SEC_FORM345_DIR", "/workspace/data-cache/sec/form345"))
UA = "invest-agent personal research (read-only; non-commercial)"
LICENCE = {
    "frb_cleveland_nowcast": {"terms_url": "https://www.clevelandfed.org/privacy", "storage": "derived, personal",
                              "redistribution": False, "attribution": "Federal Reserve Bank of Cleveland, Inflation "
                              "Nowcasting, doi:10.26509/frbc-inflationnowcast", "decision": "D-153"},
    "frb_atlanta_gdpnow": {"terms_url": "https://www.atlantafed.org/terms-of-use", "storage": "derived, personal",
                           "redistribution": False, "attribution": "Federal Reserve Bank of Atlanta, GDPNow",
                           "decision": "D-153"},
    "sec_form345": {"terms_url": "https://www.sec.gov/privacy#dissemination", "storage": "public domain",
                    "redistribution": True, "attribution": "SEC EDGAR Insider Transactions Data Sets",
                    "decision": "D-153"},
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _get(url: str, timeout: float = 120.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(60_000_000)


def _write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def _fresh(path: Path, max_age_hours: float | None) -> bool:
    return max_age_hours is not None and path.exists() and (time.time() - path.stat().st_mtime) < max_age_hours * 3600


# ------------------------------------------------------------------ Cleveland Fed inflation nowcast
def _label_date(label: str, target: str) -> str | None:
    """'MM/DD' -> ISO date nearest the target month (vintages run from ~1 month before to ~1.5 months after)."""
    try:
        mm, dd = (int(x) for x in label.split("/"))
    except ValueError:
        return None
    ty, tm = (int(x) for x in target.split("-"))
    anchor = date(ty, tm, 15)
    best = None
    for y in (ty - 1, ty, ty + 1):
        try:
            d = date(y, mm, dd)
        except ValueError:
            continue
        if best is None or abs((d - anchor).days) < abs((best - anchor).days):
            best = d
    return best.isoformat() if best else None


def parse_cleveland(raw: bytes) -> list[dict]:
    doc = json.loads(raw)
    out = []
    for e in doc:
        sub = str(e.get("chart", {}).get("subcaption", ""))
        try:
            ty, tm = (int(x) for x in sub.split("-"))
        except ValueError:
            continue
        target = f"{ty:04d}-{tm:02d}"
        cats = [c for c in (e.get("categories") or [{}])[0].get("category", []) if not c.get("vline")]
        days = [_label_date(c.get("label", ""), target) for c in cats]
        ser = {s.get("seriesname"): s.get("data") or [] for s in e.get("dataset") or []}

        def vals(name):
            d = ser.get(name) or []
            return [(days[i], float(x["value"])) for i, x in enumerate(d[:len(days)])
                    if x.get("value") not in (None, "") and days[i]]
        cpi, core = vals("CPI Inflation"), vals("Core CPI Inflation")
        act, act_core = vals("Actual CPI Inflation"), vals("Actual Core CPI Inflation")
        row = {"target": target, "nowcast_cpi": cpi, "nowcast_core": core,
               "actual_cpi": act[0][1] if act else None, "actual_core": act_core[0][1] if act_core else None,
               "release": act[0][0] if act else None}
        out.append(row)
    out.sort(key=lambda r: r["target"])
    return out


def fetch_cleveland(cache: Path, *, fetch=_get, max_age_hours: float | None = None) -> dict:
    path = Path(cache) / "agg" / "cle_nowcast.json"
    if _fresh(path, max_age_hours):
        return {"ok": True, "cached": True}
    raw = fetch(CLE_URL)
    rows = parse_cleveland(raw)
    if not rows:
        return {"ok": False, "error": "no rows parsed"}
    _write(path, {"schema": "hist_sim_cle_nowcast/1", "source": "frb_cleveland_nowcast", "url": CLE_URL,
                  "retrieved_utc": _now(), "sha256_raw": hashlib.sha256(raw).hexdigest(),
                  "licence": LICENCE["frb_cleveland_nowcast"],
                  "pit_note": "vintage dated d usable for made-days > d; actual = value marked on the release day "
                              "(assumed first print)", "rows": rows})
    return {"ok": True, "n": len(rows), "first": rows[0]["target"], "last": rows[-1]["target"],
            "released": sum(1 for r in rows if r["release"])}


# ------------------------------------------------------------------ Atlanta Fed GDPNow
def parse_gdpnow(raw: bytes) -> dict:
    import openpyxl  # optional dependency, present on the box
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    vint = []
    ws = wb["TrackingArchives"]
    rows = ws.iter_rows(values_only=True)
    hdr = list(next(rows))
    gi = hdr.index("GDP Nowcast")
    for r in rows:
        if r and isinstance(r[0], datetime) and isinstance(r[1], datetime) and isinstance(r[gi], (int, float)):
            vint.append({"date": r[0].date().isoformat(), "quarter_end": r[1].date().isoformat(), "gdp": float(r[gi])})
    cur_q = None
    try:
        th = list(wb["TrackingHistory"].iter_rows(max_row=80, values_only=True))
        dates = th[0]
        for r in th:
            if r and isinstance(r[0], str) and r[0].startswith("Evolution of GDP nowcast"):
                cur_q = r[0].rsplit(" ", 1)[-1]
            if r and r[0] == "GDP":
                qe = _quarter_end(cur_q) if cur_q else None
                for d, v in zip(dates[2:], r[2:]):
                    if isinstance(d, datetime) and isinstance(v, (int, float)) and qe:
                        vint.append({"date": d.date().isoformat(), "quarter_end": qe, "gdp": float(v)})
                break
    except KeyError:
        pass
    rec = []
    for r in list(wb["TrackRecord"].iter_rows(values_only=True))[1:]:
        if r and isinstance(r[0], datetime) and isinstance(r[1], (int, float)):
            rec.append({"quarter_end": r[0].date().isoformat(), "last_nowcast": float(r[1]),
                        "advance": float(r[2]) if isinstance(r[2], (int, float)) else None,
                        "release": r[3].date().isoformat() if isinstance(r[3], datetime) else None})
    seen, uniq = set(), []
    for v in sorted(vint, key=lambda x: (x["date"], x["quarter_end"])):
        k = (v["date"], v["quarter_end"])
        if k not in seen:
            seen.add(k)
            uniq.append(v)
    return {"vintages": uniq, "track_record": sorted(rec, key=lambda x: x["quarter_end"]), "current_quarter": cur_q}


def _quarter_end(q: str) -> str | None:
    try:
        y, n = int(q[:4]), int(q[-1])
    except (ValueError, TypeError):
        return None
    m = 3 * n
    nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - timedelta(days=1)).isoformat()


def fetch_gdpnow(cache: Path, *, fetch=_get, max_age_hours: float | None = None) -> dict:
    path = Path(cache) / "agg" / "gdpnow.json"
    if _fresh(path, max_age_hours):
        return {"ok": True, "cached": True}
    raw = fetch(GDPNOW_URL)
    doc = parse_gdpnow(raw)
    if not doc["vintages"]:
        return {"ok": False, "error": "no vintages parsed"}
    _write(path, {"schema": "hist_sim_gdpnow/1", "source": "frb_atlanta_gdpnow", "url": GDPNOW_URL,
                  "retrieved_utc": _now(), "sha256_raw": hashlib.sha256(raw).hexdigest(),
                  "licence": LICENCE["frb_atlanta_gdpnow"],
                  "pit_note": "vintage dated d usable for made-days > d. Not an official Atlanta Fed forecast.", **doc})
    v = doc["vintages"]
    return {"ok": True, "n": len(v), "first": v[0]["date"], "last": v[-1]["date"],
            "current_quarter": doc["current_quarter"]}


# ------------------------------------------------------------------ SEC Form 4 insider breadth
def _sec_date(s: str) -> str | None:
    try:
        return datetime.strptime(s.strip(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return None


def _tsv(zf: zipfile.ZipFile, name: str):
    with zf.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t",
                                  quoting=csv.QUOTE_NONE)


def insider_quarter(path: Path) -> dict[str, dict]:
    """filing_date -> {buy: set(issuer), sell: set(issuer)} for one quarterly zip (Form 4, non-derivative)."""
    out: dict[str, dict] = {}
    with zipfile.ZipFile(path) as zf:
        sub = {}
        for r in _tsv(zf, "SUBMISSION.tsv"):
            if (r.get("DOCUMENT_TYPE") or "").strip() == "4":
                d = _sec_date(r.get("FILING_DATE") or "")
                if d:
                    sub[r["ACCESSION_NUMBER"]] = (d, (r.get("ISSUERCIK") or "").strip())
        for r in _tsv(zf, "NONDERIV_TRANS.tsv"):
            s = sub.get(r.get("ACCESSION_NUMBER"))
            code = (r.get("TRANS_CODE") or "").strip()
            if not s or code not in ("P", "S"):
                continue
            a = out.setdefault(s[0], {"buy": set(), "sell": set()})
            a["buy" if code == "P" else "sell"].add(s[1])
    return out


def build_insider(cache: Path, src: Path = FORM345_DIR, *, max_age_hours: float | None = None) -> dict:
    path = Path(cache) / "agg" / "sec_insider.json"
    zips = sorted(src.glob("*_form345.zip"))
    if not zips:
        return {"ok": False, "error": f"no quarterly zips in {src}"}
    newest = max(z.stat().st_mtime for z in zips)
    if path.exists() and path.stat().st_mtime > newest and _fresh(path, max_age_hours or 1e9):
        return {"ok": True, "cached": True}
    days: dict[str, dict] = {}
    files = {}
    for z in zips:
        for d, a in insider_quarter(z).items():
            t = days.setdefault(d, {"buy": set(), "sell": set()})
            t["buy"] |= a["buy"]
            t["sell"] |= a["sell"]
        files[z.name] = z.stat().st_size
    rows = [{"obs": d, "buy_issuers": len(v["buy"]), "sell_issuers": len(v["sell"])} for d, v in sorted(days.items())]
    _write(path, {"schema": "hist_sim_sec_insider/1", "source": "sec_form345", "built_utc": _now(),
                  "licence": LICENCE["sec_form345"], "files": files,
                  "pit_note": "by FILING_DATE (public on EDGAR acceptance); quarterly data sets lag up to a quarter",
                  "rows": rows})
    return {"ok": True, "n": len(rows), "first": rows[0]["obs"], "last": rows[-1]["obs"], "quarters": len(zips)}


def ensure_d153(cache: Path, max_age_hours: float = 6.0, only: tuple[str, ...] = ("cle", "gdpnow", "insider")) -> dict:
    """Best-effort refresh; a failure keeps the previous file and is reported."""
    rep = {}
    for name, fn in (("cle", lambda: fetch_cleveland(cache, max_age_hours=max_age_hours)),
                     ("gdpnow", lambda: fetch_gdpnow(cache, max_age_hours=max_age_hours)),
                     ("insider", lambda: build_insider(cache, max_age_hours=24.0 * 7))):
        if name not in only:
            continue
        try:
            rep[name] = fn()
        except Exception as e:  # report, never raise into the morning run
            rep[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", default=os.environ.get("INVEST_AGENT_HIST_CACHE",
                                                      str(_REPO / "data-cache" / "historical_sim")))
    ap.add_argument("--only", default="cle,gdpnow,insider")
    ap.add_argument("--max-age-hours", type=float, default=0.0)
    a = ap.parse_args(argv)
    print(json.dumps(ensure_d153(Path(a.cache), a.max_age_hours or None, tuple(a.only.split(","))), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
