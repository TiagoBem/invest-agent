#!/usr/bin/env python3
"""Build IEX HIST daily bars for a set of days (default: every month-end day available, oldest first).
Usage: iex_hist_build.py [--month-ends] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--days d1,d2] [--workers 2]"""
import argparse, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.prices import iex_hist as ih


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month-ends", action="store_true")
    ap.add_argument("--fridays", action="store_true")
    ap.add_argument("--from", dest="start", default="2016-12-01")
    ap.add_argument("--to", dest="end", default="2100-01-01")
    ap.add_argument("--days", default="")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--refresh-index", action="store_true")
    a = ap.parse_args()
    idx = ih.index(refresh=a.refresh_index)
    if a.days:
        days = a.days.split(",")
    else:
        days = set()
        if a.month_ends:
            days |= set(ih.month_end_days(idx))
        if a.fridays:
            from datetime import date
            allds = ih.available_days(idx)
            wk = {}
            for d in allds:
                y, m, dd = map(int, d.split("-")); iso = date(y, m, dd).isocalendar()
                wk[(iso[0], iso[1])] = d   # last available day of each ISO week
            days |= set(wk.values())
        days = sorted(d for d in days if a.start <= d <= a.end)
    todo = [d for d in days if not ih.bar_path(d).exists()]
    print(f"{len(days)} days requested, {len(todo)} to build", flush=True)

    def one(d):
        try:
            p = ih.build_day(d, idx); print("ok", d, p.stat().st_size, flush=True)
        except Exception as e:
            print("FAIL", d, str(e)[:200], flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, sorted(todo, reverse=False)))


if __name__ == "__main__":
    main()
