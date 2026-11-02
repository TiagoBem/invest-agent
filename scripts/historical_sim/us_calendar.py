"""Conservative US federal business-day calendar for publication times (D-141).

Used only to make historical publication times later-or-equal to the real ones. A day treated as closed when
the agency was in fact open makes a value visible one business day late (staler, never early). Covers the
federal holidays (observed rule), Christmas Eve, national days of mourning and weather closures that shut
federal offices, and the CFTC Commitments of Traders shutdown catch-up schedules published by the CFTC.
"""
from __future__ import annotations

from datetime import date, datetime, time as dtime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

from .sessions import _last_weekday, _nth_weekday, _observed

NY = ZoneInfo("America/New_York")

# Federal closures that are not standing holidays (national days of mourning, Hurricane Sandy).
EXTRA_CLOSED = frozenset({date(2004, 6, 11), date(2007, 1, 2), date(2012, 10, 29), date(2012, 10, 30),
                          date(2018, 12, 5), date(2025, 1, 9)})

# COT report date -> actual (or announced) release date after a lapse in appropriations.
# 2018-19: CFTC press release 7864-19 (29 Jan 2019); back on schedule 8 Mar 2019.
# 2025: CFTC press release 9147-25 (9 Dec 2025); back on schedule 29 Dec 2025.
COT_SHUTDOWN = {
    date(2018, 12, 24): date(2019, 2, 1), date(2018, 12, 31): date(2019, 2, 5), date(2019, 1, 8): date(2019, 2, 8),
    date(2019, 1, 15): date(2019, 2, 12), date(2019, 1, 22): date(2019, 2, 15), date(2019, 1, 29): date(2019, 2, 19),
    date(2019, 2, 5): date(2019, 2, 22), date(2019, 2, 12): date(2019, 2, 26), date(2019, 2, 19): date(2019, 3, 1),
    date(2019, 2, 26): date(2019, 3, 5),
    date(2025, 9, 30): date(2025, 11, 19), date(2025, 10, 7): date(2025, 11, 21), date(2025, 10, 14): date(2025, 11, 25),
    date(2025, 10, 21): date(2025, 12, 2), date(2025, 10, 28): date(2025, 12, 5), date(2025, 11, 4): date(2025, 12, 9),
    date(2025, 11, 10): date(2025, 12, 10), date(2025, 11, 18): date(2025, 12, 12), date(2025, 11, 25): date(2025, 12, 15),
    date(2025, 12, 2): date(2025, 12, 17), date(2025, 12, 9): date(2025, 12, 19), date(2025, 12, 16): date(2025, 12, 23),
}
# 2013: CFTC press release 6745-13 gives the first catch-up (25 Oct) and "back on schedule by the 8 Nov release";
# the exact dates in between are not on disk, so every delayed report is placed on 15 Nov 2013 (later, never earlier).
COT_2013 = (date(2013, 10, 1), date(2013, 11, 5), date(2013, 11, 15))


@lru_cache(maxsize=None)
def federal_closed(year: int) -> frozenset:
    days = {
        _observed(date(year, 1, 1)), _nth_weekday(year, 1, 0, 3), _nth_weekday(year, 2, 0, 3),
        _last_weekday(year, 5, 0), _observed(date(year, 7, 4)), _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 10, 0, 2), _observed(date(year, 11, 11)), _nth_weekday(year, 11, 3, 4),
        _observed(date(year, 12, 25)), date(year, 12, 24),
    }
    if year >= 2021:
        days.add(_observed(date(year, 6, 19)))
    days.add(_observed(date(year + 1, 1, 1)))  # 1 Jan on a Saturday is observed on 31 Dec
    days |= {d for d in EXTRA_CLOSED if d.year == year}
    return frozenset(d for d in days if d.year == year)


def is_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in federal_closed(d.year)


def next_business_day(d: date) -> date:
    n = d + timedelta(days=1)
    while not is_business_day(n):
        n += timedelta(days=1)
    return n


def nyfed_rate_pub(effective: str) -> str:
    """EFFR for business day D is published the next business day ~09:00 ET; 09:30 New York is used."""
    d = next_business_day(date.fromisoformat(effective))
    return datetime.combine(d, dtime(9, 30), NY).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def cot_release(report_date: date) -> str:
    """Friday 15:30 ET after the position date; the following Monday when a federal closure falls between the
    position date and that Friday; the published catch-up date after a lapse in appropriations."""
    if report_date in COT_SHUTDOWN:
        rel = COT_SHUTDOWN[report_date]
    elif COT_2013[0] <= report_date <= COT_2013[1]:
        rel = COT_2013[2]
    else:
        rel = report_date + timedelta(days=(4 - report_date.weekday()) % 7 or 7) if report_date.weekday() != 4 else report_date
        probe = report_date + timedelta(days=1)
        while probe <= rel:
            if probe.weekday() < 5 and not is_business_day(probe):
                rel = rel + timedelta(days=3)  # the Monday after
                break
            probe += timedelta(days=1)
    return datetime.combine(rel, dtime(15, 30), NY).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
