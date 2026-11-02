"""Polymarket public Gamma API: prediction-market implied probabilities for Fed and ECB meeting outcomes (D-120).

Authorised by Tiago in chat on 28 Oct 2026 ~23:11 Lisbon (t162u, relayed): read-only use of the official public API as
a policy-odds proxy, AI use allowed, personal paper research only.

What this is: the mid of the best bid/ask on binary "Yes" contracts of one Polymarket event per meeting (e.g. "Fed
Decision in December?" with buckets 50+ bp cut / 25 bp cut / no change / 25 bp hike / 50+ bp hike), normalised so the
buckets sum to 1. What it is NOT: CME FedWatch, a futures- or OIS-implied path, or a calibrated forecast. Prediction
markets carry fees, thin books, wide spreads on tail buckets and crypto-collateral participants; the raw sum of mids
is reported so the overround is visible.

Terms: only the official public endpoint (gamma-api.polymarket.com) is called, two requests per run, no scraping of the
web app. The Polymarket Terms of Use restrict use of market data by "Capital Market Clients" (e.g. proprietary trading
firms) without a written agreement; invest-agent is a personal paper-trading research project, which is outside that
category on the owner's reading, but the risk is recorded in docs/DATA_SOURCES_AND_LICENSES.md. Storage: derived
values plus market and condition ids only (no raw response dump); the sha256 of each raw response is kept."""
from __future__ import annotations

import hashlib, json, os, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

GAMMA = "https://gamma-api.polymarket.com"
SEARCH_URL = GAMMA + "/public-search?q={q}&limit_per_type=10&events_status=active"
CACHE = Path(os.environ.get("POLYMARKET_CACHE", "/workspace/data-cache/polymarket"))
SEARCHES = ("Fed decision", "ECB interest rates")
EVENT_RX = {"fed": re.compile(r"^Fed Decision in (\w+)\?$", re.I),
            "ecb": re.compile(r"^ECB Interest Rates: (\w+) (\d{4})$", re.I)}
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"), 1)}
BUCKETS = (("cut50p", -50, re.compile(r"50\+? ?bps? (decrease|cut)|decrease .*50\+", re.I)),
           ("cut25", -25, re.compile(r"25 ?bps? (decrease|cut)|decrease .*25 bps", re.I)),
           ("hold", 0, re.compile(r"no change", re.I)),
           ("hike25", 25, re.compile(r"25 ?bps? (increase|hike)|increase .*25 bps", re.I)),
           ("hike50p", 50, re.compile(r"50\+? ?bps? (increase|hike)|increase .*50\+", re.I)))
MAX_SPREAD = 0.10          # a bucket whose book is wider than this is reported but not used in the normalised set
THIN_LIQUIDITY_USD = 5000.0
PREFIX = "T:odds:polymarket:"
LABEL = ("Polymarket prediction-market implied probability (mid of best bid/ask, normalised over buckets). NOT CME "
         "FedWatch, NOT futures/OIS-implied, not calibrated; personal paper research use (D-120).")
LICENCE = {"source": "Polymarket Gamma public API", "terms_url": "https://polymarket.com/tos", "storage": "derived only",
           "ai_use": True, "redistribution": False, "decision": "D-120",
           "risk": "Terms restrict Capital Market Clients without a written agreement; personal paper research only"}


