"""Box-level settings outside any repository.

Precedence (highest first):
  1. process environment (e.g. a secret field exported by the platform)
  2. the box env file  ~/.config/invest-agent/env  (dir 0700, file 0600; override path with INVEST_AGENT_ENV_FILE)
  3. (CLI commands only, unchanged) repo-local config.local.env via config.load_local_env

The daily routine does NOT call this module during the 21–27 Oct 2026 unattended test (it keeps the pinned SEC
fallback); standalone studies and check scripts do. Values are never logged; `describe()` reports only which names
are set and where they came from."""
import os
import stat
from pathlib import Path

DEFAULT_PATH = Path.home() / ".config" / "invest-agent" / "env"
KNOWN = ("SEC_CONTACT_EMAIL", "ALPHAVANTAGE_API_KEY")


class InsecureSettingsFile(Exception):
    pass


def path() -> Path:
    return Path(os.environ.get("INVEST_AGENT_ENV_FILE") or DEFAULT_PATH)


def read_file(p: Path | None = None) -> dict:
    p = Path(p or path())
    if not p.exists():
        return {}
    mode = p.stat().st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise InsecureSettingsFile(f"{p} must not be group/other accessible (chmod 600)")
    out = {}
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def get(name: str, p: Path | None = None) -> tuple[str | None, str]:
    """-> (value, origin) with origin in {'process_env', 'box_env_file', 'unset'}."""
    v = os.environ.get(name)
    if v:
        return v, "process_env"
    v = read_file(p).get(name)
    return (v, "box_env_file") if v else (None, "unset")


def load(names=KNOWN, p: Path | None = None) -> dict:
    """Export file values into THIS process's environment where the process env lacks them (process env wins).
    Returns {name: origin}; never the values."""
    origins = {}
    for n in names:
        v, o = get(n, p)
        if o == "box_env_file":
            os.environ[n] = v
        origins[n] = o
    return origins


def describe(names=KNOWN, p: Path | None = None) -> dict:
    return {n: get(n, p)[1] for n in names}
