"""NYSE session dates for the advanced daily clock.

A session is a weekday that is not an NYSE full-day holiday and not one of the
extraordinary full closures listed below. Early closes are sessions: the market
was open. This is a coded calendar, not a vendor feed. It does not invent prices.

Extraordinary full closures (not recurring holidays):
  2001-09-11 .. 2001-09-14  attacks; reopened 2001-09-17
  2004-06-11                Reagan funeral
  2007-01-02                Ford funeral (New Year's was the Monday)
  2012-10-29 .. 2012-10-30  Hurricane Sandy
  2018-12-05                George H. W. Bush funeral
  2025-01-09                Carter funeral
Juneteenth is an NYSE closure from 2022 (the 2021 federal observance was not an
NYSE close). Weekend observance follows the exchange: Saturday → Friday, Sunday → Monday.
"""
from __future__ import annotations

from datetime import date, timedelta

# Full-day closures that are not on the recurring holiday list.
NYSE_FULL_CLOSURES = frozenset({
    date(2001, 9, 11), date(2001, 9, 12), date(2001, 9, 13), date(2001, 9, 14),
    date(2004, 6, 11),
    date(2007, 1, 2),
    date(2012, 10, 29), date(2012, 10, 30),
    date(2018, 12, 5),
    date(2025, 1, 9),
})

_HOLIDAYS: dict[int, frozenset] = {}


def easter_sunday(year: int) -> date:
    """Gregorian computus. Good Friday is two days earlier."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(days=7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    d = date(year + 1, 1, 1) - timedelta(days=1) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def nyse_holidays(year: int) -> frozenset:
    hit = _HOLIDAYS.get(year)
    if hit is not None:
        return hit
    days = {
        _observed(date(year, 1, 1)),
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        easter_sunday(year) - timedelta(days=2),
        _last_weekday(year, 5, 0),
        _observed(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4),
        _observed(date(year, 12, 25)),
    }
    if year >= 2022:
        days.add(_observed(date(year, 6, 19)))
    new_year = _observed(date(year + 1, 1, 1))
    if new_year.year == year:
        days.add(new_year)
    hit = frozenset(d for d in days if d.year == year)
    _HOLIDAYS[year] = hit
    return hit


def is_nyse_session(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    if d in NYSE_FULL_CLOSURES:
        return False
    if d in nyse_holidays(d.year):
        return False
    return True


def first_session_on_or_after(d: date) -> date:
    while not is_nyse_session(d):
        d += timedelta(days=1)
        if d.year > 2100:
            raise RuntimeError("no NYSE session in range")
    return d


def next_session(d: date) -> date:
    return first_session_on_or_after(d + timedelta(days=1))


def iter_trading_days(start: date, target: date):
    """NYSE sessions from start through target, inclusive. Yields nothing if start is after target."""
    if start > target:
        return
    d = first_session_on_or_after(start)
    while d <= target:
        yield d
        d = next_session(d)


def trading_day_count(start: date, target: date) -> int:
    return sum(1 for _ in iter_trading_days(start, target))