def _get(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "invest-agent personal research (read-only public API)",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(5_000_000)


def _f(x):
    try:
        return None if x in (None, "") else float(x)
    except (TypeError, ValueError):
        return None


def bucket_of(market: dict) -> tuple[str, int] | None:
    text = f"{market.get('groupItemTitle') or ''} | {market.get('question') or ''}"
    for name, bp, rx in BUCKETS:
        if rx.search(market.get("groupItemTitle") or "") or (not market.get("groupItemTitle") and rx.search(text)):
            return name, bp
    return None


def meeting_of(bank: str, title: str) -> str | None:
    m = EVENT_RX[bank].match(title.strip())
    if not m:
        return None
    mon = MONTHS.get(m.group(1).lower())
    if not mon:
        return None
    if bank == "ecb":
        return f"{int(m.group(2)):04d}-{mon:02d}"
    return f"?-{mon:02d}"            # Fed titles omit the year; resolved from the event endDate


def parse_events(bodies: list[bytes], retrieved_at: str) -> list[dict]:
    """Search responses -> derived meeting rows (no raw text kept beyond the event title and bucket labels)."""
    seen, out = set(), []
    for body in bodies:
        for ev in (json.loads(body).get("events") or []):
            if ev.get("closed") or ev.get("id") in seen:
                continue
            for bank in EVENT_RX:
                meeting = meeting_of(bank, ev.get("title") or "")
                if not meeting:
                    continue
                if meeting.startswith("?-"):
                    end = str(ev.get("endDate") or "")[:7]
                    if not re.fullmatch(r"\d{4}-\d{2}", end):
                        break
                    y, m = int(end[:4]), int(meeting[2:])
                    # endDate sits just after the meeting; a December meeting can end in January (UTC rollover)
                    meeting = f"{y:04d}-{m:02d}" if int(end[5:7]) >= m else f"{y - 1:04d}-{m:02d}"
                seen.add(ev.get("id"))
                buckets = []
                for mk in ev.get("markets") or []:
                    if mk.get("closed"):
                        continue
                    b = bucket_of(mk)
                    if not b:
                        continue
                    bid, ask, last = _f(mk.get("bestBid")), _f(mk.get("bestAsk")), _f(mk.get("lastTradePrice"))
                    if bid is None and ask is not None and ask <= 0.01:
                        bid = 0.0              # empty bid side on a near-zero tail bucket: the book is [0, ask]
                    mid = (bid + ask) / 2 if bid is not None and ask is not None else None
                    spread = (ask - bid) if bid is not None and ask is not None else None
                    buckets.append({"bucket": b[0], "change_bp": b[1], "market_id": mk.get("id"),
                                    "condition_id": mk.get("conditionId"), "label": mk.get("groupItemTitle"),
                                    "bid": bid, "ask": ask, "mid": mid, "spread": spread, "last": last,
                                    "liquidity_usd": _f(mk.get("liquidityNum")), "volume_usd": _f(mk.get("volumeNum")),
                                    "updated_at": mk.get("updatedAt")})
                if buckets:
                    out.append({"bank": bank, "meeting": meeting, "event_id": ev.get("id"), "event_slug": ev.get("slug"),
                                "event_title": ev.get("title"), "event_end": ev.get("endDate"),
                                "event_volume_usd": _f(ev.get("volume")), "retrieved_at": retrieved_at,
                                "buckets": sorted(buckets, key=lambda x: x["change_bp"])})
                break
    return sorted(out, key=lambda r: (r["bank"], r["meeting"]))


def normalise(row: dict) -> dict:
    """Adds p (normalised), sum_of_mids, expected_change_bp (50+ buckets counted as 50: a lower bound in magnitude)."""
    usable = [b for b in row["buckets"] if b["mid"] is not None and b["spread"] is not None and b["spread"] <= MAX_SPREAD]
    total = sum(b["mid"] for b in usable)
    for b in row["buckets"]:
        b["p"] = round(b["mid"] / total, 6) if total > 0 and b in usable else None
        b["thin"] = (b["liquidity_usd"] or 0) < THIN_LIQUIDITY_USD
    row["sum_of_mids"] = round(total, 6)
    row["n_usable"] = len(usable)
    row["expected_change_bp"] = round(sum(b["p"] * b["change_bp"] for b in usable), 3) if total > 0 else None
    row["mode_bucket"] = max(usable, key=lambda b: b["p"])["bucket"] if usable else None
    return row


def fetch(*, get=_get, now: datetime | None = None, cache: Path | None = None) -> dict:
    """Two public-search requests. Writes derived_<UTC stamp>.json (derived rows + raw sha256). -> snapshot dict."""
    now = now or datetime.now(timezone.utc)
    retrieved_at = now.isoformat(timespec="seconds")
    bodies, shas = [], []
    for q in SEARCHES:
        body = get(SEARCH_URL.format(q=urllib.parse.quote(q)))
        bodies.append(body)
        shas.append({"query": q, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)})
    rows = [normalise(r) for r in parse_events(bodies, retrieved_at)]
    snap = {"schema": "polymarket_derived/1", "retrieved_at": retrieved_at, "raw": shas, "licence": LICENCE,
            "label": LABEL, "meetings": rows}
    root = Path(cache) if cache is not None else CACHE
    root.mkdir(parents=True, exist_ok=True)
    p = root / f"derived_{now.strftime('%Y%m%dT%H%M%SZ')}.json"
    p.write_text(json.dumps(snap, indent=1, sort_keys=True))
    return snap


def latest_cached(cache: Path | None = None, *, at_or_before: str | None = None) -> dict | None:
    root = Path(cache) if cache is not None else CACHE
    files = sorted(root.glob("derived_*.json")) if root.exists() else []
    for p in reversed(files):
        snap = json.loads(p.read_text())
        if at_or_before is None or snap["retrieved_at"] <= at_or_before:
            return snap
    return None


# PR #6 (D-133) packet-row helpers, kept in a sibling module so the D-120/D-121 adapter above stays the production path.
from .polymarket_search import select_events, summarise_event, tool_rows, yes_mid, fetch_search, collect as collect_search  # noqa: E402,F401
