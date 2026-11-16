"""Point-in-time event calendars and news aggregates for the Brier questions (D-148).

Two outputs under ``<cache>/agg/`` (the cache is git-ignored):

``fomc_calendar.json``  ``{"schema": "hist_sim_fomc_calendar/1", "scheduled": [{"start", "decision", "label"}],
                        "unscheduled": [...], "source": ...}``. Parsed from the Federal Reserve Board pages
                        ``fomchistorical<YYYY>.htm`` (1990-2020) and ``fomccalendars.htm`` (2021 on). Only regular
                        (scheduled) meetings are used as features: the Board publishes the schedule well before the
                        year starts, so "a scheduled decision falls inside the forecast window" is known at the
                        made-day. Conference calls, notation votes and "(unscheduled)" meetings are kept for audit
                        and never used as a feature (they are not knowable in advance). A scheduled meeting that was
                        later cancelled (17-18 Mar 2020) stays scheduled: the schedule said so at the time.
                        Decision day = the last day of the meeting.

``gdelt_daily.json``    GDELT 1.0 reduced master file (``GDELT.MASTERREDUCEDV2.1979-2013.zip``, HTTPS from
                        data.gdeltproject.org; GDELT metadata-only use is approved in DATA_SOURCES_AND_LICENSES.md),
                        aggregated per event date from 1999: total events, Goldstein-weighted sum, conflict events
                        (QuadClass 3-4), material conflict (QuadClass 4), and the same for events with a US actor.
                        PIT audit: the reduced file has no DATEADDED column; it is a retrospective machine coding
                        (2013) of archived wire text, with event date = article date for the large majority of
                        rows. Publication is therefore set to event date + 1 day 00:00 UTC and features use event
                        dates strictly before the made-day (one extra day of lag). Source coverage grows over
                        time, so only ratios and trailing z-scores are used, never raw counts. Status:
                        `research_pit_assumption` (usable offline with this caveat; not live: the daily 1.0 files
                        after 2013-04 would be needed for a live channel).

No network access unless ``--fetch`` is given. Hosts are allowlisted here (Federal Reserve Board, GDELT over HTTPS).

Usage: python3 -m scripts.historical_sim.prepare_events [--fetch] [--gdelt-zip PATH | --gdelt-tsv PATH]
"""
from __future__ import annotations

import argparse
import html as _html
import json
import re
import subprocess
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

try:
    from .clock import CACHE
except ImportError:  # plain script
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.historical_sim.clock import CACHE  # type: ignore

FED_HIST = "https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm"
FED_CAL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
GDELT_REDUCED = "https://data.gdeltproject.org/events/GDELT.MASTERREDUCEDV2.1979-2013.zip"
GDELT_REDUCED_MD5 = "f6fcb7e955e35f93c9dae427c07b545d"  # data.gdeltproject.org/events/md5sums, read 2 Nov 2026
ALLOWED_HOSTS = frozenset({"www.federalreserve.gov", "data.gdeltproject.org"})
UA = "invest-agent research (point-in-time calendar build)"
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"), 1)}
MON3 = {k[:3]: v for k, v in MONTHS.items()}


def fetch(url: str, timeout: float = 60.0) -> bytes:
    host = urllib.request.urlparse(url).hostname or ""
    if host not in ALLOWED_HOSTS or not url.startswith("https://"):
        raise RuntimeError(f"refused {url}")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
        return r.read()


