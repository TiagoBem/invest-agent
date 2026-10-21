"""HTTP fetch with timeouts and limited retries (stdlib only).

Provenance: adapted from /workspace/invest-research/collector/fetch.py
(pilot repo commit 4223a50e7c0a101d528f7adb48a66cbc9fdc38a6).
Changes: config module path; larger body cap (SEC companyfacts is ~4 MB)."""
import socket
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import config


@dataclass
class FetchResult:
    url: str
    status: str                 # ok | http_error | timeout | network_error
    http_status: int | None
    body: bytes | None
    error: str | None
    attempts: int
    elapsed_ms: int
    attempt_errors: list = field(default_factory=list)


def _retryable_http(code: int) -> bool:
    return code == 429 or 500 <= code <= 599


def fetch(url: str, headers: dict | None = None, timeout: float = config.HTTP_TIMEOUT_S,
          attempts: int = config.HTTP_ATTEMPTS, backoff=config.HTTP_BACKOFF_S,
          sleep=time.sleep) -> FetchResult:
    try:
        ua = config.user_agent(url)
    except config.ConfigMissing as e:      # fail closed, no network access
        return FetchResult(url, "blocked_config", None, None, str(e), 0, 0)
    hdrs = {"User-Agent": ua, "Accept-Encoding": "identity"}
    hdrs.update(headers or {})
    t0 = time.monotonic()
    errors, last = [], None
    for i in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read(config.MAX_RAW_BYTES + 1)
                if len(body) > config.MAX_RAW_BYTES:
                    last = FetchResult(url, "http_error", r.status, None,
                                       f"body exceeds {config.MAX_RAW_BYTES} bytes", i, 0)
                    break
                return FetchResult(url, "ok", r.status, body, None, i,
                                   int((time.monotonic() - t0) * 1000), errors)
        except urllib.error.HTTPError as e:
            try:
                body = e.read(100_000)
            except Exception:
                body = None
            msg = f"HTTP {e.code} {e.reason}"
            errors.append(msg)
            last = FetchResult(url, "http_error", e.code, body, msg, i, 0)
            if not _retryable_http(e.code):
                break
        except (TimeoutError, socket.timeout) as e:
            errors.append(f"timeout: {e}")
            last = FetchResult(url, "timeout", None, None, f"timeout: {e}", i, 0)
        except urllib.error.URLError as e:
            st = "timeout" if isinstance(e.reason, (TimeoutError, socket.timeout)) else "network_error"
            errors.append(f"{st}: {e.reason}")
            last = FetchResult(url, st, None, None, f"{st}: {e.reason}", i, 0)
        except (ssl.SSLError, ConnectionError, OSError) as e:
            msg = f"network_error: {type(e).__name__}: {e}"
            errors.append(msg)
            last = FetchResult(url, "network_error", None, None, msg, i, 0)
        if i < attempts:
            sleep(backoff[min(i - 1, len(backoff) - 1)])
    last.elapsed_ms = int((time.monotonic() - t0) * 1000)
    last.attempt_errors = errors
    return last
