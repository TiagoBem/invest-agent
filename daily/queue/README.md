# Host-session queue (daily runs)

Requests are written by `python -m agent daily`; the host session answers in `responses/<request_id>.json`.

Stale requests from 2026-10-20 (no response; superseded):
- `e535021f0f7d954e4e437ad9` (forecast_auditor): written BEFORE the proposal licence fix (commit after d985df9).
  It carries ECB-derived proposal values (EUR/USD interval, reference rate) although ECB AI use is not cleared.
  The host session read this request and did not answer it; no ECB-derived value was used in any answer.
  Kept for audit, not deleted.
- `d495189ca83251489456e1ff` (executive_synthesis): superseded after the auditor answer was revised (wording of one
  reason, to keep the report lint-clean) before the run completed.
