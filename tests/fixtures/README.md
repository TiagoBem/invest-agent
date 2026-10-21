# Test fixtures
- `fixture_data.py` (in `tests/`): synthetic company "TST", synthetic Yahoo-format chart, and synthetic FRED/Treasury-format CSVs. Values are invented for tests; they contain no third-party data.
- `assumptions_TST.json`: synthetic assumption set.
- `treasury_sample.csv`: first 5 rows of the US Treasury daily par yield curve CSV for 2026, fetched 2026-10-19. Source: U.S. Department of the Treasury (CC0 per data.gov). No endorsement implied.
- `ecb_sample.xml`: 3 days × 3 currencies from the ECB eurofxref 90-day file, fetched 2026-10-19. Source: European Central Bank. Reproduction is permitted provided the source is acknowledged; the rates are for information only.
- `eurostat_calendar_sample.ics`: first 3 VEVENTs (euro-indicator releases, January 2025) of the Eurostat release calendar iCalendar export `https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=2`, fetched 2026-10-21 01:13 Europe/Lisbon (header trimmed; the VTIMEZONE block was removed; UID host parts redacted to `@example.invalid`, local parts kept so UIDs stay unique). Source: Eurostat. Reuse is authorised provided the source is acknowledged (Eurostat copyright notice).
