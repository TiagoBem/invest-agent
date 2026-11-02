"""Official release calendars via their documented iCalendar exports.
  Eurostat: https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=<0-9>&category=<0-11>
            (URL built by the 'Copy calendar URL' generator on /eurostat/web/main/subscribe/ics.format;
             category 2 = 'Euro indicator release'). Events are DATE-only (no clock time published in the feed).
  BLS:      https://www.bls.gov/schedule/news_release/bls.ics (TZID US-Eastern -> America/New_York)
  BEA:      https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics (DTSTART in UTC; D-139)
Each run is a complete SNAPSHOT: rescheduled releases appear as revisions (same UID, new date) and cancelled ones as
'disappeared' events in the vintage store."""
import datetime as dt

from .base import Collector, ValidationFailed
from .fingerprint import ics_fp
from .ics import parse_events, to_time


class ICSCalendar(Collector):
    URL = ""
    SNAPSHOT_SCOPE = "calendar"

    def collect(self, url=None, **kw):
        url = url or self.URL
        r = self.fetch(url, "ics", accept="text/calendar, text/plain")
        text = r.body.decode("utf-8", "replace")
        if "BEGIN:VCALENDAR" not in text[:2000]:
            raise ValidationFailed(f"{url}: not an iCalendar document")
        evs = parse_events(text)
        if not evs:
            raise ValidationFailed(f"{url}: calendar has no VEVENTs (format change?)")
        fp = self.check_format(url, ics_fp(evs))
        out = []
        for e in evs:
            start, kind = to_time(e.get("DTSTART"))
            payload = {"uid": e.get("UID", {}).get("value"), "summary": e.get("SUMMARY", {}).get("value", "").strip(),
                       "start": start, "start_kind": kind,
                       "categories": e.get("CATEGORIES", {}).get("value"),
                       **self.extra(e)}
            out.append(self.record(payload["uid"] or f"{payload['summary']}|{start}", payload, url, r, fp,
                                   "ics:vevent", published_at=None, reference_period=None,
                                   flags=[] if kind in ("date", "datetime_tz", "datetime_utc") else [f"time:{kind}"]))
        return out

    def extra(self, e):
        return {}

    def validate(self, p):
        errs = []
        if not p.get("summary"):
            errs.append("empty summary")
        if not p.get("start"):
            errs.append("missing/unparseable DTSTART")
        elif p["start_kind"] not in ("date", "datetime_tz", "datetime_utc"):
            errs.append(f"ambiguous time ({p['start_kind']})")
        else:
            y = int(p["start"][:4])
            if not 1990 <= y <= dt.date.today().year + 3:
                errs.append(f"implausible year {y}")
        return errs


class EurostatReleaseCalendar(ICSCalendar):
    source_id = "eurostat_release_calendar"
    URL = "https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=2"   # euro-indicator releases

    def extra(self, e):
        return {"theme": e.get("X-THEME", {}).get("value"), "release_types": e.get("X-CATEGORY", {}).get("value")}


class BLSReleaseCalendar(ICSCalendar):
    source_id = "bls_release_calendar"
    URL = "https://www.bls.gov/schedule/news_release/bls.ics"


class BEAReleaseCalendar(ICSCalendar):
    """BEA news-release schedule (GDP, Personal Income and Outlays / PCE, trade, ...). Public domain (U.S. federal
    work); BEA asks for citation. D-139 replaces the packet's 'no BEA calendar adapter' gap."""
    source_id = "bea_release_calendar"
    URL = "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics"