def _strip(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _span(year: int, month_txt: str, days_txt: str) -> tuple[str, str] | None:
    """('January', '27-28') or ('Apr/May', '30-1') or ('June 30-July 1') -> (start, end) ISO."""
    mparts = [MON3.get(m.strip()[:3].lower()) for m in month_txt.split("/")]
    if not mparts or any(m is None for m in mparts):
        return None
    nums = [int(x) for x in re.findall(r"\d+", days_txt)]
    if not nums:
        return None
    m0, m1 = mparts[0], mparts[-1]
    d0, d1 = nums[0], nums[-1]
    if len(mparts) == 1 and d1 < d0:
        return None
    y1 = year + 1 if m1 < m0 else year
    return date(year, m0, d0).isoformat(), date(y1, m1, d1).isoformat()


def parse_historical(text: str, year: int) -> tuple[list[dict], list[dict]]:
    sched, other = [], []
    for m in re.finditer(r"<h5[^>]*>(.*?)</h5>", text, re.S):
        label = _strip(m.group(1))
        g = re.match(r"([A-Za-z]+(?:/[A-Za-z]+)?)\s+(\d+)(?:\s*-\s*(?:([A-Za-z]+)\s+)?(\d+))?\s*(.*?)\s*-\s*(\d{4})$",
                     label)
        if not g or int(g.group(6)) != year:
            continue
        mon0, d0, mon1, d1, rest = g.group(1), g.group(2), g.group(3), g.group(4), g.group(5)
        months = mon0 + (("/" + mon1) if mon1 else "")
        days = d0 + (("-" + d1) if d1 else "")
        sp = _span(year, months, days)
        if not sp:
            continue
        row = {"start": sp[0], "decision": sp[1], "label": label}
        low = rest.lower()
        if low.startswith("meeting") and "unscheduled" not in low:
            sched.append(row)
        elif "(cancelled) meeting" in low or ("cancelled" in low and "meeting" in low):
            sched.append({**row, "cancelled": True})
        else:
            other.append(row)
    return sched, other


def parse_current(text: str) -> tuple[list[dict], list[dict]]:
    sched, other = [], []
    for blk in re.split(r"<h4[^>]*>", text)[1:]:
        yr = re.search(r"(\d{4}) FOMC Meetings", blk)
        if not yr:
            continue
        y = int(yr.group(1))
        for mon, days in re.findall(r"fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?"
                                    r"fomc-meeting__date[^>]*>([^<]+)<", blk, re.S):
            sp = _span(y, mon, days)
            if not sp:
                continue
            row = {"start": sp[0], "decision": sp[1], "label": f"{mon} {days.strip()} - {y}"}
            (other if ("notation" in days.lower() or "unscheduled" in days.lower()) else sched).append(row)
    return sched, other


def build_fomc(pages: dict) -> dict:
    """pages: {"hist": {year: html}, "current": html}."""
    sched, other = [], []
    for y, t in sorted((pages.get("hist") or {}).items()):
        s, o = parse_historical(t, int(y))
        sched += s
        other += o
    if pages.get("current"):
        s, o = parse_current(pages["current"])
        have = {r["decision"][:4] for r in sched}
        sched += [r for r in s if r["decision"][:4] not in have]
        other += [r for r in o if r["decision"][:4] not in have]
    sched.sort(key=lambda r: r["decision"])
    seen, uniq = set(), []
    for r in sched:
        if r["decision"] not in seen:
            seen.add(r["decision"])
            uniq.append(r)
    return {"schema": "hist_sim_fomc_calendar/1", "scheduled": uniq, "unscheduled": sorted(other, key=lambda r: r["decision"]),
            "source": "Federal Reserve Board, fomchistorical<YYYY>.htm and fomccalendars.htm",
            "pit_rule": "only scheduled meetings are features; the schedule is published before the year starts",
            "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def fetch_fomc(cache: Path, first: int = 1990, last_hist: int = 2020) -> dict:
    pages = {"hist": {y: fetch(FED_HIST.format(y=y)).decode("utf-8", "replace") for y in range(first, last_hist + 1)},
             "current": fetch(FED_CAL).decode("utf-8", "replace")}
    doc = build_fomc(pages)
    _write(cache / "agg" / "fomc_calendar.json", doc)
    return {"ok": bool(doc["scheduled"]), "n_scheduled": len(doc["scheduled"]), "n_other": len(doc["unscheduled"]),
            "first": doc["scheduled"][0]["decision"] if doc["scheduled"] else None,
            "last": doc["scheduled"][-1]["decision"] if doc["scheduled"] else None}


# ------------------------------------------------------------------ GDELT reduced master file
AWK = r"""BEGIN{FS="\t"} NR==1{next} $1<19990101{next}
{d=$1; ne=$5+0; q=$7; g=$8+0; tot[d]+=ne; gs[d]+=g*ne; if(q==3||q==4) cf[d]+=ne; if(q==4) mc[d]+=ne;
 us=(substr($2,1,3)=="USA"||substr($3,1,3)=="USA"); if(us){ut[d]+=ne; ug[d]+=g*ne; if(q==3||q==4) uc[d]+=ne}}
END{for(d in tot) printf "%s\t%d\t%.1f\t%d\t%d\t%d\t%.1f\t%d\n", d, tot[d], gs[d], cf[d], mc[d], ut[d], ug[d], uc[d]}"""
GCOLS = ("events", "goldstein_sum", "conflict", "material_conflict", "us_events", "us_goldstein_sum", "us_conflict")


def parse_gdelt_tsv(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        c = line.split("\t")
        if len(c) != 8 or len(c[0]) != 8 or not c[0].isdigit():
            continue
        d = f"{c[0][:4]}-{c[0][4:6]}-{c[0][6:]}"
        v = [float(x) for x in c[1:]]
        if v[0] <= 0:
            continue
        rows.append({"obs": d, **dict(zip(GCOLS, v))})
    rows.sort(key=lambda r: r["obs"])
    return rows


def gdelt_doc(rows: list[dict], src: str) -> dict:
    return {"schema": "hist_sim_gdelt_daily/1", "source": src, "rows": rows,
            "pit_rule": "publication = event date + 1 day 00:00 UTC; features use event dates strictly before the made-day",
            "pit_status": "research_pit_assumption (retrospective 2013 coding; no DATEADDED in the reduced file)",
            "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def aggregate_gdelt_zip(zip_path: Path) -> list[dict]:
    """Stream the 6.6 GB text through awk (stdlib python is ~10x slower on this file)."""
    p1 = subprocess.Popen(["unzip", "-p", str(zip_path)], stdout=subprocess.PIPE)
    out = subprocess.run(["awk", AWK], stdin=p1.stdout, capture_output=True, text=True, env={"LC_ALL": "C"},
                         check=True).stdout
    p1.wait()
    return parse_gdelt_tsv(out)


def _write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
    tmp.replace(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--fetch", action="store_true", help="fetch the FOMC calendar pages")
    ap.add_argument("--gdelt-zip", default=None)
    ap.add_argument("--gdelt-tsv", default=None, help="pre-aggregated awk output (same columns)")
    a = ap.parse_args(argv)
    cache = Path(a.cache or CACHE)
    rep = {}
    if a.fetch:
        rep["fomc"] = fetch_fomc(cache)
    if a.gdelt_tsv or a.gdelt_zip:
        rows = (parse_gdelt_tsv(Path(a.gdelt_tsv).read_text(encoding="utf-8")) if a.gdelt_tsv
                else aggregate_gdelt_zip(Path(a.gdelt_zip)))
        _write(cache / "agg" / "gdelt_daily.json", gdelt_doc(rows, "GDELT.MASTERREDUCEDV2.1979-2013.zip"))
        rep["gdelt"] = {"n": len(rows), "first": rows[0]["obs"] if rows else None, "last": rows[-1]["obs"] if rows else None}
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
