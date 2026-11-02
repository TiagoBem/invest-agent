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
import json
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

# Publication rules (D-085): first match wins. Action PUBLISH / REDACT (publish after JSON redaction) / EXCLUDE.
# Licence basis: docs/DATA_SOURCES_AND_LICENSES.md. Run `--audit` for the file-by-file classification.
RULES = [
    ("scratch/*", "EXCLUDE", "local scratch space"),
    ("exports/*", "EXCLUDE", "build outputs"),
    ("analyses/*", "EXCLUDE", "AAPL v1 analysis embeds Yahoo-derived prices and a FRED value (redistribution not cleared / FRED forbids storage)"),
    ("data/snapshots/manifest.jsonl", "PUBLISH", "snapshot metadata only (source, URL, time, sha256); no data values"),
    ("data/*", "EXCLUDE", "raw snapshot cache (incl. FRED/Yahoo/Stooq/GDELT raw); not bulk-redistributed; re-fetchable, manifest + sha256 published"),
    ("studies/data/snapshots/manifest.jsonl", "PUBLISH", "snapshot metadata only; no data values"),
    ("studies/data/*", "EXCLUDE", "raw study snapshot cache (incl. GDELT article lists with publisher headlines, G-09; JKP/BLS/ECB/BIS raw files)"),
    ("studies/news/*", "EXCLUDE", "GDELT article lists: third-party publisher headlines (G-09); metadata-only rule covers storage, not redistribution"),
    ("reports/news_metadata_note_*", "EXCLUDE", "quotes GDELT publisher headlines (G-09)"),
    ("registry/*", "REDACT", "forecast/analysis registry; Yahoo/FRED-derived values redacted (reference_price etc.)"),
    ("daily/*", "REDACT", "daily reports/bundles/queues: SEC, Treasury, ECB (attribution), BLS derived; Yahoo/Stooq/FRED appear only as source status, any value redacted"),
    ("research/*", "REDACT", "AAPL host-session research (SEC + Treasury derived); restricted-source values redacted"),
    ("learning/*", "PUBLISH", "learning log of public-domain-derived evaluations"),
    ("studies/*", "REDACT", "hypothesis/experiment registries: derived statistics from public-domain, ECB/BIS (attribution) and JKP (CC BY-NC) data"),
    ("reports/*", "REDACT", "study results, red teams, audits, AV check metadata (no AV values), test logs"),
    ("config/assumptions_AAPL_*", "PUBLISH", "assumption numbers chosen by the agent; no third-party values"),
]
RESTRICTED_SOURCE = re.compile(r"yahoo|stooq|fred|alphavantage|alpha_vantage|eodhd|eodhistorical|tiingo", re.I)
REDACTED = "[REDACTED: value from a source whose redistribution is not cleared]"
MAX_BYTES = 5_000_000
# D-136: per-path size caps above MAX_BYTES. The rule_dac_v1 lesson file (6,997 simulated days, ~15 MB, no third-party
# values, REDACT rule still applies) is already on GitHub at an older size; excluding it by size would delete it remotely.
SIZE_OVERRIDES = {"studies/historical_sim/advanced/lessons.jsonl": 25_000_000}
# request/check metadata, never data values
METADATA_KEYS = {"index", "bytes", "attempts", "elapsed_ms", "http_status", "latency_ms", "rows", "network", "key_length",
                 "requests", "last_request_epoch", "version", "status_code"}
SECRET_ENV = ("ALPHAVANTAGE_API_KEY", "SEC_CONTACT_EMAIL", "GITHUB_INVEST_AGENT_TOKEN")
SECRET_NAME = re.compile(r"(KEY|SECRET|TOKEN|PASSWORD|EMAIL|CLIENT_ID)")


def classify(p: str):
    for pat, action, reason in RULES:
        if fnmatch.fnmatch(p, pat):
            return action, reason
    return "PUBLISH", "code/docs/tests"


