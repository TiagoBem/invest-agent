"""Write an X narrative drop for the DAC packet (D-122). Run by an agent session after the x connector reads.

    .venv/bin/python scripts/x_narrative_drop.py --as-of 2026-10-29 < drop.json
    .venv/bin/python scripts/x_narrative_drop.py --print-queries

stdin JSON: {"retrieved_at_utc": "...Z", "topics": {"fed": {"query": "...", "counts": [<connector data rows>]}, ...},
             "news": [{"id": "...", "name": "...", "url": "...", "updated_at": "...", "query": "..."}]}
summary/hook fields are dropped before writing. Exit 2 on validation errors."""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.adapters import x_narrative as XN


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    ap.add_argument("--print-queries", action="store_true")
    a = ap.parse_args(argv)
    if a.print_queries:
        print(json.dumps({"counts_queries": XN.TOPICS, "news_queries": XN.NEWS_QUERIES}, indent=1))
        return 0
    d = json.load(sys.stdin)
    d["schema"] = "x_narrative_drop/1"
    d["news"] = [{k: v for k, v in n.items() if k not in ("summary", "hook", "disclaimer")} for n in d.get("news") or []]
    errs = XN.validate_drop(d)
    if errs or not a.as_of:
        print("\n".join(errs or ["--as-of required"]), file=sys.stderr)
        return 2
    stamp = XN._aware(d["retrieved_at_utc"]).strftime("%Y%m%dT%H%M%SZ")
    out = XN.ROOT / a.as_of / f"drop_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(d, indent=1, sort_keys=True))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
