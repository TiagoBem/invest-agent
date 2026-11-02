"""Polymarket public search as a policy-odds proxy.

Derived bucket weights only. The raw search payload is not stored and is not
redistributed. This is not CME FedWatch and not a central-bank probability.
The private tree authorised the source; this module is the packet adapter.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

SEARCH = "https://gamma-api.polymarket.com/public-search"
MAX_SPREAD = 0.10
THIN_USD = 5000.0
_MONTHS = {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
           "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12}
_BP = re.compile(r"(\d+)\s*\+?\s*(?:bps|bp)\b", re.I)
_YEAR = re.compile(r"\b(20\d{2})\b")


def _f(raw):
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def yes_mid(market: dict) -> float | None:
    """Mid of the Yes side. A wide spread is dropped. An empty bid on a tiny ask is 0."""
    bid, ask = _f(market.get("bestBid")), _f(market.get("bestAsk"))
    if bid is None and ask is not None and ask <= 0.01:
        bid = 0.0
    if bid is not None and ask is not None:
        if ask - bid > MAX_SPREAD:
            return None
        return (bid + ask) / 2.0
    prices = market.get("outcomePrices")
    if isinstance(prices, str):
        try:
            prices = json.loads(prices)
        except json.JSONDecodeError:
            prices = None
    if isinstance(prices, list) and prices:
        return _f(prices[0])
    return None


def _bucket(question: str) -> tuple[str, float]:
    text = question or ""
    low = text.lower()
    found = _BP.search(text)
    bps = float(found.group(1)) if found else 0.0
    if "no change" in low or "unchanged" in low or "hold" in low:
        bps = 0.0
    sign = -1.0 if "decrease" in low or "cut" in low or "lower" in low else 1.0
    if bps == 0.0:
        sign = 1.0
    name = ("down_" if sign < 0 else "up_" if bps else "unchanged_") + (str(int(bps)) if bps else "0")
    if bps == 0.0:
        name = "unchanged_0"
    return name, sign * bps


def _month_key(title: str, question: str, end: str | None) -> str | None:
    low = (title or "").lower()
    month = next((n for name, n in _MONTHS.items() if name in low), None)
    year = None
    found = _YEAR.search(question or "") or _YEAR.search(title or "") or _YEAR.search(end or "")
    if found:
        year = int(found.group(1))
    if month and year:
        return f"{year:04d}-{month:02d}"
    if end and len(end) >= 7 and end[4] == "-":
        return end[:7]
    return None


def summarise_event(event: dict, kind: str) -> dict | None:
    """One event -> normalised Yes weights. Markets with a spread above 0.10 are left out."""
    title = event.get("title") or ""
    markets = []
    for market in event.get("markets") or []:
        if market.get("closed") is True:
            continue
        mid = yes_mid(market)
        if mid is None:
            continue
        bucket, signed = _bucket(market.get("question") or "")
        liq = _f(market.get("liquidity")) or 0.0
        key = _month_key(title, market.get("question") or "", market.get("endDate") or event.get("endDate"))
        markets.append({"bucket": bucket, "mid": mid, "signed_bp": signed, "liquidity": liq, "month": key,
                        "question": market.get("question") or ""})
    if not markets:
        return None
    month = next((m["month"] for m in markets if m["month"]), None)
    if month is None:
        return None
    total = sum(m["mid"] for m in markets)
    if total <= 0:
        return None
    weights = []
    expected = 0.0
    for m in markets:
        w = m["mid"] / total
        expected += w * m["signed_bp"]
        weights.append({"bucket": m["bucket"], "weight": w, "mid": m["mid"], "liquidity": m["liquidity"],
                        "thin": m["liquidity"] < THIN_USD})
    return {"kind": kind, "month": month, "title": title, "sum_of_mids": total,
            "expected_change_bp": expected, "buckets": weights,
            "thin": all(w["thin"] for w in weights)}


def select_events(payload: dict, kind: str) -> list[dict]:
    """Fed Decision in <Month>, or ECB Interest Rates. Other search hits are ignored."""
    out = []
    for event in (payload or {}).get("events") or []:
        title = (event.get("title") or "")
        low = title.lower()
        if kind == "fed" and low.startswith("fed decision in "):
            row = summarise_event(event, kind)
        elif kind == "ecb" and "ecb" in low and "interest" in low:
            row = summarise_event(event, kind)
        else:
            row = None
        if row:
            out.append(row)
    return out


def tool_rows(summary: dict, available_at: str) -> list[dict]:
    """Derived outputs only. `is_probability` stays false: these are market prices, renormalised."""
    kind, month = summary["kind"], summary["month"]
    base = f"T:odds:polymarket:{kind}:{month}"
    rows = [_tool(f"{base}:expected_change_bp", f"Polymarket {kind} {month} expected change",
                  summary["expected_change_bp"], "bp", available_at,
                  {"sum_of_mids": summary["sum_of_mids"], "thin": summary["thin"], "is_probability": False})]
    for bucket in summary["buckets"]:
        rows.append(_tool(f"{base}:{bucket['bucket']}", f"Polymarket {kind} {month} {bucket['bucket']}",
                          bucket["weight"], "share", available_at,
                          {"mid": bucket["mid"], "thin": bucket["thin"], "liquidity_usd": bucket["liquidity"],
                           "is_probability": False}))
    return rows


def _tool(oid, label, value, unit, available_at, meta):
    return {"output_id": oid, "tool": "policy_odds", "label": label, "value": value, "unit": unit, "inputs": [],
            "sources": ["polymarket"], "available_at": available_at, "null_reason": None, "meta": meta}


def fetch_search(query: str, timeout: float = 20.0) -> dict:
    url = SEARCH + "?" + urllib.parse.urlencode({"q": query})
    req = urllib.request.Request(url, headers={"User-Agent": "invest-agent research"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


def collect(cutoff: str) -> tuple[list[dict], list[str]]:
    """Two public searches. Failures are gaps. Nothing is written.

    `available_at` is the run cutoff so a fetch a few seconds later still belongs to this pin.
    """
    outs, gaps = [], []
    stamp = cutoff
    for kind, query in (("fed", "Fed decision"), ("ecb", "ECB interest rates")):
        try:
            payload = fetch_search(query)
        except Exception as exc:
            gaps.append(f"polymarket: {kind} search failed ({type(exc).__name__})")
            continue
        chosen = select_events(payload, kind)
        if not chosen:
            gaps.append(f"polymarket: no open {kind} event")
            continue
        # The nearest month title in the search result. Later months stay out of this one row set.
        summary = chosen[0]
        outs.extend(tool_rows(summary, stamp))
    return outs, gaps