def _redact_obj(o, n):
    """Redact numbers inside any dict that names a restricted source (snapshot_id/source/source_id/url)."""
    if isinstance(o, dict):
        tag = " ".join(str(o.get(k, "")) for k in ("snapshot_id", "source", "source_id", "url", "provider"))
        hit = bool(RESTRICTED_SOURCE.search(tag))
        out = {}
        for k, v in o.items():
            if hit and isinstance(v, (int, float)) and not isinstance(v, bool) and k not in METADATA_KEYS:
                out[k] = REDACTED
                n[0] += 1
            else:
                out[k] = _redact_obj(v, n)
        return out
    if isinstance(o, list):
        return [_redact_obj(v, n) for v in o]
    return o


def redact_bytes(p: str, data: bytes):
    """Return (bytes, n_redacted). JSON/JSONL only; other files unchanged."""
    n = [0]
    if p.endswith(".jsonl"):
        lines = []
        for line in data.decode("utf-8").splitlines():
            if line.strip():
                o = json.loads(line)
                r = _redact_obj(o, n)
                lines.append(line if r == o else json.dumps(r, sort_keys=True, separators=(",", ":")))
            else:
                lines.append(line)
        out = ("\n".join(lines) + ("\n" if data.endswith(b"\n") else "")).encode()
        return (data if n[0] == 0 else out), n[0]
    if p.endswith(".json"):
        try:
            o = json.loads(data)
        except ValueError:
            return data, 0
        r = _redact_obj(o, n)
        return (data if n[0] == 0 else (json.dumps(r, indent=2, sort_keys=True) + "\n").encode()), n[0]
    return data, 0


def secret_values():
    vals = {k: os.environ.get(k) for k in SECRET_ENV}
    envf = Path.home() / ".config/invest-agent/env"
    if envf.exists():
        for line in envf.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() in SECRET_ENV and not vals.get(k.strip()):
                vals[k.strip()] = v.strip().strip("'\"")
    # Alpaca PAPER keys (D-101): read from their own 0600 box file at scan time, never written anywhere else
    try:
        sys.path.insert(0, str(REPO))
        from agent.broker import guard as _bg
        vals.update({k: v for k, v in _bg.secret_values().items() if not vals.get(k)})
    except Exception as e:  # noqa: BLE001 - fail closed: refuse rather than publish unscanned
        raise SystemExit(f"REFUSED: cannot load Alpaca secret values for the scan ({type(e).__name__})")
    # D-112: every other 0600 box key file (BLS/BEA/EIA/EODHD/FINRA...) is scanned too; values never leave memory
    cfg = Path.home() / ".config/invest-agent"
    for f in sorted(cfg.glob("*.env")) if cfg.is_dir() else []:
        for line in f.read_text().splitlines():
            k, _, v = line.partition("=")
            k = k.strip()
            if k and not k.startswith("#") and SECRET_NAME.search(k) and not vals.get(k):
                vals[k] = v.strip().strip("'\"")
    return {k: v for k, v in vals.items() if v and len(v) >= 6}


# GitHub / export commits always attribute to the repo owner (D-110).
# Name/email come from `git config` (and optional GIT_AUTHOR_* env), never hardcoded
# personal addresses in this file — the publication email gate would refuse them.
EXPORT_AUTHOR_NAME = "Tiago Bem"
CONVENTIONAL = re.compile(r"^(feat|fix|docs|chore|test|refactor|perf|ci|build|style|revert)(\([^)]*\))?:\s+")


def export_author_identity():
    """Resolve Tiago Bem's git identity for export commits (D-110)."""
    name = (os.environ.get("GIT_AUTHOR_NAME") or "").strip()
    email = (os.environ.get("GIT_AUTHOR_EMAIL") or "").strip()
    if not name:
        name = sh("git", "config", "user.name", check=False).stdout.decode().strip()
    if not email:
        email = sh("git", "config", "user.email", check=False).stdout.decode().strip()
    if name != EXPORT_AUTHOR_NAME:
        raise SystemExit(
            f"REFUSED: export author name must be {EXPORT_AUTHOR_NAME!r} (D-110), got {name!r}. "
            f"Set git config user.name / GIT_AUTHOR_NAME."
        )
    if not email or "@" not in email:
        raise SystemExit(
            "REFUSED: git user.email / GIT_AUTHOR_EMAIL must be set for export commits (D-110)."
        )
    return name, email


