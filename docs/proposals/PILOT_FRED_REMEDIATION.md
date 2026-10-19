# Proposal: FRED remediation for the pilot repo `/workspace/invest-research` (after 26 Oct 2026)

**Status:** PROPOSAL ONLY. Nothing in the pilot repo has been or will be changed until Tiago approves.

## Facts (read-only inspection, 2026-10-19 ~16:45 Lisbon)
- Pilot HEAD `4223a50`, clean working tree, no remote.
- `collector/config.py` defines source `fred_dgs10` (`fredgraph.csv?id=DGS10`, recent window). The routine stores gzip raw snapshots under `data/raw/<date>/` and commits them (`--git-commit`).
- Two FRED raw files were already in history at inspection: `data/raw/2026-10-18/20261018T233628Z_04a95bf8_fred_dgs10.csv.gz` and `…T233653Z_f39afec8_fred_dgs10.csv.gz`. Each daily run from 20 to 26 Oct adds one more.
- Test fixtures `tests/fixtures/fred_*.csv` exist (content not checked here; they may be synthetic).

## Why it matters
The FRED terms prohibit storing or archiving FRED content and using it in connection with AI systems (see `docs/adr/ADR-0001-fred-remediation.md`).

## Options (choose one per item)
**1. During the pilot (20–26 Oct)**
- 1a. *(recommended)* Change nothing. Pilot integrity was the agreed priority. Accept about 7 more small FRED snapshots, to be handled in step 3.
- 1b. Stop now: edit `default_sources()` to drop FRED. This breaks the 7-day comparability and touches pilot code mid-run. Not recommended.

**2. After 26 Oct: stop collecting**
- 2a. *(recommended)* Replace `fred_dgs10` with the US Treasury par yield curve CSV (CC0). The adapter and tests can be ported from invest-agent `agent/adapters/treasury.py`, with provenance noted.
- 2b. Remove the rate source entirely.

**3. After 26 Oct: stored FRED files**
- 3a. Keep them in history, delete from HEAD. Cheap, but the files stay in git objects.
- 3b. Rewrite the pilot history with `git filter-repo --path-glob 'data/raw/*/*fred_dgs10*' --invert-paths`. Every commit hash from the first data commit onward changes. The pilot ledger is a separate hash chain: its entries reference snapshot paths and hashes, so `evaluate_pilot.py` must be re-run and the ledger verified (it stays valid only if no ledger line changes; FRED entries would point to missing files and must be marked, not deleted). Back up first (`docs/BACKUP.md`).
- 3c. Archive the pilot repo as a tarball outside git, then do 3b. This keeps an offline record, but the offline record still contains FRED content, so it contradicts the purpose of 3b.

**Recommendation:** 1a → 2a → 3b. 3b needs explicit approval because it rewrites history. Do it after the pilot evaluation memo (27 Oct), so the evaluation uses the original data.

## Approvals needed from Tiago
1. Confirm option 1a (no change during the pilot).
2. Approve 2a: a pilot code change after 26 Oct.
3. Approve 3a or 3b, i.e. whether pilot history may be rewritten.
