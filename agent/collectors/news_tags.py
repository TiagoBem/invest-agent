"""Deterministic tags for 8-K items and RSS titles (D-131).

Item 2.02 is an earnings release. The tag is a label for MAC. It is not a price
and it does not call a model. Yahoo RSS is not a source here.
"""
from __future__ import annotations

import re

_EARNINGS = re.compile(
    r"\b(earnings|results of operations|quarterly results|financial results|item\s*2\.02)\b",
    re.I,
)


def tag_filing(items: str, headline: str = "") -> list[str]:
    tags = []
    blob = items or ""
    if "2.02" in blob:
        tags.extend(["earnings", "item_2.02"])
    if _EARNINGS.search(headline or ""):
        tags.append("earnings")
    return sorted(set(tags))


def tag_rss(title: str, categories=()) -> list[str]:
    blob = " ".join([title or "", *[str(c) for c in (categories or [])]])
    if _EARNINGS.search(blob):
        return ["earnings"]
    return []
