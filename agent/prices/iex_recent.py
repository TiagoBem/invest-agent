"""Fill IEX HIST daily bars forward from the last cached session. See iex_hist.ensure_recent."""
from __future__ import annotations

import argparse
import json
import sys

from .iex_hist import ensure_recent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build IEX HIST days after the last cached session. Does not store the pcap.")
    parser.add_argument("--through", required=True, help="as-of date; weekends step back to the last weekday")
    parser.add_argument("--fetch", action="store_true", help="download and build. Without this flag the gap is only printed.")
    args = parser.parse_args(argv)
    doc = ensure_recent(args.through, fetch=args.fetch)
    json.dump(doc, sys.stdout, indent=1)
    sys.stdout.write("\n")
    # 0 = up to date, 2 = a real error, 3 = only the newest session is not published yet (D-149)
    if doc.get("errors"):
        return 2
    return 3 if doc.get("pending") else 0


if __name__ == "__main__":
    sys.exit(main())
