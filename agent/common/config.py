"""Shared configuration. No secrets. The SEC requires a descriptive
User-Agent with a contact address; the default is a placeholder
(same approach as the pilot). Override with INVEST_AGENT_USER_AGENT in the
git-ignored config.local.env."""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_USER_AGENT = ("invest-agent-dev/0.1 (personal non-commercial research; "
                      "contact: pilot@example.invalid)")
HTTP_TIMEOUT_S = 25
HTTP_ATTEMPTS = 3
HTTP_BACKOFF_S = (2, 5)
MAX_RAW_BYTES = 20_000_000


def load_local_env(base: Path = REPO_ROOT) -> None:
    p = base / "config.local.env"
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def user_agent() -> str:
    return os.environ.get("INVEST_AGENT_USER_AGENT", DEFAULT_USER_AGENT)
