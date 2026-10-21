# Security and data-handling policy

## Scope
This is a personal research tool. It has **no trading, no broker connection and no credentials**. It uses only public data that needs no key.

## Secrets
- No secrets are needed. `config.local.env` (git-ignored) holds only the SEC User-Agent contact. See `.env.example`.
- `.gitignore` blocks `.env*` (except `.env.example`), `*.key`, `*.pem`, `*secret*`, `*token*`, `credentials*`, `personal/`, `portfolio_private/`, and database and log files.
- Before any publication, run `scripts/build_publication.py`. It applies the exclusions below and runs a regex sweep, plus gitleaks if it is installed. Last full scan: 2026-10-19 Lisbon, with gitleaks 8.21.2 (`git` history and `dir`) and detect-secrets 1.5.0. **No secrets were found.** The only findings were detect-secrets hex-entropy hits, which are sha256 hashes in hash-chained ledgers.

## Personal data
- Git author is `invest-agent-dev <dev@localhost.invalid>`, set in the local repo config only.
- The SEC User-Agent contact is a reserved `.invalid` placeholder.
- Docs refer to the owner by first name. No other personal data, portfolio or broker details are stored.

## Licence-restricted data
- Every source has a contract in `agent/core/contracts.py` with `allowed_storage`, `allowed_redistribution` and `allowed_ai_use`.
- Code refuses to store a source whose storage is forbidden, or whose storage is unverified unless an explicit override reason is recorded.
- Raw data and real-data analyses are **never** part of a publication. In particular, FRED (terms forbid storage, redistribution and AI use) and Yahoo, Stooq and Nasdaq (terms not read; redistribution assumed forbidden) are excluded. See `PUBLISH_PLAN.md` and `docs/adr/ADR-0001-fred-remediation.md`.

## Reporting
This is a private project with no external reporting channel. Raise issues with the owner directly.

## Credentials and settings (20 Oct 2026, t11u)

| Setting | Persistent home | How code reads it | Notes |
|---|---|---|---|
| `SEC_CONTACT_EMAIL` | box env file `~/.config/invest-agent/env` (dir 0700, file 0600, outside every repo) | `agent/common/settings.py`: process env first, then the box file | Contact address, not a secret, still kept out of git/publication (tests use `unittest@mail.org`). Only standalone scripts/studies load the file; the daily routine does not until the post-test-week switch (D-037). |
| `ALPHAVANTAGE_API_KEY` | platform secret store (submitted by Tiago through the secure secret field; exported into box processes) | same loader (process env; the box file is not used for this key and the key is NOT copied there) | Never printed/logged; `scripts/av_check.py` scrubs it from every output; `scripts/key_leak_check.py` reports paths/counts only. |

Incident note: an earlier Alpha Vantage key was pasted in chat (treated as exposed). Tiago was advised to rotate it and
submitted a new key through the secure secret field. We cannot confirm the old key was revoked — Tiago should revoke it
on Alpha Vantage's side if possible (support@alphavantage.co). The pasted key was neither used nor searched for.

Leak check 20 Oct 21:40 Lisbon (`reports/key_leak_check_20261020T2140.txt`): new key found only in the platform secret
store file (expected; not opened); 0 occurrences in invest-agent git history (all refs + reflog + stash); 0 in the
publication export. Persistence of the key across box restarts and its visibility inside routine-run processes are NOT
assumed: verify with `test -n "$ALPHAVANTAGE_API_KEY"` at the next routine run (the routine log already records set/unset).
