# ADR-0001: Replace FRED with the US Treasury par yield curve; stop storing FRED content

- **Status:** Accepted for invest-agent (code change done 2026-10-19, commit `d88257a`). Purging historical FRED files is **pending Tiago's decision**. Pilot changes are **proposed only** (`docs/proposals/PILOT_FRED_REMEDIATION.md`).
- **Date:** 2026-10-19 (Europe/Lisbon)

## Context
The FRED terms (https://fred.stlouisfed.org/legal/, read 2026-10-19) prohibit:
- storing, caching or archiving FRED content, or incorporating it into a database or archive;
- using FRED content "in connection with" the development or training of software, ML or AI systems, including LLMs.

invest-agent stored one FRED DGS10 CSV snapshot. It was committed in `86cbed9`: `data/snapshots/fred_DGS10/20261019T104235Z_0d5244a1d747.csv.gz`, recorded in `data/snapshots/manifest.jsonl`. The DGS10 value used (5.10%, 2026-10-15) also appears in the registered analysis `ANL:AAPL:fundamental:v1` (`analyses/`, `registry/`). The pilot repo stores FRED snapshots daily.

## Decision
1. **Risk-free source:** the US Treasury daily par yield curve CSV, 10 Yr point (`agent/adapters/treasury.py`). Licence: CC0 / public domain per the data.gov catalogue entry. Tested: it equals DGS10 on 2026-10-15 (5.10). DGS10 is a CMT series derived from the same Treasury curve.
2. **FRED contract:** `allowed_storage = allowed_redistribution = allowed_ai_use = False` in `agent/core/contracts.py`. `SnapshotStore` raises `LicenceError` **before any network call** for `fred:*` keys. This is tested (`test_snapshot_store_refuses_fred_before_network`), and an override reason cannot unlock a False permission.
3. **No FRED cross-check:** FRED is not used even transiently. The AI-use clause makes "non-stored use" doubtful too. The Fed Board H.15 download remains a possible independent cross-check; its terms have not been read yet.
4. **Legacy reproducibility:** the pipeline can still *read* the already-stored legacy FRED snapshot when re-analysing `ANL:AAPL:fundamental:v1` with pinned snapshot ids. This happens only in tests, and only so the registered core hash stays reproducible. No new FRED bytes are fetched or written.
5. **History:** no files are deleted and no history is rewritten without Tiago's approval. Publication uses a sanitised export that excludes `data/`, `analyses/` and `registry/` (`PUBLISH_PLAN.md`), so FRED content is never published.

## Options for the stored legacy FRED file (Tiago decides)
| Option | Effect | Cost / risk |
|---|---|---|
| A. Keep, local only (current) | Reproducibility test keeps working | The file stays stored locally, which conflicts with the "store/archive" clause. Small, but real. |
| B. Delete the working-tree file in a new commit; keep history | Stops presence in HEAD | It remains in git objects. The reproducibility test must skip for v1. |
| C. Rewrite local history (`git filter-repo`) to drop the FRED files, then re-register v1 as v2 on a Treasury rate | Full removal | Changes every commit hash after `86cbed9`, and the registry entries' `code_git_commit` references become dangling. **Destructive; needs explicit approval.** |

**Recommendation:** C if Tiago wants strict compliance; otherwise B. Either way, do it **after** 26 Oct so that only one repo changes during the pilot. Then register a Treasury-based AAPL analysis as a new version superseding v1.

## Consequences
- Methodology is now `m0.2.0`: same formulas, different risk-free source.
- Treasury's latest 10y value is about one day fresher than DGS10.
- Treasury does not timestamp rows. Publication time is set conservatively to the next midnight in New York.
