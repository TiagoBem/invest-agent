"""CFTC Traders in Financial Futures via the public SODA API (dataset gpe5-46if).

Public-domain positioning. One request. Derived nets for a fixed contract list.
Rows are visible only from the release instant in agent.cot.calendar. Not a signal.
"""
from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request
from datetime import datetime

from ..cot.calendar import available_utc

SODA = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
# Codes read from the public dataset. Names are words so the report label can avoid a bare tenor digit.
CONTRACTS = {
    "020601": "treasury_bond",
    "020604": "ultra_treasury_bond",
    "042601": "two_year_note",
    "044601": "five_year_note",
    "043602": "ten_year_note",
    "043607": "ultra_ten_year_note",
    "045601": "fed_funds",
    "134741": "sofr_three_month",
    "098662": "usd_index",
    "099741": "euro_fx",
    "13874A": "emini_sp500",
    "209742": "nasdaq_mini",
}


def _f(raw):
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _day(raw: str) -> str:
    return str(raw or "")[:10]


def _le(left: str, right: str) -> bool:
    def parse(raw: str) -> datetime:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    return parse(left) <= parse(right)


def _net(row: dict, long_key: str, short_key: str) -> float | None:
    long_v, short_v = _f(row.get(long_key)), _f(row.get(short_key))
    if long_v is None or short_v is None:
        return None
    return long_v - short_v


def _z(values: list[float]) -> float | None:
    if len(values) < 8:
        return None
    mu = sum(values) / len(values)
    var = sum((v - mu) ** 2 for v in values) / (len(values) - 1)
    sd = math.sqrt(var)
    if sd <= 0:
        return None
    return (values[-1] - mu) / sd


def latest_visible(rows: list[dict], cutoff: str) -> list[dict]:
    """Latest release at or before cutoff, per contract. History is used only for the one-week change and the z."""
    by: dict[str, list[dict]] = {}
    for row in rows:
        code = str(row.get("cftc_contract_market_code") or "").strip()
        if code not in CONTRACTS:
            continue
        day = _day(row.get("report_date_as_yyyy_mm_dd"))
        if len(day) != 10:
            continue
        try:
            avail = available_utc(day)
        except Exception:
            continue
        if not _le(avail, cutoff):
            continue
        net = _net(row, "lev_money_positions_long", "lev_money_positions_short")
        if net is None:
            net = _net(row, "lev_money_positions_long_all", "lev_money_positions_short_all")
        oi = _f(row.get("open_interest_all"))
        by.setdefault(code, []).append({"day": day, "available_at": avail, "net": net, "oi": oi, "name": row.get("market_and_exchange_names")})
    outs = []
    for code, hist in by.items():
        hist.sort(key=lambda r: r["day"])
        cur = hist[-1]
        if cur["net"] is None:
            continue
        prev = hist[-2]["net"] if len(hist) > 1 else None
        trail = [r["net"] for r in hist[-52:] if r["net"] is not None]
        pct = (cur["net"] / cur["oi"]) if cur["oi"] else None
        outs.append({
            "code": code,
            "slug": CONTRACTS[code],
            "as_of": cur["day"],
            "available_at": cur["available_at"],
            "lev_net": cur["net"],
            "oi": cur["oi"],
            "lev_net_pct_oi": pct,
            "change_1w": None if prev is None else cur["net"] - prev,
            "z_52": _z(trail),
            "n": len(trail),
        })
    return outs


def tool_rows(stats: list[dict]) -> list[dict]:
    rows = []
    for s in stats:
        slug = s["slug"]
        base = f"T:positioning:cftc_tff:{slug}"
        meta = {"code": s["code"], "as_of": s["as_of"], "n": s["n"], "descriptive_only": True, "oi": s["oi"]}
        rows.append(_tool(f"{base}:lev_net:{s['as_of']}", f"CFTC TFF leveraged-funds net, {slug.replace('_', ' ')}",
                          s["lev_net"], "contracts", s["available_at"], meta))
        if s["change_1w"] is not None:
            rows.append(_tool(f"{base}:change_1w:{s['as_of']}", f"CFTC TFF leveraged-funds net change over one week, {slug.replace('_', ' ')}",
                              s["change_1w"], "contracts", s["available_at"], meta))
        if s["z_52"] is not None:
            rows.append(_tool(f"{base}:z52:{s['as_of']}", f"CFTC TFF leveraged-funds net z versus trailing reports, {slug.replace('_', ' ')}",
                              s["z_52"], "z", s["available_at"], meta))
    return rows


def _tool(oid, label, value, unit, available_at, meta):
    return {"output_id": oid, "tool": "positioning", "label": label, "value": value, "unit": unit, "inputs": [],
            "sources": ["cftc_cot"], "available_at": available_at, "null_reason": None, "meta": meta}


def fetch(limit: int = 8000, timeout: float = 40.0) -> list[dict]:
    """One SODA request. The caller keeps the derived rows and drops this list."""
    codes = ",".join(f"'{c}'" for c in CONTRACTS)
    params = urllib.parse.urlencode({
        "$select": ",".join([
            "cftc_contract_market_code", "market_and_exchange_names", "report_date_as_yyyy_mm_dd",
            "open_interest_all", "lev_money_positions_long", "lev_money_positions_short",
            "lev_money_positions_long_all", "lev_money_positions_short_all",
        ]),
        "$where": f"cftc_contract_market_code in ({codes})",
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": str(limit),
    })
    req = urllib.request.Request(SODA + "?" + params, headers={"User-Agent": "invest-agent research"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


def collect(cutoff: str) -> tuple[list[dict], list[str]]:
    try:
        raw = fetch()
    except Exception as exc:
        return [], [f"cftc_tff: SODA request failed ({type(exc).__name__})"]
    stats = latest_visible(raw, cutoff)
    del raw
    if not stats:
        return [], ["cftc_tff: no visible report at the cutoff"]
    return tool_rows(stats), []
