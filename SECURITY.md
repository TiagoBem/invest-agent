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
