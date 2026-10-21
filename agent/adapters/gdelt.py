"""GDELT DOC 2.0 article-list METADATA adapter (owner decision 1, t10u: authorised, limited). Stdlib only.

Allowed and stored: article URL, title as provided by GDELT, seen date, source domain, language, source country,
and coverage indicators derived from them. NEVER fetched or stored: article full text (the adapter never requests
article URLs). Every derived item is labelled METADATA ONLY — no article was read or verified by this system; a
title is what GDELT reports, not a verified statement of fact.

Rate limit: GDELT returns HTTP 429 for bursts; this adapter enforces >= 5 s between requests (RateGate).
Contract: gdelt (storage/redistribution/AI use of GDELT metadata allowed; linked articles are publisher copyright)."""
import json
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

from . import AdapterError

SOURCE_ID = "gdelt"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
MIN_INTERVAL_S = 10.0   # documented ~1 req/5 s; HTTP 429 observed at 10 s on 20 Oct -> conservative
KEEP = ("url", "title", "seendate", "domain", "language", "sourcecountry")   # socialimage / url_mobile dropped
LABEL = "METADATA ONLY: titles/links as reported by GDELT; no article text fetched, read or verified"


class RateGate:
    def __init__(self, min_interval_s=MIN_INTERVAL_S, clock=time.monotonic, sleep=time.sleep):
        self.min, self.clock, self.sleep, self.last = min_interval_s, clock, sleep, None

    def wait(self):
        if self.last is not None:
            w = self.min - (self.clock() - self.last)
            if w > 0:
                self.sleep(w)
        self.last = self.clock()


def artlist_url(query: str, timespan: str = "1d", maxrecords: int = 75) -> str:
    if not 1 <= maxrecords <= 250:
        raise ValueError("maxrecords must be 1..250")
    return f"{API}?{urlencode({'query': query, 'mode': 'ArtList', 'format': 'json', 'maxrecords': maxrecords, 'timespan': timespan, 'sort': 'DateDesc'})}"


def _seen(s: str) -> str:
    return datetime.strptime(s, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat()


def parse_artlist(body: bytes) -> list[dict]:
    """-> metadata rows (only KEEP fields; seendate as ISO UTC). Empty result -> []. Non-JSON -> AdapterError
    (GDELT answers query errors with a plain-text message)."""
    txt = body.decode("utf-8", "replace").strip()
    if not txt:
        return []
    try:
        d = json.loads(txt)
    except ValueError:
        raise AdapterError(f"GDELT non-JSON response: {txt[:200]}") from None
    out = []
    for a in d.get("articles", []) or []:
        row = {k: a.get(k) for k in KEEP}
        if not row["url"] or not row["seendate"]:
            continue
        try:
            row["seendate"] = _seen(row["seendate"])
        except ValueError:
            continue
        out.append(row)
    return out


def coverage(rows: list[dict], top: int = 5) -> dict:
    """Coverage indicators (counts only; no claim about content)."""
    doms, ctry, lang = {}, {}, {}
    for r in rows:
        for m, k in ((doms, "domain"), (ctry, "sourcecountry"), (lang, "language")):
            v = r.get(k) or "unknown"
            m[v] = m.get(v, 0) + 1
    srt = lambda m: sorted(m.items(), key=lambda kv: (-kv[1], kv[0]))[:top]  # noqa: E731
    return {"articles": len(rows), "distinct_domains": len(doms), "distinct_countries": len(ctry),
            "top_domains": srt(doms), "top_countries": srt(ctry), "languages": srt(lang),
            "first_seen": min((r["seendate"] for r in rows), default=None),
            "last_seen": max((r["seendate"] for r in rows), default=None), "label": LABEL}


def to_evidence(query_id: str, query: str, rows: list[dict], snapshot_id: str, retrieved_at: str, max_items: int = 20) -> dict:
    """Evidence item for news/geopolitical roles: id E:news:gdelt:<query_id>; available_at = retrieval time."""
    return {"evidence_id": f"E:news:gdelt:{query_id}", "kind": "news_metadata", "sources": [SOURCE_ID],
            "available_at": retrieved_at,
            "content": {"query": query, "snapshot_id": snapshot_id, "label": LABEL, "coverage": coverage(rows),
                        "items": [{k: r[k] for k in ("seendate", "domain", "sourcecountry", "language", "title", "url")}
                                  for r in rows[:max_items]]}}
