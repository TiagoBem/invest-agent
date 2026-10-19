"""US Treasury daily par yield curve rates (CSV). Contract: us_treasury (CC0 per data.gov).

Time conventions (documented, conservative):
  observation_time = row date 17:00 America/New_York (after the closing bids the curve uses)
  publication_time = row date + 1 day 00:00 America/New_York (Treasury does not timestamp rows;
                     the following midnight is a conservative availability bound for backtests)
  effective_time   = observation_time
"""
import csv
import io
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import AdapterError
from ..core.observations import Observation

NY = ZoneInfo("America/New_York")
SOURCE_ID = "us_treasury"
TENORS = ["1 Mo", "1.5 Month", "2 Mo", "3 Mo", "4 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr"]


def url(year: int) -> str:
    return ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
            f"{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")


def series_id(tenor: str) -> str:
    return "UST:PAR:" + tenor.replace(" ", "")


def parse(b: bytes, snapshot_id: str | None = None, retrieval_time: str | None = None) -> list[Observation]:
    try:
        rows = list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
    except UnicodeDecodeError as e:
        raise AdapterError("Treasury CSV not UTF-8") from e
    if not rows or rows[0][0] != "Date" or "10 Yr" not in rows[0]:
        raise AdapterError(f"unexpected Treasury header {rows[:1]}")
    hdr = rows[0]
    unknown = [h for h in hdr[1:] if h not in TENORS]
    if unknown:
        raise AdapterError(f"unknown tenor columns {unknown}")
    out = []
    for r in rows[1:]:
        if not r or not r[0].strip():
            continue
        if len(r) != len(hdr):
            raise AdapterError(f"row length {len(r)} != header {len(hdr)}: {r[:2]}")
        try:
            d = datetime.strptime(r[0], "%m/%d/%Y").date()
        except ValueError as e:
            raise AdapterError(f"bad date {r[0]!r}") from e
        ot = datetime.combine(d, time(17, 0), NY).isoformat()
        pt = datetime.combine(d + timedelta(days=1), time(0, 0), NY).isoformat()
        for h, cell in zip(hdr[1:], r[1:]):
            cell = cell.strip()
            if cell in ("", "N/A"):
                v, why = None, f"blank cell in Treasury CSV ({h})"
            else:
                try:
                    v, why = float(cell), None
                except ValueError as e:
                    raise AdapterError(f"bad value {cell!r} for {h} on {r[0]}") from e
            out.append(Observation(series_id(h), "par_yield", v, "percent_pa", "USD", "daily",
                                   ot, pt, ot, retrieval_time, SOURCE_ID, snapshot_id, missing_reason=why))
    if not out:
        raise AdapterError("no Treasury rows")
    out.sort(key=lambda o: (o.series_id, o.observation_time))   # source is newest-first
    return out


def latest_on_or_before(obs: list[Observation], tenor: str, as_of_date: str) -> Observation | None:
    sid = series_id(tenor)
    cands = [o for o in obs if o.series_id == sid and o.value is not None and o.observation_time[:10] <= as_of_date]
    return max(cands, key=lambda o: o.observation_time) if cands else None
