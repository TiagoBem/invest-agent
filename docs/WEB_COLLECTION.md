# Web collection subsystem (`agent/collectors/`) — 2026-10-21

The subsystem is **opt-in**:
- The daily routine (`scripts/daily_routine.sh`, `agent/daily`) does not import it. A test enforces this.
- Collected data goes to `$INVEST_AGENT_COLLECT_DIR`, default `~/.local/share/invest-agent/collections`, which is **outside the repository**, so a collection run never dirties the git tree.

```
.venv/bin/python -m agent.collectors list
.venv/bin/python -m agent.collectors run sec_8k_earnings --cik 320193 789019 --since 2025-06-01 --limit 4
.venv/bin/python -m agent.collectors run fed_press_rss | ecb_press_rss | boe_news_rss | bls_release_calendar | eurostat_release_calendar
.venv/bin/python -m agent.collectors earnings-calendar
```

## 1. Pipeline (every request)
1. **Policy gate** (`policy.py`). Each source has a reviewed `SourcePolicy` record in code, holding:
   - licence quote, terms URLs, date checked and evidence file;
   - status: `permitted`, `forbidden` or `unclear`;
   - allowed methods (`api_json`, `rss`, `ics`, `csv`, `html`) and hosts;
   - storage policy: `full`, `metadata_only` or `none`;
   - AI-use status, politeness interval and contact-UA flag.

   The collector **refuses before any network access** unless the status is `permitted`, the method and host are allowed, and the scheme is https. Redirect targets are re-gated.
2. **robots.txt gate** (`robots.py`, RFC 9309). It handles groups, `*` and `$` patterns, longest match wins, and Allow wins ties. Availability rules:
   - `404/410`: no restrictions.
   - `401/403`: disallow.
   - `5xx`, network error, or an HTML page served instead of robots.txt (outage pages): **disallow (fail closed)**.
3. **HTTP** (`http.py`):
   - keep-alive connection per host (session reuse);
   - per-host minimum interval (rate limit);
   - up to 4 attempts with exponential backoff and full jitter on 429/5xx/network errors;
   - `Retry-After` is honoured. If it exceeds 120 s the collector gives up and does not hammer the server.
   - gzip;
   - **conditional-GET disk cache only when the policy storage is `full`**. Metadata-only sources are never cached.
4. **Fingerprint** (`fingerprint.py`). This is the shape, not the values:
   - JSON key paths and types;
   - XML element paths;
   - iCalendar property names;
   - HTML selector presence (SEC index page).

   A changed fingerprint is logged as a `format_change` event with the added and removed paths.
5. **Parse, then validate.** Each adapter has its own `validate()`. Invalid records are logged as `validation_failure` events and **not stored**.
6. **Provenance** (`provenance.py`, enforced on every record):
   - `source_url`, `collected_at_utc`, `published_at`, `reference_period`;
   - `extraction_method`, `licence`, `content_hash` (canonical JSON SHA-256), `raw_sha256` (HTTP body);
   - `http_status`, `fingerprint`, adapter version, and the policy check date.
7. **Append-only vintage store** (`store.py`):
   - identical (key, hash) pairs are skipped as duplicates;
   - a changed payload for a known key is appended as a **new vintage** (`vintage` n+1, `supersedes` = old hash). This is how **retroactive revisions** are kept.
   - snapshot sources (calendars) log keys that **disappeared** (cancelled or moved releases);
   - `records.jsonl` is never rewritten. `state.json` is a rebuildable index. Writes take an fcntl lock.

## 2. Adapters

| Adapter | Source / endpoint | Method | Storage | Real fetch (21 Oct 2026, Lisbon) |
|---|---|---|---|---|
| `sec_8k_earnings` | `data.sec.gov/submissions/CIK##########.json` → `www.sec.gov/Archives/.../{acc}-index.htm` → EX-99.1 | api_json + html | full (SEC: public information) | **OK**: AAPL, MSFT, TSLA, 6 filings with Item 2.02, 0 rejected |
| `ecb_press_rss` | `www.ecb.europa.eu/rss/press.html` | rss | metadata only | **OK**: 15 items |
| `fed_press_rss` | `www.federalreserve.gov/feeds/press_all.xml` | rss | metadata only | **OK**: 20 items (robots.txt 404, so no restrictions) |
| `boe_news_rss` | `www.bankofengland.co.uk/rss/news` | rss | metadata only | **OK**: 50 items |
| `bls_release_calendar` | `www.bls.gov/schedule/news_release/bls.ics` | ics | full (public domain) | **OK**: 313 events 2025-01-03 → 2026-12-30. Second run: 313 duplicates skipped; ETag stored |
| `eurostat_release_calendar` | `ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=2` | ics | full (reuse authorised with source) | **Refused by the robots gate**: `ec.europa.eu/robots.txt` → 307 → `sorry.ec.europa.eu` (HTML). Parser validated on a real 3-event sample fixture |
| `ir_rss` | company IR feeds | rss | — | **Refused by policy** (`unclear`) before any request |

