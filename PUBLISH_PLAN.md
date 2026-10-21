# Publication plan (GitHub, personal account `TiagoBem`)

**Status: STANDING sync from 21 Oct 2026 (D-085, Tiago t16u).** First push 19 Oct; continuous updates via `scripts/sync_github.sh`. Historical note: first executed 2026-10-19 (approved by Tiago). The sanitised branch `publish/main` was pushed to `https://github.com/TiagoBem/invest-agent` (private, no licence) as remote branch `main`. Push used a one-shot credential helper reading a repo-scoped token from the environment; no credential is stored in git config, the remote URL or any file. The sections below are kept as the record of the plan.

## Box state (checked read-only 2026-10-19 ~16:40 Lisbon)
- `gh` is installed (`/usr/local/bin/gh`). `gh auth status` reports "not logged into any GitHub hosts".
- There is no `~/.gitconfig`, no `/etc/gitconfig` and no `~/.git-credentials`, so no credential helper is configured. There is no `~/.config/gh` and no `GH_*`/`GITHUB_*` environment variables.
- invest-agent has no remote. Its local identity is `invest-agent-dev <dev@localhost.invalid>`, set only in the repo config.

## Why the existing history must NOT be published as-is
Commit `86cbed9` added raw third-party data, and its blobs stay in history even if later deleted:

| Path in history | Source | Why it is excluded |
|---|---|---|
| `data/snapshots/fred_DGS10/…csv.gz` | FRED | Terms forbid storage, redistribution and AI use (ADR-0001) |
| `data/snapshots/yahoo_chart_AAPL/…json.gz` | Yahoo | Terms not read; consumer terms typically forbid redistribution |
| `data/snapshots/stooq_AAPL/…csv.gz` | Stooq | A bot-challenge page; terms not read |
| `analyses/AAPL/…` and `registry/registry.jsonl` | Derived | Contain Yahoo-derived prices and a FRED value |
| `data/snapshots/sec_*`, `us_treasury_*`, `ecb_*` | SEC / Treasury / ECB | Redistributable, but excluded by default (raw data does not belong in a code repo; size) |

Commit `3b7ef84` (Treasury/ECB snapshots + manifest) and `18743b0` (`config/assumptions_AAPL_v1.json`, tied to the registered analysis) also touch excluded paths.

## Recommended method: sanitised single-commit export (no history rewrite)
`scripts/build_publication.py` does the following:
1. Takes the **committed** tree at a ref (`git archive`), so uncommitted files can never leak.
2. Drops `data/*`, `analyses/*`, `registry/*`, `research/*`, `learning/*`, `daily/*`, `studies/*` (standalone studies: real snapshots incl. GDELT headlines, queues, registries), `config/assumptions_AAPL_v1.json`, `config/assumptions_AAPL_v2.json`, `reports/*`, `scratch/*` and `exports/*`.
3. Refuses the export if any of these checks fail:
   - forbidden file types (`.gz`, `.db`, `.sqlite`, `.log`, `.pem`, `.key`);
   - any email outside `@example.invalid` / `@localhost.invalid`;
   - secret-like patterns;
   - FRED CSV content;
   - gitleaks findings (if the binary is present);
   - failing tests run **inside the export**.
4. Writes `PUBLICATION_MANIFEST.txt` (sha256 of every file plus the exclusion list) and a ZIP.
5. Optionally (`--make-branch publish/main`) creates a **local orphan branch**: one commit, no parent, containing exactly that tree. Pushing only that branch publishes none of the old history.

Fallback ZIP: `/workspace/exports/invest-agent-sanitised-2026-10-19.zip`. Its sha256 and file list are in `PUBLICATION_MANIFEST.txt` inside the ZIP and in the final report.

### What would be published (file groups)
`agent/**` (code), `tests/**` (incl. synthetic fixtures, plus small real excerpts: the Treasury CSV, which is CC0, and the ECB XML, attributed), `scripts/*.py`, `docs/**`, `experiments/` (synthetic EXP-0001), `config/` except the AAPL assumptions, `README.md`, `SECURITY.md`, `PUBLISH_PLAN.md`, `PROJECT_STATUS.md`, `.gitignore`, `.env.example`. The exact list with hashes is in the manifest.

### Commits that would be published
**None of the existing 20+ local commits.** Only one new orphan commit, "Initial public snapshot (sanitised export of `<sha>`)". Local history stays intact and private.

## Steps when Tiago approves (the parent arranges auth; not done by me)
1. Tiago creates the empty private repo `TiagoBem/invest-agent` (Cursor cannot create repos) and decides on visibility (**private recommended**).
2. Tiago authorises a push method (e.g. `gh auth login` on the box, done by him, or a fine-grained token scoped to that one repo).
3. Run `.venv/bin/python scripts/build_publication.py --make-branch publish/main` and check the REFUSED/OK output.
4. `git remote add origin …` and `git push origin publish/main:main`. Only that branch is pushed.

## Branch strategy after publication
- `main` is protected by convention: changes arrive only through PRs from `feat/*` or `fix/*` branches, and the full test suite must pass, run locally (CI is a possible later addition; GitHub Actions minutes on private repos are free up to a quota, which is unverified for this account).
- Future publishes repeat the export, so new commits on the public `main` are export commits. Alternatively, once the private history is clean (after a decision on ADR-0001 option C), the normal history can be pushed.
- Never push `data/`, `analyses/` or `registry/` contents. They stay local (or in a separate private data store with its own licence review).

## Uncertain / decisions for Tiago
- Repo visibility (private vs public). Public would expose the owner's first name in docs, and the research focus.
- Whether to include the small real fixture excerpts (Treasury: CC0; ECB: attribution required, which `tests/fixtures/README.md` provides).
- Whether SEC/Treasury/ECB raw snapshots should ever be published (legally fine; practically not needed).
- The licence for the code itself is not chosen (no LICENSE file). Without one, the code is "all rights reserved" by default.

## Branch strategy (in force from 2026-10-19)
| Branch | Where | Content | Rule |
|---|---|---|---|
| `main` (local) | box only | Full private history, incl. raw data, real analyses, registry, test logs | **Never pushed.** Normal development (`feat/*`, `fix/*` merged locally after the full test suite passes) |
| `publish/main` (local) | box; tracks `origin/main` | Only sanitised export commits (first one is an orphan) | Updated **only** by `scripts/build_publication.py --make-branch publish/main` |
| `origin/main` | GitHub, private | = `publish/main` | Updated only with `git push origin publish/main:main` (fast-forward, no force, no tags, no other branches) |

Publishing an update:
1. Commit on local `main`; run the full test suite.
2. `.venv/bin/python scripts/build_publication.py --make-branch publish/main`: must print no `REFUSED`. It adds one export commit on top of `publish/main`.
3. `/workspace/tools/gitleaks git --log-opts=publish/main .` (or equivalent): no leaks.
4. Push `publish/main:main` with a one-shot credential helper (never a token in the URL or config).
5. Verify the remote tree against `PUBLICATION_MANIFEST.txt`.

Local safety guards (box only, not versioned):
- `remote.origin.push = refs/heads/publish/main:refs/heads/main`, so a plain `git push` can only push the sanitised branch.
- `.git/hooks/pre-push` refuses any ref other than `publish/main` → `main`, and refuses a `publish/main` that shares history with private `main`.

First publication: commit `66a58f7` (orphan, 76 files = 75 exported + `PUBLICATION_MANIFEST.txt`), built from private commit `84e9ed3`.
