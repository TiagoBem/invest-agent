"""Point-in-time availability of COT reports.

Rule (CFTC Release Schedule page): reports are released at 15:30 US Eastern, usually on the Friday after the Tuesday
as-of date; "Federal holidays may delay release by one or two days". Encoded rule, checked against the published 2026
schedule in tests: if a federal holiday (or a special federal closure) falls after the as-of date and on/before that
Friday, the release moves to the next business day after the Friday (Monday; Tuesday if Monday is a holiday).
Known extraordinary delays (CFTC special announcements / press releases, evidence saved under
/workspace/data-cache/cftc/evidence/) override the rule with the LATER of the two dates:
  2013 shutdown (PR 6745-13): reports for 2013-10-01..2013-10-29 -> all treated as available 2013-11-08 (conservative;
       the catch-up was complete by that release);
  2018-19 shutdown (PR 7864-19): reports for 2018-12-24..2019-02-26 -> 2019-03-08 (conservative; catch-up published
       Tue/Fri from 2019-02-01);
  2023 ION incident (special announcements): exact new dates where announced, 2023-03-08 where not;
  2025 shutdown (special announcement 2025-12-09): published table of new dates (later of the two versions on the page).
Data before 2000-10 is NOT covered by this rule (older reports were published on other schedules) -> research starts
2001-01. Availability = release date 15:30 America/New_York, returned as a UTC ISO timestamp."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
SPECIAL_CLOSURES = {date(2001, 9, 11), date(2001, 9, 12), date(2004, 6, 11), date(2007, 1, 2), date(2012, 10, 29), date(2012, 10, 30),
                    date(2018, 12, 5), date(2018, 12, 24), date(2019, 12, 24), date(2020, 12, 24), date(2024, 12, 24), date(2025, 1, 9),
                    date(2025, 12, 24), date(2025, 12, 26)}
RANGE_OVERRIDES = [(date(2013, 10, 1), date(2013, 10, 29), date(2013, 11, 8)),
                   (date(2018, 12, 24), date(2019, 2, 26), date(2019, 3, 8))]
EXACT_OVERRIDES = {date(2023, 1, 31): date(2023, 2, 24), date(2023, 2, 7): date(2023, 3, 8), date(2023, 2, 14): date(2023, 3, 8),
                   date(2023, 2, 21): date(2023, 3, 10), date(2023, 2, 28): date(2023, 3, 14), date(2023, 3, 7): date(2023, 3, 16),
                   date(2023, 3, 14): date(2023, 3, 21)}
_2025 = [("09/30/2025", "11/19/2025"), ("10/07/2025", "11/21/2025"), ("10/14/2025", "11/25/2025"), ("10/21/2025", "12/02/2025"),
         ("10/28/2025", "12/05/2025"), ("11/04/2025", "12/09/2025"), ("11/10/2025", "12/12/2025"), ("11/18/2025", "12/16/2025"),
         ("11/25/2025", "12/19/2025"), ("12/02/2025", "12/23/2025"), ("12/09/2025", "12/30/2025"), ("12/16/2025", "01/06/2026"),
         ("12/23/2025", "01/09/2026"), ("12/30/2025", "01/13/2026"), ("01/06/2026", "01/16/2026"), ("01/13/2026", "01/20/2026")]
for a, b in _2025:
    EXACT_OVERRIDES[datetime.strptime(a, "%m/%d/%Y").date()] = datetime.strptime(b, "%m/%d/%Y").date()


def _nth(y, m, wd, n):
    d = date(y, m, 1)
    d += timedelta((wd - d.weekday()) % 7)
    return d + timedelta(7 * (n - 1))


def _last(y, m, wd):
    d = date(y, m + 1, 1) - timedelta(1) if m < 12 else date(y, 12, 31)
    return d - timedelta((d.weekday() - wd) % 7)


def _obs(d):
    return d - timedelta(1) if d.weekday() == 5 else d + timedelta(1) if d.weekday() == 6 else d


def federal_holidays(y):
    h = {_obs(date(y, 1, 1)), _nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _last(y, 5, 0), _obs(date(y, 7, 4)), _nth(y, 9, 0, 1),
         _nth(y, 10, 0, 2), _obs(date(y, 11, 11)), _nth(y, 11, 3, 4), _obs(date(y, 12, 25))}
    if y >= 2021:
        h.add(_obs(date(y, 6, 19)))
    h.add(_obs(date(y + 1, 1, 1)))            # Jan 1 on a Saturday is observed on Dec 31
    return {d for d in h if d.year == y}


def closed(d):
    return d.weekday() >= 5 or d in federal_holidays(d.year) or d in SPECIAL_CLOSURES


def release_date(as_of: date) -> date:
    fri = as_of + timedelta((4 - as_of.weekday()) % 7 or 7) if as_of.weekday() == 4 else as_of + timedelta((4 - as_of.weekday()) % 7)
    rel = fri
    if any(closed(as_of + timedelta(k)) and (as_of + timedelta(k)).weekday() < 5 for k in range(1, (fri - as_of).days + 1)):
        rel = fri + timedelta(1)
        while closed(rel):
            rel += timedelta(1)
    for a, b, r in RANGE_OVERRIDES:
        if a <= as_of <= b:
            rel = max(rel, r)
    if as_of in EXACT_OVERRIDES:
        rel = max(rel, EXACT_OVERRIDES[as_of])
    return rel


def available_utc(as_of) -> str:
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    dt = datetime.combine(release_date(as_of), time(15, 30), ET)
    return dt.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


# First publication of the disaggregated / TFF reports (CFTC Disaggregated Explanatory Notes; PR 5857-10; "About the COT
# Reports"): Disaggregated first published 2009-09-04 (22 markets; others 2009-12-04), history back to 2006-06-13 released
# 2009-10-20 / 2010-05-07; TFF first published 2010-07-23 (data 2010-07-20), history back to 2006 released 2010-12-03.
# Backcast history uses LATER trader classifications (CFTC keeps no classification history) -> flagged, not PIT-exact.
FIRST_PUBLICATION = {"tff": (date(2010, 7, 20), date(2010, 12, 3)), "disagg": (date(2009, 9, 1), date(2010, 5, 7))}


def available_utc_report(report: str, as_of) -> str:
    """available_utc with the first-publication rule for backcast disaggregated/TFF history (conservative later date)."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    fam = report.split("_")[0]
    rel = release_date(as_of)
    if fam in FIRST_PUBLICATION and as_of < FIRST_PUBLICATION[fam][0]:
        rel = max(rel, FIRST_PUBLICATION[fam][1])
    dt = datetime.combine(rel, time(15, 30), ET)
    return dt.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
