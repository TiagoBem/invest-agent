# Test fixtures
- `fixture_data.py` (in `tests/`): synthetic company "TST", synthetic Yahoo-format chart, and synthetic FRED/Treasury-format CSVs. Values are invented for tests; they contain no third-party data.
- `assumptions_TST.json`: synthetic assumption set.
- `treasury_sample.csv`: first 5 rows of the US Treasury daily par yield curve CSV for 2026, fetched 2026-10-19. Source: U.S. Department of the Treasury (CC0 per data.gov). No endorsement implied.
- `ecb_sample.xml`: 3 days × 3 currencies from the ECB eurofxref 90-day file, fetched 2026-10-19. Source: European Central Bank. Reproduction is permitted provided the source is acknowledged; the rates are for information only.
