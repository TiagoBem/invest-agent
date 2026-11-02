"""Write an X narrative drop for the DAC packet (D-122, hardened D-137). Run by an agent session after the x connector reads.

    .venv/bin/python scripts/x_narrative_drop.py --print-queries
    .venv/bin/python scripts/x_narrative_drop.py --as-of 2026-11-03 --assemble /tmp/xraw     # preferred (D-137)
    .venv/bin/python scripts/x_narrative_drop.py --as-of 2026-11-03 < drop.json               # hand-built drop
    .venv/bin/python scripts/x_narrative_drop.py --check --as-of 2026-11-03 [--cutoff ISO]

--assemble DIR reads the connector replies saved verbatim by the routine, one file per call:
    DIR/counts_<topic>.json   reply of get_posts_counts_recent(query=<printed query>, granularity="day"),
                              topic in fed | ecb | treasuries | us_equities | dollar
    DIR/news_<n>.json         {"query": "<news query>", "reply": <reply of search_news>}  (or the bare reply)
It keeps only per-day post counts and story id / name / url / updated_at; summaries, hooks and post text are dropped.

stdin JSON (legacy): {"retrieved_at_utc": "...Z", "topics": {"fed": {"query": "...", "counts": [...]}, ...},
                      "news": [{"id": "...", "name": "...", "url": "...", "updated_at": "...", "query": "..."}]}

--check prints the readiness of the drop that the freeze would use (same day first, then up to STALE_DAYS back) and
exits 0 when status is ok, 4 when degraded (stale or a topic without a full day), 5 when missing.
Exit 2 on validation errors."""
from __future__ import annotations

import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.adapters import x_narrative as XN


def _load_assemble(folder: Path, retrieved_at: str) -> dict:
    counts, news = {}, []
    for p in sorted(folder.glob("counts_*.json")):
        counts[p.stem[len("counts_"):]] = json.loads(p.read_text())
    for p in sorted(folder.glob("news_*.json")):
        j = json.loads(p.read_text())
        if isinstance(j, dict) and "reply" in j:
            news.append((j.get("query") or p.stem, j["reply"]))
        else:
            news.append((p.stem, j))
    if not counts:
        raise ValueError(f"no counts_<topic>.json in {folder}")
    return XN.assemble_drop(counts, news, retrieved_at)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    ap.add_argument("--print-queries", action="store_true")
    ap.add_argument("--assemble", default=None, help="folder with counts_<topic>.json and news_<n>.json replies")
    ap.add_argument("--retrieved-at", default=None, help="UTC ISO time of the connector reads (default: now)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--cutoff", default=None, help="freeze cutoff ISO (default: now)")
    a = ap.parse_args(argv)
    if a.print_queries:
        print(json.dumps({"counts_queries": XN.TOPICS, "news_queries": XN.NEWS_QUERIES,
                          "granularity": "day", "stale_days": XN.STALE_DAYS}, indent=1))
        return 0
    if not a.as_of:
        print("--as-of required", file=sys.stderr)
        return 2
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if a.check:
        st = XN.drop_status(a.as_of, a.cutoff or now)
        print(json.dumps(st, indent=1))
        return {"ok": 0, "degraded": 4}.get(st["status"], 5)
    try:
        d = _load_assemble(Path(a.assemble), a.retrieved_at or now) if a.assemble else json.load(sys.stdin)
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    d["schema"] = "x_narrative_drop/1"
    d["news"] = [{k: v for k, v in n.items() if k not in ("summary", "hook", "disclaimer")} for n in d.get("news") or []]
    errs = XN.validate_drop(d)
    if errs:
        print("\n".join(errs), file=sys.stderr)
        return 2
    stamp = XN._aware(d["retrieved_at_utc"]).strftime("%Y%m%dT%H%M%SZ")
    out = XN.ROOT / a.as_of / f"drop_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(d, indent=1, sort_keys=True))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
