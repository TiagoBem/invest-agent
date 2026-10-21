"""Minimal RFC 5545 reader for release calendars: line unfolding, VEVENT properties, parameters, TZID-aware times."""
import datetime as dt
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TZ_ALIASES = {"US-Eastern": "America/New_York", "US/Eastern": "America/New_York", "Eastern Standard Time": "America/New_York"}


def unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text).splitlines()


def unescape(v):
    return v.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def parse_events(text):
    events, cur = [], None
    for line in unfold(text):
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT":
            if cur is not None:
                events.append(cur)
            cur = None
        elif cur is not None and ":" in line:
            head, val = line.split(":", 1)
            name, *params = head.split(";")
            cur[name.upper()] = {"value": unescape(val), "params": dict(p.split("=", 1) for p in params if "=" in p)}
    return events


def to_time(prop, default_tz=None):
    """-> (iso_string, kind) kind in {'date', 'datetime_utc', 'datetime_tz', 'floating'}"""
    if not prop:
        return None, None
    v, params = prop["value"], prop["params"]
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", v):
        return dt.date(int(v[:4]), int(v[4:6]), int(v[6:8])).isoformat(), "date"
    m = re.fullmatch(r"(\d{8})T(\d{6})(Z?)", v)
    if not m:
        return None, None
    d = dt.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    if m.group(3) == "Z":
        return d.replace(tzinfo=dt.timezone.utc).isoformat(), "datetime_utc"
    tz = params.get("TZID") or default_tz
    if tz:
        try:
            z = ZoneInfo(TZ_ALIASES.get(tz, tz))
        except (ZoneInfoNotFoundError, ValueError):
            return d.isoformat(), f"unknown_tz:{tz}"
        return d.replace(tzinfo=z).astimezone(dt.timezone.utc).isoformat(), "datetime_tz"
    return d.isoformat(), "floating"
