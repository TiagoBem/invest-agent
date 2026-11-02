"""CFTC Commitments of Traders, Traders in Financial Futures (futures only), via the CFTC Public Reporting
Environment SODA API (publicreporting.cftc.gov, dataset gpe5-46if). Public domain US government data (D-121).

One keyless request per run for the contracts mapped to the paper vehicles (TLT/IEF: UST bond, ultra bond, 10y, 5y,
2y; FXE/UUP: Euro FX, USD index; SPY/QQQ: E-mini S&P 500, Nasdaq mini; front end: Fed funds, SOFR-3M), about
60 weekly reports each. Cached per day with sha256 in a manifest.

Timing: positions are as of Tuesday (report_date); the CFTC releases them on Friday 15:30 America/New_York, so a row
is available from that Friday only. COT-based signals were REJECTED in this repo's studies (D-051 FX/rates 0/21,
D-058 equity indices 0/17); these keys are descriptive positioning context, not a validated edge."""
from __future__ import annotations

import hashlib, json, os, statistics, urllib.parse, urllib.request
from datetime import date, datetime, time as dtime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DATASET = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
CACHE = Path(os.environ.get("CFTC_TFF_CACHE", "/workspace/data-cache/cftc_tff"))
NY = ZoneInfo("America/New_York")
CONTRACTS = {   # code -> (slug, label, vehicles)
    "020601": ("ust_bond", "UST bond (CBOT)", ("TLT",)),
    "020604": ("ust_ultra_bond", "Ultra UST bond (CBOT)", ("TLT",)),
    "043602": ("ust_10y", "UST 10y note (CBOT)", ("IEF", "TLT")),
    "044601": ("ust_5y", "UST 5y note (CBOT)", ("IEF",)),
    "042601": ("ust_2y", "UST 2y note (CBOT)", ()),
    "045601": ("fed_funds", "30-day Fed funds (CBOT)", ()),
    "134741": ("sofr_3m", "SOFR-3M (CME)", ()),
    "099741": ("euro_fx", "Euro FX (CME)", ("FXE", "UUP")),
    "098662": ("usd_index", "USD index (ICE US)", ("UUP",)),
    "13874A": ("es", "E-mini S&P 500 (CME)", ("SPY",)),
    "209742": ("nq", "Nasdaq mini (CME)", ("QQQ",)),
}
FIELDS = ("report_date_as_yyyy_mm_dd", "cftc_contract_market_code", "open_interest_all",
          "dealer_positions_long_all", "dealer_positions_short_all",
          "asset_mgr_positions_long", "asset_mgr_positions_short",
          "lev_money_positions_long", "lev_money_positions_short")
PREFIX = "T:positioning:cftc_tff:"
Z_WINDOW = 52
NOTE = ("CFTC COT TFF (public domain). Positions as of Tuesday, released Friday 15:30 ET. Descriptive positioning only: "
        "COT signals were rejected in this repo (D-051, D-058).")


