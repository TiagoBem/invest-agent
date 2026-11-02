"""Hard guards for the Alpaca PAPER adapter (D-100 §4.2, D-101).

Defence in depth against ever touching a live account:
  1. host allow-list at the HTTP layer (paper-api + data only); redirects refused;
  2. credentials only from ALPACA_PAPER_* (process env or the 0600 box file ~/.config/invest-agent/alpaca_paper.env);
     refuse to start if any APCA_API_BASE_URL / *LIVE* broker variable is set, or if the configured base URL is not paper;
  3. account assertion on start (paper account numbers start with "PA");
  4. kill switch file state/BROKER_KILL (or INVEST_AGENT_BROKER_KILL=1).
Secret values are never logged; `redact()` removes them from any text before it is stored or raised."""
from __future__ import annotations

import os
import stat
from pathlib import Path
from urllib.parse import urlsplit

PAPER_TRADING = "https://paper-api.alpaca.markets"
MARKET_DATA = "https://data.alpaca.markets"
ALLOWED_HOSTS = frozenset({"paper-api.alpaca.markets", "data.alpaca.markets"})
ENV_FILE = Path.home() / ".config" / "invest-agent" / "alpaca_paper.env"
SECRET_NAMES = ("ALPACA_PAPER_KEY_ID", "ALPACA_PAPER_SECRET_KEY")
REPO = Path(__file__).resolve().parents[2]
KILL_FILE = REPO / "state" / "BROKER_KILL"


class LiveEndpointRefused(Exception):
    """Raised for any URL whose host is not an allow-listed paper/data host."""


class BrokerGuardError(Exception):
    pass


def check_url(url: str) -> str:
    u = urlsplit(url)
    if u.scheme != "https" or (u.hostname or "").lower() not in ALLOWED_HOSTS or u.port not in (None, 443) or u.username or u.password:
        raise LiveEndpointRefused(f"refused non-paper endpoint host {u.hostname!r} (allowed: {sorted(ALLOWED_HOSTS)})")
    return url


def env_file() -> Path:
    return Path(os.environ.get("INVEST_AGENT_ALPACA_ENV_FILE") or ENV_FILE)


def _read_file(p: Path) -> dict:
    if not p.exists():
        return {}
    if p.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise BrokerGuardError(f"{p} must be chmod 600")
    out = {}
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def check_environment(environ=None):
    environ = os.environ if environ is None else environ
    bad = [k for k in environ if k == "APCA_API_BASE_URL" or (("LIVE" in k.upper()) and ("ALPACA" in k.upper() or "APCA" in k.upper() or "BROKER" in k.upper()))]
    if bad:
        raise BrokerGuardError(f"refusing to start: live-broker environment variables present: {sorted(bad)}")


def load_credentials(environ=None, path: Path | None = None) -> dict:
    """-> {'key_id', 'secret', 'base_url'}; process env wins over the box file. Never logs values."""
    environ = os.environ if environ is None else environ
    check_environment(environ)
    f = _read_file(Path(path) if path else env_file())
    get = lambda k: environ.get(k) or f.get(k)
    base = (get("ALPACA_PAPER_BASE_URL") or PAPER_TRADING + "/v2").rstrip("/")
    check_url(base)
    if urlsplit(base).hostname != "paper-api.alpaca.markets":
        raise LiveEndpointRefused("ALPACA_PAPER_BASE_URL must point at paper-api.alpaca.markets")
    kid, sec = get("ALPACA_PAPER_KEY_ID"), get("ALPACA_PAPER_SECRET_KEY")
    if not kid or not sec:
        raise BrokerGuardError("ALPACA_PAPER_KEY_ID / ALPACA_PAPER_SECRET_KEY not configured")
    return {"key_id": kid, "secret": sec, "base_url": base}


def secret_values(path: Path | None = None) -> dict:
    """For publication/sync secret-value gates: {name: value} read at scan time (never written anywhere)."""
    try:
        f = _read_file(Path(path) if path else env_file())
    except BrokerGuardError:
        f = {}
    vals = {k: os.environ.get(k) or f.get(k) for k in SECRET_NAMES}
    return {k: v for k, v in vals.items() if v and len(v) >= 6}


def redact(text: str, secrets=None) -> str:
    text = str(text)
    for v in (secrets if secrets is not None else secret_values().values()):
        if v:
            text = text.replace(v, "[REDACTED]")
    return text


def assert_paper_account(acct: dict):
    num = str(acct.get("account_number", ""))
    if not num.startswith("PA"):
        raise BrokerGuardError("account is not an Alpaca paper account (number does not start with 'PA')")
    if acct.get("status") != "ACTIVE":
        raise BrokerGuardError(f"account status {acct.get('status')!r} != ACTIVE")
    return True


def kill_active(kill_file: Path | None = None, environ=None) -> str | None:
    environ = os.environ if environ is None else environ
    kf = Path(kill_file or KILL_FILE)
    if environ.get("INVEST_AGENT_BROKER_KILL") == "1":
        return "INVEST_AGENT_BROKER_KILL=1"
    if kf.exists():
        return f"kill file {kf.name} present: {kf.read_text().strip()[:200]}"
    return None


def trigger_kill(reason: str, kill_file: Path | None = None):
    kf = Path(kill_file or KILL_FILE)
    kf.parent.mkdir(parents=True, exist_ok=True)
    if not kf.exists():
        kf.write_text(reason + "\n")
    return kf


# Fields that define an order for the risk pass. An edit to any of them is a new order.
_FINGERPRINT_KEYS = (
    "symbol", "side", "qty", "notional", "type", "order_type", "tif", "time_in_force",
    "limit_price", "stop_price", "take_profit_price", "client_order_id",
)


def order_fingerprint(order: dict) -> str:
    """SHA-256 of the exact order fields. A PASS is valid only for this fingerprint.

    Adapted from the day-trader-skill risk gate (MIT, Jake Schincariol 2026): the
    broker may show an order only when the verdict matches this hash and this date.
    """
    from ..common.hashchain import canonical_json, sha256_hex
    body = {}
    for key in _FINGERPRINT_KEYS:
        if key in order and order[key] is not None:
            body[key] = order[key]
    return sha256_hex(canonical_json(body))


def pass_valid(record: dict, order: dict, trading_date: str) -> bool:
    """A PASS counts only on its trading date and only for the same fingerprint."""
    if not isinstance(record, dict):
        return False
    if record.get("verdict") != "PASS":
        return False
    if record.get("trading_date") != trading_date:
        return False
    return record.get("fingerprint") == order_fingerprint(order)
