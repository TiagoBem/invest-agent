#!/usr/bin/env bash
# Sync the private GitHub repo TiagoBem/invest-agent with the licence-gated export of local main (D-085, D-110).
# Usage (after every work session):
#   scripts/sync_github.sh                    # auto-commit completed daily-run outputs, build export, gates, push
#   scripts/sync_github.sh -m "detailed msg"  # additionally commit ALL other pending changes (git add -A) first;
#                                             only when no other worker has uncommitted work in this repo
#   scripts/sync_github.sh --dry-run          # everything except the push
# Refuses (exit != 0, nothing pushed) inside the 07:15-09:30 Lisbon quiet window, while a daily run holds its lock,
# if any gate fails (tests, docs consistency, licence/email/secret gates, gitleaks), if the remote is not private /
# not owned by user TiagoBem, or if the push would not be a fast-forward. Never force-pushes. Never prints tokens.
set -euo pipefail
cd "$(dirname "$0")/.."
# D-110: every commit (private + GitHub export) is authored by Tiago Bem with an explanatory subject.
# Prefer an already-configured identity; default email is the GitHub noreply form (no personal inbox in scripts).
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:-$(git config user.name 2>/dev/null || true)}"
export GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-$(git config user.email 2>/dev/null || true)}"
: "${GIT_AUTHOR_NAME:=Tiago Bem}"
: "${GIT_AUTHOR_EMAIL:=48319196+TiagoBem@users.noreply.github.com}"
export GIT_COMMITTER_NAME="${GIT_COMMITTER_NAME:-$GIT_AUTHOR_NAME}"
export GIT_COMMITTER_EMAIL="${GIT_COMMITTER_EMAIL:-$GIT_AUTHOR_EMAIL}"
if [ "$GIT_AUTHOR_NAME" != "Tiago Bem" ]; then
  echo "sync_github: REFUSED: git author name must be 'Tiago Bem' (D-110), got '$GIT_AUTHOR_NAME'" >&2
  exit 1
fi
git config user.name "$GIT_AUTHOR_NAME"
git config user.email "$GIT_AUTHOR_EMAIL"
MSG=""; DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    -m) MSG="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 64 ;;
  esac
done
die() { echo "sync_github: REFUSED: $*" >&2; exit 1; }
if [ ! -x .venv/bin/python ] && [ ! -x .venv/bin/python3 ]; then
  # D-170 (K21): 22 Nov 21:00 sync failed because a box restore had wiped .venv. One self-heal attempt.
  echo "sync_github: no .venv; running scripts/ensure_venv.sh" >&2
  scripts/ensure_venv.sh >&2 || true
fi
if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
elif [ -x .venv/bin/python3 ]; then
  PY=.venv/bin/python3
else
  die "no Python interpreter at .venv/bin/python or .venv/bin/python3"
fi

# 1. quiet window (Europe/Lisbon)
now=$(TZ=Europe/Lisbon date +%H%M)
if [ "$now" -ge 0715 ] && [ "$now" -lt 0930 ]; then die "quiet window 07:15-09:30 Lisbon (now $now)"; fi

