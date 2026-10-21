"""Shared configuration. No secrets in code or git.

User-Agent policy (t10u, 20 Oct):
  - SEC (data.sec.gov / www.sec.gov / efts.sec.gov) requires a real contact. It is read from the env var
    SEC_CONTACT_EMAIL (set by Tiago outside the repo). If unset or not a plausible address, SEC requests FAIL CLOSED
    (FetchResult status "blocked_config"); no placeholder is ever sent as if valid. Already pinned SEC snapshots
    remain usable offline (they were retrieved under the old development User-Agent; see docs/DECISION_LOG.md D-026).
  - Other sources get a generic descriptive User-Agent without a contact address."""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERIC_USER_AGENT = "invest-agent/0.2 (personal non-commercial research)"
SEC_HOSTS = ("data.sec.gov", "www.sec.gov", "sec.gov", "efts.sec.gov")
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


class ConfigMissing(Exception):
    pass


def sec_contact_email() -> str | None:
    import re
    v = os.environ.get("SEC_CONTACT_EMAIL", "").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", v) or v.endswith((".invalid", ".example", "@example.com")):
        return None
    return v


def sec_status() -> str:
    return "configured" if sec_contact_email() else "blocked_config: SEC_CONTACT_EMAIL not set (SEC requests fail closed)"


def is_sec_url(url: str) -> bool:
    from urllib.parse import urlparse
    return (urlparse(url).hostname or "").lower() in SEC_HOSTS


def user_agent(url: str | None = None) -> str:
    if url is not None and is_sec_url(url):
        e = sec_contact_email()
        if not e:
            raise ConfigMissing("SEC_CONTACT_EMAIL not set: SEC requests fail closed (SEC fair access requires a real contact)")
        return f"invest-agent/0.2 personal research {e}"
    return GENERIC_USER_AGENT