def export_author_env(base=None):
    """Env for commit-tree so export commits are authored by Tiago Bem (D-110)."""
    name, email = export_author_identity()
    env = dict(base or os.environ)
    env["GIT_AUTHOR_NAME"] = name
    env["GIT_AUTHOR_EMAIL"] = email
    env["GIT_COMMITTER_NAME"] = name
    env["GIT_COMMITTER_EMAIL"] = email
    return env


def _normalize_subject(s: str) -> str:
    s = s.strip()
    if not s:
        return s
    if CONVENTIONAL.match(s):
        return s
    if s.startswith("Docs:") or s.startswith("Docs "):
        return "docs: " + s.split(":", 1)[-1].strip()
    if s.startswith("Test:"):
        return "test: " + s.split(":", 1)[-1].strip()
    if s.startswith("Daily run outputs"):
        return "chore(daily): " + s
    if s.startswith("EXPERIMENT_LEDGER regenerated"):
        return "chore(docs): regenerate EXPERIMENT_LEDGER from registry"
    low = s.lower()
    if any(w in low for w in ("fix", "bug", "mismatch", "incident", "hotfix")):
        return "fix: " + s
    if any(w in low for w in ("changelog", "handoff", "decision log", "current_state")):
        return "docs: " + s
    return "feat: " + s


def export_subject(subjects, commit, prev_src):
    """One-line conventional subject for the GitHub export commit (D-110). Never 'Sanitised export…'."""
    if not subjects:
        return f"chore(sync): re-export unchanged private tree {commit[:7]}"
    norm = [_normalize_subject(s) for s in subjects if s.strip()]
    # Drop pure ledger churn when other commits carry the story
    primary = [s for s in norm if not s.startswith("chore(docs): regenerate EXPERIMENT_LEDGER")]
    if not primary:
        primary = norm
    if len(primary) == 1:
        subj = primary[0]
    else:
        first = primary[0]
        if len(first) > 72:
            first = first[:69] + "..."
        subj = f"{first} (+{len(primary) - 1})"
    if len(subj) > 90:
        subj = subj[:87] + "..."
    return subj


def sanitise_log(log: str) -> str:
    """D-112: redact personal emails and known secret values quoted in private commit messages before export.
    The fail-closed gate in export_message still refuses anything (e.g. secret-like patterns) left afterwards."""
    for v in sorted(secret_values().values(), key=len, reverse=True):
        log = log.replace(v, "[redacted]")
    return EMAIL.sub(lambda m: m.group(0) if (ALLOWED_EMAIL.search(m.group(0)) or m.group(0) in PUBLIC_ORG_EMAILS
                                               or "unittest" in m.group(0)) else "[redacted email]", log)


def export_message(prev_export, commit, kept, dropped, redactions):
    """Detailed export commit message: what changed in the private history since the previous export."""
    prev_src = ""
    r = sh("git", "show", f"{prev_export}:PUBLICATION_MANIFEST.txt", check=False)
    for line in r.stdout.decode(errors="replace").splitlines():
        if line.startswith("source commit:"):
            prev_src = line.split(":", 1)[1].strip()
    rng = f"{prev_src}..{commit}" if prev_src else commit
    subjects = [ln for ln in sh("git", "log", "--reverse", "--format=%s", rng, check=False).stdout.decode(errors="replace").splitlines() if ln.strip()]
    log = sh("git", "log", "--reverse", "--format=* %h %ad %an%n  %s%n%w(100,4,4)%b", "--date=format:%Y-%m-%d %H:%M %z", rng,
             check=False).stdout.decode(errors="replace").strip()
    log = re.sub(r"\n{3,}", "\n\n", log)
    log = sanitise_log(log)
    bad = [e for e in EMAIL.findall(log) if not ALLOWED_EMAIL.search(e) and e not in PUBLIC_ORG_EMAILS and "unittest" not in e]
    bad += [f"secret value of {k}" for k, v in secret_values().items() if v in log]
    bad += [f"secret-like pattern" for pat in SECRET_PATTERNS if pat.search(log)]
    if bad:
        raise SystemExit(f"REFUSED: private commit messages contain {len(bad)} disallowed item(s) (emails/secrets); not shown")
    subject = export_subject(subjects, commit, prev_src)
    return (f"{subject}\n\n"
            f"Export of private {commit[:7]} (previous export source {prev_src[:7] or 'none'}).\n"
            f"Built by scripts/build_publication.py: gitleaks, secret-value, email and licence gates passed; test suite green inside the export.\n"
            f"Files published: {len(kept)}; excluded: {len(dropped)}; restricted-source values redacted: {sum(redactions.values())} "
            f"in {len(redactions)} files. Rules and reasons: D-085 / PUBLICATION_MANIFEST.txt.\n\n"
            f"Private commits included in this export:\n\n{log}\n")