**SEC timestamps.** The exact acceptance time is taken from the filing index page ("Accepted 2026-07-30 16:30:28"). That value is EDGAR local time, America/New_York, and it matches the SGML `ACCEPTANCE-DATETIME 20260730163028`. It is converted to UTC with zoneinfo: 20:30:28Z.

The `acceptanceDateTime` in the submissions JSON (`2026-07-31T00:30:28.000Z`) is **not** the UTC instant: in all 6 live filings it was off by +4.0 h, the EDT offset. It is kept only for audit, as `submissions_acceptance_raw` and `submissions_json_offset_h`.

**Earnings and corporate-action calendars.** `earnings-calendar` lists realised release timestamps per issuer from the 8-K 2.02 vintages. It adds a next-release window estimated from the issuer's own cadence: median gap ±10 days, explicitly labelled `is_estimate`, with status `upcoming`, `in_window` or `overdue` (which signals missing data). No third-party forward calendar is used (see §3). Corporate actions from SEC filings are already covered by the existing SEC event datasets (commit c8d8a09).

User-Agent:
- SEC and BLS get the declared contact UA (`invest-agent/0.2 personal research <SEC_CONTACT_EMAIL>`, read from the box env file and never logged). They **fail closed** if it is unset.
- All other sources get `invest-agent/0.2 (personal non-commercial research)`.

## 3. Sources evaluated and rejected (or gated)

| Source | Decision | Reason |
|---|---|---|
| Company IR RSS (Q4/Notified-hosted IR sites, e.g. investor.inva.com, investors.novanta.com, investors.paycom.com) | **Gated (`unclear`)** | The RSS pages explain how to subscribe but state no usage terms, and site terms differ per issuer. The same press releases are filed as 8-K EX-99.1, which is permitted, so the SEC is used instead. |
| Third-party earnings calendars (Nasdaq.com, Yahoo, Zacks, Earnings Whispers, …) | **Not used** | Terms not reviewed in this pass, except Yahoo, whose terms (reviewed 20 Oct) forbid automated collection. Replaced by SEC-derived realised dates plus a labelled estimate. |
| Eurostat legacy `cache/RELEASE_CALENDAR/calendar_EN.ics` | Rejected | Returns 404. Replaced by the documented generator URL `/eurostat/o/calendars/eventsIcal`. |
| ECB SDMX API `data-api.ecb.europa.eu` from this box | Not used here | TLS EOF / unreachable from the box on 21 Oct. The ECB XML/ZIP reference-rate files on www.ecb.europa.eu work. |
| Full article text (news, GDELT, central-bank speeches) | Not collected | Project rule (no full article text). BoE terms are personal-use only. Only feed metadata is stored. |
| Yahoo / yfinance, Stooq | Rejected | Terms forbid automation / captcha (see DATA_SOURCES.md). |
| FRED | Rejected | Project rule (storage forbidden by its terms). |
| Anything behind login, paywall or CAPTCHA | Never | Rule: no bypassing of access controls. |

## 4. Tests
- `tests/test_collectors.py`: 29 synthetic tests, no network. They cover:
  - policy gate and refusal before network;
  - robots matching and availability rules;
  - retries, backoff and Retry-After;
  - rate limiter;
  - gzip, redirects and the conditional cache;
  - keep-alive reuse;
  - store duplicates, revisions, disappearances and append-only behaviour;
  - fingerprints and format changes;
  - provenance;
  - RSS/Atom parsing and metadata-only enforcement;
  - iCalendar time zones;
  - SEC index parsing, timestamps, guidance and fail-closed behaviour without a contact;
  - earnings calendar;
  - the opt-in guard.
- `tests/test_collectors_live.py`: one real fetch per adapter. It is **opt-in** (`INVEST_AGENT_LIVE_TESTS=1`) so the default suite stays offline. Last run: 6 OK + 1 skipped (Eurostat robots refusal). Log: `/workspace/research-notes/collector_realrun_2026-10-21/` (local, outside the repo).

## 5. Limits
- No scheduler. Running these collectors on a schedule is a later, owner-approved step after the test week.
- Guidance extraction is a keyword-plus-number sentence filter, not a structured parser.
- The fiscal-period regex can return partial periods (e.g. "Q3" without a year).
- RSS feeds have no history (forward collection only).
- The Eurostat calendar is date-only.
