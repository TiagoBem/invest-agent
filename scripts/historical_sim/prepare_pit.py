"""Pre-resume enrichment for the lived hist-sim (D-141): extra free, point-in-time channels.

Writes one file, ``<cache>/agg/pit_ext.json``: ``{"schema": "hist_sim_pit_ext/1", "series": {name: [rows]},
"meta": {name: {...}}, "report": {...}}``. A row is ``{"obs": "YYYY-MM-DD", "value": float, "pub": ISO-UTC}``.
``pub`` is the conservative publication time of that observation, so ``corpus.visible_points`` gates it.

Channels (all keyless, licence-cleared in this repo; none is FRED, Yahoo, Stooq or a paid API):
  * US Treasury daily par-yield curve (3 Mo, 2 Yr, 30 Yr; 10 Yr already in ust_10y.json). U.S. federal work.
    pub = next calendar day 00:00 New York (same rule as ``agent.adapters.treasury``).
  * ECB euro reference rates (USD, JPY, GBP, CHF per EUR) -> USDJPY, GBPUSD, USDCHF crosses. pub = 16:00 CET on the
    reference date (``agent.adapters.ecb_fx``). Crosses are invest-agent calculations, not ECB content.
  * NY Fed EFFR and the FOMC target range (D-118 licence, from 2000-07-03). pub = next federal business day
    09:30 New York (``us_calendar.nyfed_rate_pub``; the live adapter skips weekends only). Rows flagged ``r`` were revised by the NY Fed; the API serves
    the latest vintage, so a revised row is a small revision bias, recorded in meta.
  * CFTC COT Traders in Financial Futures (public domain, D-121, from 2006-06-13). pub = Friday 15:30 New York after
    the Tuesday position date, the following Monday after a federal closure that week, and the CFTC catch-up
    dates after the 2013, 2018-19 and 2025 lapses in appropriations (``us_calendar.cot_release``). Descriptive positioning only: COT signals
    were rejected in this repo (D-051, D-058).

A failed source leaves its series absent and is named in ``report``; nothing is filled or invented.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from agent.adapters import cftc_tff, ecb_fx, nyfed_markets, treasury

from .clock import CACHE
from .us_calendar import cot_release, nyfed_rate_pub

ALLOWED = frozenset({"home.treasury.gov", "www.ecb.europa.eu", "markets.newyorkfed.org", "publicreporting.cftc.gov"})
UA = "invest-agent research (public-domain / licence-cleared historical data)"
CURVE_TENORS = {"3 Mo": "ust3m", "2 Yr": "ust2y", "30 Yr": "ust30y"}
ECB_HIST = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml"
EFFR_URL = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate={a}&endDate={b}"
COT_CONTRACTS = {"043602": "ust_10y", "042601": "ust_2y", "020601": "ust_bond", "045601": "fed_funds",
                 "099741": "euro_fx", "13874A": "es"}
COT_FIELDS = ("report_date_as_yyyy_mm_dd", "cftc_contract_market_code", "open_interest_all",
              "lev_money_positions_long", "lev_money_positions_short",
              "asset_mgr_positions_long", "asset_mgr_positions_short")


def _get(url: str, timeout: float = 90.0) -> bytes:
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ALLOWED:
        raise RuntimeError(f"refused host {host}")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(60_000_000)


def _utc(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def curve(get=_get, years=range(1990, 2027)) -> tuple[dict, dict]:
    out = {name: [] for name in CURVE_TENORS.values()}
    errors = []
    for y in years:
        try:
            raw = get(treasury.url(y), timeout=30)
        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as e:
            errors.append(f"{y}:{type(e).__name__}")
            continue
        if not raw.strip():
            continue
        try:
            obs = treasury.parse(raw)
        except Exception as e:  # AdapterError: keep the year as a gap
            errors.append(f"{y}:{type(e).__name__}")
            continue
        for o in obs:
            for tenor, name in CURVE_TENORS.items():
                if o.series_id == treasury.series_id(tenor) and o.value is not None:
                    out[name].append({"obs": o.observation_time[:10], "value": o.value, "pub": _utc(o.publication_time)})
    for rows in out.values():
        rows.sort(key=lambda r: r["obs"])
    return out, {"errors": errors[:8], "n": {k: len(v) for k, v in out.items()}}


def fx_crosses(get=_get) -> tuple[dict, dict]:
    raw = get(ECB_HIST, timeout=120)
    obs = ecb_fx.parse(raw)
    by: dict[str, dict[str, tuple[float, str]]] = {}
    for o in obs:
        if o.value is None:
            continue
        cur = o.series_id.split(":")[-1]
        by.setdefault(o.observation_time[:10], {})[cur] = (o.value, _utc(o.publication_time))
    out = {"usdjpy": [], "gbpusd": [], "usdchf": []}
    for d in sorted(by):
        row = by[d]
        usd = row.get("EURUSD") or row.get("USD")
        if not usd:
            continue
        pub = usd[1]
        for name, cur, inv in (("usdjpy", "JPY", False), ("gbpusd", "GBP", True), ("usdchf", "CHF", False)):
            c = row.get(f"EUR{cur}") or row.get(cur)
            if not c or not c[0]:
                continue
            v = usd[0] / c[0] if inv else c[0] / usd[0]
            out[name].append({"obs": d, "value": round(v, 6), "pub": max(pub, c[1])})
    return out, {"n": {k: len(v) for k, v in out.items()}, "derived": "crosses via EUR, invest-agent calculation"}


def effr(get=_get, first_year: int = 2000, last_year: int | None = None) -> tuple[dict, dict]:
    last_year = last_year or datetime.now(timezone.utc).year
    rows, errors = {}, []
    for y in range(first_year, last_year + 1):
        try:
            body = get(EFFR_URL.format(a=f"{y}-01-01", b=f"{y}-12-31"), timeout=60)
            parsed = nyfed_markets.parse(body).get("EFFR") or []
        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError, ValueError) as e:
            errors.append(f"{y}:{type(e).__name__}")
            continue
        for r in parsed:
            rows[r["date"]] = r
    out = {"effr": [], "fed_target_lo": [], "fed_target_hi": []}
    revised = 0
    for d in sorted(rows):
        r = rows[d]
        pub = nyfed_rate_pub(d)  # next federal business day 09:30 New York (stricter than the live adapter)
        if r.get("rate") is not None:
            out["effr"].append({"obs": d, "value": r["rate"], "pub": pub})
        lo = r.get("target_from")
        hi = r.get("target_to", lo)
        if lo is not None:
            out["fed_target_lo"].append({"obs": d, "value": lo, "pub": pub})
            out["fed_target_hi"].append({"obs": d, "value": hi if hi is not None else lo, "pub": pub})
        revised += int(bool(r.get("revised")))
    return out, {"errors": errors[:8], "n": {k: len(v) for k, v in out.items()}, "revised_rows": revised,
                 "note": "single target rate before 2008-12-16 (lo == hi); latest NY Fed vintage"}


def cot(get=_get) -> tuple[dict, dict]:
    codes = ",".join(f"'{c}'" for c in COT_CONTRACTS)
    q = {"$select": ",".join(COT_FIELDS), "$where": f"cftc_contract_market_code in ({codes})",
         "$order": "report_date_as_yyyy_mm_dd", "$limit": "50000"}
    rows = json.loads(get(cftc_tff.DATASET + "?" + urllib.parse.urlencode(q), timeout=120))
    if not isinstance(rows, list):
        raise ValueError("CFTC SODA: unexpected payload")

    def i(x):
        return int(float(x)) if x not in (None, "") else None

    out: dict[str, list] = {}
    for r in rows:
        slug = COT_CONTRACTS.get(r.get("cftc_contract_market_code"))
        oi = i(r.get("open_interest_all"))
        if not slug or not oi:
            continue
        d = date.fromisoformat(r["report_date_as_yyyy_mm_dd"][:10])
        pub = cot_release(d)  # holiday shifts and shutdown catch-up dates (stricter than the live adapter)
        lev = (i(r.get("lev_money_positions_long")) or 0) - (i(r.get("lev_money_positions_short")) or 0)
        am = (i(r.get("asset_mgr_positions_long")) or 0) - (i(r.get("asset_mgr_positions_short")) or 0)
        out.setdefault(f"cot_{slug}_lev_pct_oi", []).append({"obs": d.isoformat(), "value": round(100 * lev / oi, 3), "pub": pub})
        out.setdefault(f"cot_{slug}_am_pct_oi", []).append({"obs": d.isoformat(), "value": round(100 * am / oi, 3), "pub": pub})
    for v in out.values():
        v.sort(key=lambda r: r["obs"])
    return out, {"n": {k: len(v) for k, v in out.items()}, "rows": len(rows), "descriptive_only": True,
                 "note": "D-051/D-058 rejected COT signals; context only"}


def build(cache: Path | None = None, get=_get) -> dict:
    cache = Path(cache or CACHE)
    series, meta, report = {}, {}, {"built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    for name, fn in (("treasury_curve", curve), ("ecb_crosses", fx_crosses), ("nyfed_effr", effr), ("cftc_tff", cot)):
        try:
            s, m = fn(get=get)
        except Exception as e:  # a failed source stays absent and is reported
            report[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:300]}
            continue
        s = {k: v for k, v in s.items() if v}
        series.update(s)
        for k in s:
            meta[k] = {"source": name, "first": s[k][0]["obs"], "last": s[k][-1]["obs"], "n": len(s[k])}
        report[name] = {"ok": bool(s), **m}
    doc = {"schema": "hist_sim_pit_ext/1", "series": series, "meta": meta, "report": report}
    dest = cache / "agg" / "pit_ext.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return {"file": str(dest), "meta": meta, "report": report}


def main(argv=None) -> int:
    rep = build()
    print(json.dumps({"file": rep["file"], "report": rep["report"]}, indent=1, default=str))
    return 0 if any(v.get("ok") for k, v in rep["report"].items() if isinstance(v, dict)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
