"""Opt-in CLI. Never called by the daily routine.
  python -m agent.collectors list
  python -m agent.collectors run sec_8k_earnings --cik 320193 789019 [--since 2025-01-01] [--limit 4]
  python -m agent.collectors run fed_press_rss [--store DIR] [--cache-dir DIR]
  python -m agent.collectors earnings-calendar [--store DIR]"""
import argparse
import json
import sys

from agent.common import settings

from . import policy as P
from .registry import ADAPTERS
from .store import VintageStore, default_base


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m agent.collectors")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("run")
    r.add_argument("adapter", choices=sorted(ADAPTERS))
    r.add_argument("--store", default=None)
    r.add_argument("--cache-dir", default=None)
    r.add_argument("--cik", nargs="*", type=int, default=[])
    r.add_argument("--since", default="2025-01-01")
    r.add_argument("--limit", type=int, default=4)
    r.add_argument("--feed", nargs="*", default=None)
    c = sub.add_parser("earnings-calendar")
    c.add_argument("--store", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        for name, cls in sorted(ADAPTERS.items()):
            p = P.POLICIES[cls.source_id]
            print(f"{name:28s} source={p.source_id:28s} status={p.status:10s} storage={p.storage:13s} ai={p.ai_use}")
        return 0
    store = VintageStore(a.store or default_base())
    if a.cmd == "earnings-calendar":
        from .sec_8k import earnings_calendar
        print(json.dumps(earnings_calendar(store.records("sec_edgar")), indent=1))
        return 0
    settings.load(("SEC_CONTACT_EMAIL",))          # value exported to this process only; never printed
    cls = ADAPTERS[a.adapter]
    col = cls(store=store, cache_dir=a.cache_dir)
    kw = {}
    if a.adapter == "sec_8k_earnings":
        kw = {"ciks": a.cik, "since": a.since, "limit_per_cik": a.limit}
    elif a.feed:
        kw = {"feeds": a.feed}
    try:
        s = col.run(**kw)
    except P.PolicyRefused as e:
        print(json.dumps({"refused": str(e)})); return 2
    print(json.dumps(s, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
