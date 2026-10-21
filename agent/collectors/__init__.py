"""Web collection subsystem (opt-in; added 2026-10-21).

NOT imported by the daily routine (scripts/daily_routine.sh and agent.daily). Run explicitly:
    .venv/bin/python -m agent.collectors list
    .venv/bin/python -m agent.collectors run <adapter> [--store DIR] [--limit N]

Layers (see docs/WEB_COLLECTION.md):
  policy.py      per-source licence/ToS record + gate (refuses unless status == "permitted")
  robots.py      RFC 9309 robots.txt matcher (wildcards, $, longest match), fail-closed on 5xx/network
  http.py        keep-alive session pool, per-host rate limiter, retries with exponential backoff + Retry-After,
                 conditional-GET disk cache only where the policy authorises storage
  fingerprint.py structural fingerprints (JSON key paths, XML tag paths, iCal property sets, HTML selectors)
  provenance.py  Record with provenance (source URL, collected UTC, published, reference period, method, licence, hashes)
  store.py       append-only vintage store: duplicates skipped, retroactive revisions kept as new vintages,
                 disappearances / format changes / validation failures logged as events
  base.py        Collector base class tying the above together
  adapters: sec_8k (EDGAR 8-K Item 2.02 EX-99.1 + earnings calendar), rss (ECB/Fed/BoE press RSS; IR RSS gated),
            calendars (Eurostat and BLS iCalendar release calendars)
Default store directory is OUTSIDE the repository (~/.local/share/invest-agent/collections or
$INVEST_AGENT_COLLECT_DIR) so collection never dirties the git tree."""