def _get(url: str, timeout: float = 60.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "invest-agent research (public-domain CFTC data)",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(20_000_000)


def query_url(since: date) -> str:
    codes = ",".join(f"'{c}'" for c in CONTRACTS)
    q = {"$select": ",".join(FIELDS),
         "$where": f"cftc_contract_market_code in ({codes}) AND report_date_as_yyyy_mm_dd >= '{since.isoformat()}T00:00:00'",
         "$order": "report_date_as_yyyy_mm_dd", "$limit": "5000"}
    return DATASET + "?" + urllib.parse.urlencode(q)


def fetch(*, today: date | None = None, weeks: int = 60, get=_get, cache: Path | None = None, refresh=False) -> Path:
    root = Path(cache) if cache is not None else CACHE
    today = today or datetime.now(NY).date()
    p = root / f"tff_{today.isoformat()}.json"
    if p.exists() and not refresh:
        return p
    url = query_url(today - timedelta(weeks=weeks))
    body = get(url)
    rows = json.loads(body)
    if not isinstance(rows, list):
        raise ValueError("CFTC SODA: unexpected payload")
    root.mkdir(parents=True, exist_ok=True)
    p.write_bytes(body)
    with open(root / "manifest.jsonl", "a") as f:
        f.write(json.dumps({"file": p.name, "url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                            "rows": len(rows), "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")})
                + "\n")
    return p


def release_utc(report_date: date) -> str:
    """Friday after the Tuesday position date, 15:30 New York time."""
    fri = report_date + timedelta(days=(4 - report_date.weekday()) % 7 or 7) if report_date.weekday() != 4 else report_date
    return datetime.combine(fri, dtime(15, 30), NY).astimezone(timezone.utc).isoformat()


def _i(x):
    return int(float(x)) if x not in (None, "") else None


def outputs(rows: list[dict], cutoff: str) -> tuple[list[dict], dict, list[str]]:
    """-> (tool outputs, block, gaps). Only reports released at or before the cutoff are used."""
    cut = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
    by: dict[str, list] = {}
    for r in rows:
        code = r.get("cftc_contract_market_code")
        if code not in CONTRACTS:
            continue
        d = date.fromisoformat(r["report_date_as_yyyy_mm_dd"][:10])
        rel = release_utc(d)
        if datetime.fromisoformat(rel) > cut:
            continue
        oi = _i(r.get("open_interest_all"))
        lev = (_i(r.get("lev_money_positions_long")) or 0) - (_i(r.get("lev_money_positions_short")) or 0)
        am = (_i(r.get("asset_mgr_positions_long")) or 0) - (_i(r.get("asset_mgr_positions_short")) or 0)
        dl = (_i(r.get("dealer_positions_long_all")) or 0) - (_i(r.get("dealer_positions_short_all")) or 0)
        by.setdefault(code, []).append({"report_date": d.isoformat(), "available_at": rel, "oi": oi,
                                        "lev_net": lev, "am_net": am, "dealer_net": dl})
    outs, gaps, block = [], [], {"schema": "cftc_tff/1", "note": NOTE, "contracts": {}, "keys": []}
    for code, (slug, label, veh) in CONTRACTS.items():
        ser = sorted(by.get(code) or [], key=lambda x: x["report_date"])
        if not ser:
            gaps.append(f"cftc_tff: no released report for {slug} at the cutoff")
            continue
        last = ser[-1]
        prev = ser[-2] if len(ser) > 1 else None
        base = f"{PREFIX}{slug}"
        meta = {"contract_code": code, "contract": label, "vehicles": list(veh), "report_date": last["report_date"],
                "is_probability": False, "descriptive_only": True, "note": NOTE}

        def add(name, lab, val, unit, extra=None):
            oid = f"{base}:{name}:{last['report_date']}"
            outs.append({"output_id": oid, "tool": "positioning", "label": f"{label} {lab}", "value": val, "unit": unit,
                         "inputs": [], "sources": ["cftc_cot"], "available_at": last["available_at"],
                         "null_reason": None if val is not None else "insufficient history",
                         "meta": {**meta, **(extra or {})}})
            block["keys"].append(oid)
        for k, lab in (("lev_net", "leveraged funds net (contracts)"), ("am_net", "asset managers net (contracts)"),
                       ("dealer_net", "dealers net (contracts)")):
            add(k, lab, last[k], "contracts")
            if last["oi"]:
                add(f"{k}_pct_oi", lab.replace("(contracts)", "% of OI"), round(100.0 * last[k] / last["oi"], 3), "percent")
            add(f"{k}_chg1w", lab.replace("(contracts)", "1w change"), (last[k] - prev[k]) if prev else None, "contracts")
            hist = [x[k] for x in ser[-Z_WINDOW:]]
            z = None
            if len(hist) >= 26 and statistics.pstdev(hist) > 0:
                z = round((last[k] - statistics.mean(hist)) / statistics.pstdev(hist), 3)
            add(f"{k}_z{Z_WINDOW}w", lab.replace("(contracts)", f"z vs trailing {len(hist)} reports"), z, "stdev",
                {"n": len(hist)})
        block["contracts"][slug] = {"code": code, "label": label, "vehicles": list(veh), "report_date": last["report_date"],
                                    "available_at": last["available_at"], "n_reports": len(ser)}
    return outs, block, gaps


def load(cutoff: str, *, fetch_live: bool = False, cache: Path | None = None) -> tuple[list, dict | None, list]:
    root = Path(cache) if cache is not None else CACHE
    path = None
    if fetch_live:
        try:
            path = fetch(cache=root)
        except Exception:
            path = None
    if path is None:
        files = sorted(root.glob("tff_*.json")) if root.exists() else []
        path = files[-1] if files else None
    if path is None:
        return [], None, ["cftc_tff: no cached report and no fetch"]
    outs, block, gaps = outputs(json.loads(path.read_text()), cutoff)
    block["file"] = path.name
    return outs, block, gaps


# PR #6 (D-133) packet-row helpers, kept in a sibling module so the D-120/D-121 adapter above stays the production path.
from .cftc_tff_soda import latest_visible, tool_rows, collect as collect_soda  # noqa: E402,F401