# 2. no daily run in progress (flock held on daily/<date>/.lock, or wrapper process alive)
for lock in daily/*/.lock; do
  [ -e "$lock" ] || continue
  rc=0
  $PY - "$lock" <<'P' || rc=$?
import fcntl, sys
try:
    f = open(sys.argv[1])
    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit(1)
except Exception as e:
    print(e, file=sys.stderr)
    sys.exit(2)
P
  if [ "$rc" -eq 1 ]; then die "daily run lock held: $lock"
  elif [ "$rc" -ne 0 ]; then die "could not check daily run lock $lock (python exit $rc)"
  fi
done
if pgrep -f "scripts/daily_routine.sh" >/dev/null 2>&1; then die "daily_routine.sh is running"; fi

# 3. commit completed daily-run outputs (unchanged content), each day as its own commit
today=$(TZ=Europe/Lisbon date +%F)
for d in daily/20*/; do
  d=${d%/}; day=${d#daily/}
  [ -f "$d/manifest.json" ] || continue
  status=$($PY -c "import json,sys; print(json.load(open(sys.argv[1])).get('status',''))" "$d/manifest.json")
  if [ -n "$(git status --porcelain -- "$d")" ]; then
    if [ "$status" != "complete" ]; then echo "sync_github: skipping $d (status '$status', not complete)"; continue; fi
    git add -- "$d" daily/queue data/snapshots registry/registry.jsonl learning/learning.jsonl
    git commit -q -m "chore(daily): commit run outputs for $day" \
      -m "Outputs of scripts/daily_routine.sh for $day, committed byte-for-byte after the run reached status 'complete' (no active lock): report, bundle, inputs, refs, manifest, health, agent run, host-session queue files, pinned snapshots + manifest entries, registry and learning-log entries. Logs stay local (*.log ignored). Daily path code unchanged. Author Tiago Bem (D-110)."
    echo "sync_github: committed daily outputs for $day"
  fi
done

# 4. optional: commit all other pending work-session changes with a detailed message
if [ -n "$MSG" ]; then
  if [ -n "$(git status --porcelain)" ]; then git add -A && git commit -q -m "$MSG" && echo "sync_github: committed pending work"; fi
elif [ -n "$(git status --porcelain)" ]; then
  echo "sync_github: WARNING uncommitted changes are NOT published (export is built from HEAD):"; git status --short | head -20
fi

# 4b. regenerate the generated experiment ledger if the committed hypothesis registry moved ahead of it
# (works on the COMMITTED registry: generated from `git show HEAD:...`, so uncommitted parallel records are ignored)
if [ -z "$(git status --porcelain -- docs/EXPERIMENT_LEDGER.md)" ]; then
  git show HEAD:studies/hypotheses/registry.jsonl > /tmp/sync_github_registry.jsonl
  $PY scripts/docs_ledger.py --registry /tmp/sync_github_registry.jsonl >/dev/null
  if [ -n "$(git status --porcelain -- docs/EXPERIMENT_LEDGER.md)" ]; then
    git add docs/EXPERIMENT_LEDGER.md
    git commit -q -m "chore(docs): regenerate EXPERIMENT_LEDGER from registry" \
      -m "docs/EXPERIMENT_LEDGER.md is a pure function of studies/hypotheses/registry.jsonl (scripts/docs_ledger.py). The registry received new records since the ledger was last generated (registry head $(git log -1 --format=%h -- studies/hypotheses/registry.jsonl)); regenerated so tests/test_docs_consistency.py passes. Author Tiago Bem (D-110)."
    echo "sync_github: ledger regenerated and committed"
  fi
fi

# 5. gates on the committed private tree (clean worktree of HEAD, so parallel uncommitted work cannot interfere)
WT=$(mktemp -d /tmp/sync-github-wt-XXXXXX)
cleanup() { git worktree remove --force "$WT" >/dev/null 2>&1 || true; rm -rf "$WT"; }
trap cleanup EXIT
git worktree add -q --detach "$WT" HEAD
ABSPY="$(pwd)/$PY"
(cd "$WT" && "$ABSPY" -m unittest discover -s tests -t . >/tmp/sync_github_tests.log 2>&1) || { tail -20 /tmp/sync_github_tests.log; die "test suite failed (HEAD $(git rev-parse --short HEAD))"; }
(cd "$WT" && "$ABSPY" scripts/docs_ledger.py --check) || die "docs consistency at HEAD (run scripts/docs_ledger.py and commit)"

# 6. remote checks (one-shot credential helper; token read from env, never printed)
[ -n "${GITHUB_INVEST_AGENT_TOKEN:-}" ] || die "GITHUB_INVEST_AGENT_TOKEN not set"
check_remote() {
  curl -sf -H "Authorization: Bearer $GITHUB_INVEST_AGENT_TOKEN" https://api.github.com/repos/TiagoBem/invest-agent |
    $PY -c "import json,sys; r=json.load(sys.stdin); ok=r['private'] and r['owner']['login']=='TiagoBem' and r['owner']['type']=='User'; print('remote:', r['full_name'], 'private' if r['private'] else 'PUBLIC', r['owner']['type']); sys.exit(0 if ok else 1)"
}
check_remote || die "remote is not a private repo owned by user TiagoBem"
GITC=(git -c credential.helper= -c 'credential.helper=!f(){ echo username=x-access-token; echo "password=$GITHUB_INVEST_AGENT_TOKEN"; }; f')
"${GITC[@]}" fetch -q origin main
git merge-base --is-ancestor origin/main publish/main || die "origin/main is not an ancestor of local publish/main (diverged)"

# 7. build export (licence/redaction, email, secret-value, gitleaks, tests inside the export) + export commit
$PY scripts/build_publication.py --make-branch publish/main --out /tmp/invest-agent-exports | tee /tmp/sync_github_build.log
grep -q '^REFUSED' /tmp/sync_github_build.log && die "build_publication refused"
GL=$(command -v gitleaks || echo /workspace/tools/gitleaks)
"$GL" git --no-banner --config config/gitleaks.toml --log-opts="origin/main..publish/main" . >/dev/null 2>&1 || die "gitleaks found leaks in new export commits"
git merge-base --is-ancestor origin/main publish/main || die "not a fast-forward"
if [ "$(git rev-parse publish/main)" = "$(git rev-parse origin/main)" ]; then echo "sync_github: nothing new to push"; exit 0; fi
if [ "$DRY" = 1 ]; then echo "sync_github: dry run, not pushing $(git rev-parse --short publish/main)"; exit 0; fi

# 8. push (fast-forward only; the pre-push hook also refuses anything but publish/main -> main)
"${GITC[@]}" push origin publish/main:main
"${GITC[@]}" fetch -q origin main
[ "$(git rev-parse origin/main)" = "$(git rev-parse publish/main)" ] || die "remote HEAD mismatch after push"
check_remote || die "remote privacy check failed AFTER push: investigate now"
echo "sync_github: pushed $(git rev-parse --short publish/main) to TiagoBem/invest-agent main ($(TZ=Europe/Lisbon date '+%F %H:%M %Z'))"
