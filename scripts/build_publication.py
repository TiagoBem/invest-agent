"""Build a sanitised publication export of invest-agent WITHOUT touching local
history: takes the committed tree at a ref (default HEAD) via `git archive`,
removes excluded paths, checks for restricted data / personal data / secrets,
runs the test suite inside the export, and writes a ZIP plus a contents manifest.

Optional --make-branch BRANCH: first time, creates a LOCAL orphan branch (one
commit, no parent) with exactly the exported tree; later runs add one export
commit on top of the branch's previous tip (fast-forward; never parented on the
private history), or do nothing if the tree is unchanged. It never pushes and
never adds remotes.

Usage:
  .venv/bin/python scripts/build_publication.py [--ref HEAD] [--out /workspace/exports] [--make-branch publish/main]
"""
import argparse
import fnmatch
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Excluded from ANY publication (reason in PUBLISH_PLAN.md)
EXCLUDE = [
    "data/*",                         # raw snapshots + manifest (FRED/Yahoo/Stooq in history; even cleared data kept out by default)
    "analyses/*",                     # real AAPL analysis: contains Yahoo-derived prices and a FRED value
    "registry/*",                     # real analysis/forecast records: same derived values
    "config/assumptions_AAPL_v1.json",  # tied to the real analysis (hashed in the registry)
    "config/assumptions_AAPL_v2.json",  # tied to the real agent research record RES:AAPL:agent_research:v1
    "reports/*",                      # local test-run outputs with box paths
    "research/*",                     # real agent research runs, host-session queue and replay fixtures (real-data derived)
    "learning/*",                     # learning log of real forecasts/evaluations/memory (real-data derived)
    "daily/*",                        # real daily reports, manifests, queues
    "studies/*",                      # standalone studies: real snapshots (incl. GDELT headlines, G-09), queues, registries
    "scratch/*", "exports/*",
]
ALLOWED_EMAIL = re.compile(r"@(example\.invalid|localhost\.invalid)$")
# Public organisational contact addresses quoted from providers' own terms pages (not personal data).
PUBLIC_ORG_EMAILS = {"copyright@imf.org", "support@alphavantage.co", "premium@alphavantage.co"}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SECRET_PATTERNS = [re.compile(p) for p in (
    r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{36,}", r"github_pat_[A-Za-z0-9_]{50,}", r"xox[baprs]-[A-Za-z0-9-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"sk-[A-Za-z0-9]{32,}", r"(?i)(api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"]{8,}['\"]")]
FORBIDDEN_SUFFIX = (".gz", ".sqlite", ".sqlite3", ".db", ".log", ".pem", ".key")


def excluded(p: str) -> bool:
    return any(fnmatch.fnmatch(p, pat) for pat in EXCLUDE)


def sh(*a, cwd=REPO, check=True, **kw):
    return subprocess.run(list(a), cwd=cwd, check=check, capture_output=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--out", default="/workspace/exports")
    ap.add_argument("--make-branch", default=None)
    a = ap.parse_args()
    commit = sh("git", "rev-parse", a.ref).stdout.decode().strip()
    tar = sh("git", "archive", "--format=tar", commit).stdout
    tmp = Path(tempfile.mkdtemp(prefix="invest-agent-pub-"))
    root = tmp / "invest-agent"
    root.mkdir()
    kept, dropped = [], []
    with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            if excluded(m.name):
                dropped.append(m.name)
                continue
            dest = root / m.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(tf.extractfile(m).read())
            kept.append(m.name)
    problems = []
    for p in kept:
        if p.endswith(FORBIDDEN_SUFFIX):
            problems.append(f"forbidden file type: {p}")
        txt = (root / p).read_text("utf-8", errors="replace")
        for e in EMAIL.findall(txt):
            if not ALLOWED_EMAIL.search(e) and not e.startswith("@") and "unittest" not in e and e not in PUBLIC_ORG_EMAILS:
                problems.append(f"email {e} in {p}")
        for pat in SECRET_PATTERNS:
            if pat.search(txt):
                problems.append(f"secret-like pattern {pat.pattern} in {p}")
        if re.search(r"fred\.stlouisfed\.org/graph/fredgraph\.csv\?id=\w+.*\n\d{4}-\d{2}-\d{2},\d", txt):
            problems.append(f"FRED data content in {p}")
    gl = shutil.which("gitleaks") or ("/workspace/tools/gitleaks" if os.path.exists("/workspace/tools/gitleaks") else None)
    gitleaks = "not run (binary not found)"
    if gl:
        r = subprocess.run([gl, "dir", str(root), "--no-banner", "--exit-code", "1"], capture_output=True, text=True)
        gitleaks = "no leaks found" if r.returncode == 0 else "LEAKS FOUND"
        if r.returncode != 0:
            problems.append("gitleaks reported leaks")
    t = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=root,
                       capture_output=True, text=True)
    test_tail = (t.stderr.strip().splitlines() or ["?"])[-3:]
    if t.returncode != 0:
        problems.append("tests fail inside the export")
    lines = [f"invest-agent sanitised export", f"source commit: {commit}", f"built: {date.today().isoformat()}",
             f"gitleaks: {gitleaks}", f"tests: {' | '.join(test_tail)}", f"files kept: {len(kept)}", f"files excluded: {len(dropped)}", ""]
    for p in sorted(kept):
        lines.append(f"{hashlib.sha256((root / p).read_bytes()).hexdigest()}  {p}")
    lines += ["", "EXCLUDED:"] + [f"  {p}" for p in sorted(dropped)]
    (root / "PUBLICATION_MANIFEST.txt").write_text("\n".join(lines) + "\n")
    for d in root.rglob("__pycache__"):
        shutil.rmtree(d)
    if problems:
        print("REFUSED:\n  " + "\n  ".join(problems))
        shutil.rmtree(tmp)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    zp = out / f"invest-agent-sanitised-{date.today().isoformat()}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(root.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(tmp).as_posix())
    print(f"ZIP {zp} sha256 {hashlib.sha256(zp.read_bytes()).hexdigest()}")
    print("\n".join(lines[:8]))
    if a.make_branch:
        env = dict(os.environ, GIT_INDEX_FILE=str(tmp / "index"))
        sh("git", "--work-tree", str(root), "add", "-A", ".", env=env)
        tree = sh("git", "write-tree", env=env).stdout.decode().strip()
        prev = sh("git", "rev-parse", "--verify", "--quiet", f"refs/heads/{a.make_branch}", check=False).stdout.decode().strip()
        if prev:
            prev_tree = sh("git", "rev-parse", f"{prev}^{{tree}}").stdout.decode().strip()
            if prev_tree == tree:
                print(f"BRANCH {a.make_branch} unchanged at {prev} (identical tree)")
            else:
                # fast-forward update: new export commit on top of the previous export (never parented on private history)
                c = sh("git", "commit-tree", tree, "-p", prev, "-m", f"Sanitised export of {commit[:7]}").stdout.decode().strip()
                sh("git", "update-ref", f"refs/heads/{a.make_branch}", c, prev)
                print(f"BRANCH {a.make_branch} -> {c} (parent {prev[:7]}; local only, not pushed)")
        else:
            c = sh("git", "commit-tree", tree, "-m", f"Initial public snapshot (sanitised export of {commit[:7]})").stdout.decode().strip()
            sh("git", "branch", a.make_branch, c)
            print(f"BRANCH {a.make_branch} -> {c} (orphan, local only, not pushed)")
    shutil.rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
