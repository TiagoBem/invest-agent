"""Parse a local GDELT 1.0 zip into release-lagged daily buckets.

Publication time is the calendar day after DATEADDED (00:00 UTC). The SQL event
date is stored as the event day and is never used as the publication time.
Rows with a missing DATEADDED are dropped. This module does not download anything.
"""
from __future__ import annotations

import json
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from .corpus import pub_from_dateadded


def parse_line(line: bytes) -> dict | None:
    cols = line.rstrip(b"\r\n").split(b"\t")
    if len(cols) < 57:
        return None
    sql, added = cols[1].decode("ascii", "replace"), cols[56].decode("ascii", "replace")
    if len(sql) != 8 or len(added) != 8 or not sql.isdigit() or not added.isdigit():
        return None
    # DATEADDED must not be treated as the event date. If the stamp is missing we already
    # returned. If it precedes the event day, the +1 day lag might still fall on or before
    # the event: drop the row rather than publish it early.
    pub = pub_from_dateadded(added)
    if pub.date().isoformat().replace("-", "") <= sql:
        return None
    quad = cols[29]
    try:
        mentions = int(cols[31]) if cols[31] else 0
    except ValueError:
        mentions = 0
    try:
        tone = float(cols[34]) if cols[34] else 0.0
    except ValueError:
        tone = 0.0
    geo = cols[51].decode("ascii", "replace").strip()[:3]
    return {"sql": f"{sql[:4]}-{sql[4:6]}-{sql[6:8]}", "added": f"{added[:4]}-{added[4:6]}-{added[6:8]}",
            "added_raw": added, "quad": quad, "mentions": mentions, "tone": tone, "geo": geo, "pub": pub}


def aggregate_zip(path: Path) -> tuple[list[dict], dict]:
    """Return JSON-ready buckets and a small measured summary. Does not invent rows."""
    acc: dict[tuple[str, str], dict] = {}
    n_lines = n_kept = n_dropped = 0
    added_counts: Counter[str] = Counter()
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        if not names:
            raise ValueError(f"empty zip {path}")
        with zf.open(names[0]) as fh:
            for line in fh:
                n_lines += 1
                rec = parse_line(line)
                if rec is None:
                    n_dropped += 1
                    continue
                n_kept += 1
                added_counts[rec["added_raw"]] += 1
                key = (rec["added"], rec["sql"])
                slot = acc.get(key)
                if slot is None:
                    slot = {"added": rec["added"], "sql": rec["sql"],
                            "pub": rec["pub"].isoformat().replace("+00:00", "Z"),
                            "n": 0, "mentions": 0, "tone_sum": 0.0, "conflict": 0, "coop": 0,
                            "material": 0, "geo": Counter()}
                    acc[key] = slot
                slot["n"] += 1
                slot["mentions"] += rec["mentions"]
                slot["tone_sum"] += rec["tone"]
                if rec["quad"] in (b"3", b"4"):
                    slot["conflict"] += 1
                elif rec["quad"] in (b"1", b"2"):
                    slot["coop"] += 1
                if rec["quad"] == b"4":
                    slot["material"] += 1
                if rec["geo"]:
                    slot["geo"][rec["geo"]] += 1
    rows = []
    for slot in acc.values():
        top = slot.pop("geo").most_common(5)
        slot["top_geo"] = top
        rows.append(slot)
    rows.sort(key=lambda r: (r["pub"], r["sql"]))
    sqls = [r["sql"] for r in rows]
    summary = {
        "file": path.name,
        "lines": n_lines,
        "kept": n_kept,
        "dropped": n_dropped,
        "buckets": len(rows),
        "sql_min": min(sqls) if sqls else None,
        "sql_max": max(sqls) if sqls else None,
        "dateadded_counts": dict(added_counts),
        "pub_min": rows[0]["pub"] if rows else None,
        "pub_max": rows[-1]["pub"] if rows else None,
        "rule": "publication = calendar day after DATEADDED 00:00 UTC; SQLDATE is the event day only",
    }
    return rows, summary


def write_agg(rows: list[dict], summary: dict, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    dest.with_suffix(".summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def load_agg(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out
