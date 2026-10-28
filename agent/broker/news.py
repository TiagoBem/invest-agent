"""Alpaca/Benzinga news: titles exist only in memory (D-111(b), D-102).

metadata_only() keeps id, URL, time and symbols, plus a paraphrase that does not copy the headline or the body.
Nothing in this module writes a file."""
from __future__ import annotations

from datetime import datetime


def _when(item: dict) -> str | None:
    raw = item.get("created_at") or item.get("updated_at") or ""
    if not raw:
        return None
    text = str(raw).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).isoformat()
    except ValueError:
        return None


def metadata_only(items) -> list[dict]:
    """Drop headline, summary and content. The paraphrase names the wire and the symbols, not the title text."""
    out = []
    for it in items or []:
        iid = str(it.get("id") or "").strip()
        when = _when(it)
        if not iid or not when:
            continue
        syms = [str(s) for s in (it.get("symbols") or []) if s]
        about = (" about " + ", ".join(syms)) if syms else ""
        out.append({"id": iid, "url": it.get("url") or "", "time": when, "symbols": syms,
                    "paraphrase": f"Benzinga published an item{about}.",
                    "label": "Alpaca/Benzinga metadata only; the title was read in memory and is not stored."})
    return out


def evidence_item(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    return {"evidence_id": "E:news:benzinga:batch", "kind": "news", "sources": ["alpaca_benzinga_meta"],
            "available_at": max(r["time"] for r in rows),
            "content": {"label": rows[0]["label"], "items": rows}}