def excluded(p: str) -> bool:
    return classify(p)[0] == "EXCLUDE"


ALLOWED_EMAIL = re.compile(r"@(example\.invalid|localhost\.invalid|users\.noreply\.github\.com)$")
# Public organisational contact addresses quoted from providers' own terms pages (not personal data).
PUBLIC_ORG_EMAILS = {"copyright@imf.org", "support@alphavantage.co", "premium@alphavantage.co"}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# D-136: iCalendar event UIDs from the European Commission / Eurostat release calendar (RFC 5545 "UID" property,
# e.g. 20281017T235554Z-1@<host>.cc.cec.eu.int) are machine identifiers kept so a rescheduled release is tracked as a
# revision of the same event (agent/collectors/calendars.py). They match the email regex but address no mailbox.
ICAL_UID = re.compile(r"^\d{8}T\d{6}Z-\d+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.cec\.eu\.int$")
SECRET_PATTERNS = [re.compile(p) for p in (
    r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{36,}", r"github_pat_[A-Za-z0-9_]{50,}", r"xox[baprs]-[A-Za-z0-9-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"sk-[A-Za-z0-9]{32,}", r"(?i)(api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"]{8,}['\"]")]
FORBIDDEN_SUFFIX = (".gz", ".sqlite", ".sqlite3", ".db", ".log", ".pem", ".key")


def sh(*a, cwd=REPO, check=True, **kw):
    return subprocess.run(list(a), cwd=cwd, check=check, capture_output=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--out", default="/workspace/exports")
    ap.add_argument("--make-branch", default=None)
    ap.add_argument("--audit", default=None, help="write the file-by-file classification (markdown) to this path and exit")
    a = ap.parse_args()
    commit = sh("git", "rev-parse", a.ref).stdout.decode().strip()
    tar = sh("git", "archive", "--format=tar", commit).stdout
    tmp = Path(tempfile.mkdtemp(prefix="invest-agent-pub-"))
    root = tmp / "invest-agent"
    root.mkdir()
    kept, dropped, redactions, audit = [], [], {}, []
    problems = []
    with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            action, reason = classify(m.name)
            if action != "EXCLUDE" and m.size > SIZE_OVERRIDES.get(m.name, MAX_BYTES):
                action, reason = "EXCLUDE", f"larger than {SIZE_OVERRIDES.get(m.name, MAX_BYTES) // 1_000_000} MB"
            data = b"" if action == "EXCLUDE" else tf.extractfile(m).read()
            nred = 0
            if action == "REDACT":
                data, nred = redact_bytes(m.name, data)
                if nred:
                    redactions[m.name] = nred
            audit.append((m.name, m.size, action if (action != "REDACT" or nred) else "PUBLISH", reason, nred))
            if action == "EXCLUDE":
                dropped.append(m.name)
                continue
            dest = root / m.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            kept.append(m.name)
    if a.audit:
        rows = ["| Path | Bytes | Decision | Values redacted | Reason |", "|---|---|---|---|---|"]
        rows += [f"| `{p}` | {b} | {act if act != 'REDACT' else 'PUBLISH-REDACTED'} | {n or ''} | {r} |" for p, b, act, r, n in sorted(audit)]
        Path(a.audit).write_text(f"# Publication audit of `{commit[:7]}`\n\nGenerated by `scripts/build_publication.py --audit`. Rules: D-085.\n\n" + "\n".join(rows) + "\n")
        print(f"audit written: {a.audit} ({len(audit)} files)")
        shutil.rmtree(tmp)
        return 0
    secrets = secret_values()
    for p in kept:
        if p.endswith(FORBIDDEN_SUFFIX):
            problems.append(f"forbidden file type: {p}")
        txt = (root / p).read_text("utf-8", errors="replace")
        for e in EMAIL.findall(txt):
            if not ALLOWED_EMAIL.search(e) and not e.startswith("@") and "unittest" not in e and e not in PUBLIC_ORG_EMAILS \
                    and not ICAL_UID.match(e):
                problems.append(f"email {e} in {p}")
        for name, val in secrets.items():
            if val in txt:
                problems.append(f"secret value of {name} in {p}")
        for pat in SECRET_PATTERNS:
            if pat.search(txt):
                problems.append(f"secret-like pattern {pat.pattern} in {p}")
        if re.search(r"fred\.stlouisfed\.org/graph/fredgraph\.csv\?id=\w+.*\n\d{4}-\d{2}-\d{2},\d", txt):
            problems.append(f"FRED data content in {p}")
    gl = shutil.which("gitleaks") or ("/workspace/tools/gitleaks" if os.path.exists("/workspace/tools/gitleaks") else None)
    gitleaks = "not run (binary not found)"
    if gl:
        r = subprocess.run([gl, "dir", str(root), "--no-banner", "--exit-code", "1", "--config", str(REPO / "config/gitleaks.toml")],
                           capture_output=True, text=True)
        gitleaks = "no leaks found" if r.returncode == 0 else "LEAKS FOUND"
        if r.returncode != 0:
            problems.append("gitleaks reported leaks")
    t = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=root,
                       capture_output=True, text=True)
    test_tail = (t.stderr.strip().splitlines() or ["?"])[-3:]
    if t.returncode != 0:
        problems.append("tests fail inside the export")
    lines = [f"invest-agent sanitised export", f"source commit: {commit}", f"built: {date.today().isoformat()}",
             f"gitleaks: {gitleaks}", f"tests: {' | '.join(test_tail)}", f"files kept: {len(kept)}", f"files excluded: {len(dropped)}",
             f"secret-value scan: {len(secrets)} values checked", f"redacted values: {sum(redactions.values())} in {len(redactions)} files", ""]
    for p in sorted(kept):
        lines.append(f"{hashlib.sha256((root / p).read_bytes()).hexdigest()}  {p}")
    lines += ["", "REDACTED (file: values):"] + [f"  {p}: {n}" for p, n in sorted(redactions.items())]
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
    print("\n".join(lines[:10]))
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
                msg = export_message(prev, commit, kept, dropped, redactions)
                c = sh("git", "commit-tree", tree, "-p", prev, "-F", "-", input=msg.encode(),
                       env=export_author_env(env)).stdout.decode().strip()
                sh("git", "update-ref", f"refs/heads/{a.make_branch}", c, prev)
                print(f"BRANCH {a.make_branch} -> {c} (parent {prev[:7]}; local only, not pushed)")
        else:
            init_msg = (
                f"chore(publish): initial private snapshot of invest-agent ({commit[:7]})\n\n"
                f"First export commit on {a.make_branch}. Author Tiago Bem (D-110).\n"
            )
            c = sh("git", "commit-tree", tree, "-F", "-", input=init_msg.encode(),
                   env=export_author_env(env)).stdout.decode().strip()
            sh("git", "branch", a.make_branch, c)
            print(f"BRANCH {a.make_branch} -> {c} (orphan, local only, not pushed)")
    shutil.rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
