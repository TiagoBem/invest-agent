#!/usr/bin/env python3
"""Search for a secret's VALUE without ever printing it. The value comes from an env var (default
ALPHAVANTAGE_API_KEY; falls back to the box env file) and is passed to grep on stdin (not argv).

Scopes: /workspace, /home/box (binary caches skipped), git history of invest-agent (all refs + reflog, patches),
and publication exports (*.zip under scratch/pubcheck and exports/). Output: paths and counts only."""
import argparse
import io
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.common import settings  # noqa: E402

PLATFORM_STORE = "/home/box/sand-data/box-secrets.json"
SKIP_DIRS = [".venv", "__pycache__", "node_modules", ".cache", ".npm", ".cargo", ".rustup", "site-packages", ".git"]


def grep_paths(value: str, roots) -> list:
    hits = []
    for r in roots:
        if not Path(r).exists():
            continue
        cmd = ["grep", "-rlF", "--binary-files=without-match", "-f", "-"] + [f"--exclude-dir={d}" for d in SKIP_DIRS] + [str(r)]
        p = subprocess.run(cmd, input=value + "\n", capture_output=True, text=True)
        hits += [h for h in p.stdout.splitlines() if h]
    return sorted(set(hits))


def git_history_count(value: str, repo: Path) -> int:
    p = subprocess.run(["git", "-C", str(repo), "log", "-p", "--all", "--reflog", "--no-color"], capture_output=True)
    q = subprocess.run(["git", "-C", str(repo), "stash", "list", "-p"], capture_output=True)
    return (p.stdout + q.stdout).count(value.encode())


def export_hits(value: str, dirs) -> list:
    out = []
    for d in dirs:
        for z in Path(d).glob("**/*.zip") if Path(d).exists() else []:
            with zipfile.ZipFile(z) as f:
                n = sum(1 for m in f.namelist() if value.encode() in f.read(m))
            out.append((str(z), n))
    return out


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--env", default="ALPHAVANTAGE_API_KEY")
    a.add_argument("--roots", nargs="*", default=["/workspace", "/home/box"])
    x = a.parse_args(argv)
    value, origin = settings.get(x.env)
    if not value or len(value) < 8:
        print(f"{x.env}: not set or too short to search safely (origin={origin}); nothing checked")
        return 2
    files = grep_paths(value, x.roots)
    # legitimate homes: the box env file (if a value was put there) and the platform secret store, which is where the
    # secure secret field persists ALPHAVANTAGE_API_KEY (path reported only; never opened by this project)
    expected = {str(settings.path()), PLATFORM_STORE}
    unexpected = [f for f in files if f not in expected]
    hist = git_history_count(value, ROOT)
    ex = export_hits(value, [ROOT / "scratch" / "pubcheck", ROOT / "exports"])
    print(f"{x.env} (origin {origin}): files containing the value: {len(files)} (expected locations: "
          f"{sum(f in expected for f in files)} = {sorted(f for f in files if f in expected)}; unexpected: {len(unexpected)})")
    for f in unexpected:
        print("  UNEXPECTED:", f)
    print(f"git history occurrences (all refs + reflog + stash): {hist}")
    for z, n in ex:
        print(f"export {z}: members containing the value: {n}")
    return 1 if unexpected or hist or any(n for _, n in ex) else 0


if __name__ == "__main__":
    sys.exit(main())
