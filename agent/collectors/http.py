"""HTTP layer for collectors: keep-alive session reuse, per-host rate limiting, retries with exponential backoff
(+ Retry-After), redirect handling, and a conditional-GET disk cache used ONLY when the source policy authorises
storage. Stdlib only. The transport is injectable so tests never touch the network."""
import email.utils
import gzip
import hashlib
import http.client
import json
import random
import socket
import ssl
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlsplit

MAX_BODY = 25_000_000
RETRY_STATUS = (429, 500, 502, 503, 504)


@dataclass
class Response:
    url: str
    status: int
    headers: dict
    body: bytes
    from_cache: bool = False
    attempts: int = 1
    redirects: list = field(default_factory=list)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.body or b"").hexdigest()


class FetchError(Exception):
    def __init__(self, msg, status=None, attempts=0):
        super().__init__(msg)
        self.status, self.attempts = status, attempts


class PooledTransport:
    """One persistent HTTPSConnection per (host, port); reconnects once on a dropped keep-alive socket."""

    def __init__(self, timeout=30.0):
        self.timeout = timeout
        self._conns = {}
        self.connections_opened = 0
        self._ctx = ssl.create_default_context()

    def _conn(self, host, port):
        c = self._conns.get((host, port))
        if c is None:
            c = http.client.HTTPSConnection(host, port, timeout=self.timeout, context=self._ctx)
            self._conns[(host, port)] = c
            self.connections_opened += 1
        return c

    def __call__(self, url, headers):
        u = urlsplit(url)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        for attempt in (1, 2):
            c = self._conn(u.hostname, u.port or 443)
            try:
                c.request("GET", path, headers=headers)
                r = c.getresponse()
                body = r.read(MAX_BODY + 1)
                if len(body) > MAX_BODY:
                    c.close(); self._conns.pop((u.hostname, u.port or 443), None)
                    raise FetchError(f"body exceeds {MAX_BODY} bytes", r.status)
                hdrs = {k.lower(): v for k, v in r.getheaders()}
                if hdrs.get("connection", "").lower() == "close":
                    c.close(); self._conns.pop((u.hostname, u.port or 443), None)
                return r.status, hdrs, body
            except (http.client.RemoteDisconnected, http.client.CannotSendRequest, BrokenPipeError,
                    ConnectionResetError) as e:
                c.close(); self._conns.pop((u.hostname, u.port or 443), None)
                if attempt == 2:
                    raise FetchError(f"network_error: {type(e).__name__}: {e}")
            except (socket.timeout, TimeoutError) as e:
                c.close(); self._conns.pop((u.hostname, u.port or 443), None)
                raise FetchError(f"timeout: {e}")
            except (ssl.SSLError, OSError) as e:
                c.close(); self._conns.pop((u.hostname, u.port or 443), None)
                raise FetchError(f"network_error: {type(e).__name__}: {e}")

    def close(self):
        for c in self._conns.values():
            c.close()
        self._conns.clear()


class RateLimiter:
    """Minimum interval between requests to the same host (monotonic clock; injectable for tests)."""

    def __init__(self, clock=time.monotonic, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep
        self._last = {}
        self.waited_s = 0.0

    def wait(self, host, min_interval):
        last = self._last.get(host)
        if last is not None:
            d = min_interval - (self.clock() - last)
            if d > 0:
                self.sleep(d); self.waited_s += d
        self._last[host] = self.clock()


class DiskCache:
    """Conditional-GET cache (ETag / Last-Modified). Instantiated only for policies with storage == 'full'."""

    def __init__(self, base: Path):
        self.base = Path(base); self.base.mkdir(parents=True, exist_ok=True)

    def _p(self, url):
        return self.base / hashlib.sha256(url.encode()).hexdigest()[:40]

    def get(self, url):
        m = self._p(url).with_suffix(".meta.json")
        if not m.exists():
            return None
        meta = json.loads(m.read_text())
        return meta, self._p(url).with_suffix(".body").read_bytes()

    def put(self, url, headers, body):
        meta = {"url": url, "etag": headers.get("etag"), "last_modified": headers.get("last-modified"),
                "stored_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "content_type": headers.get("content-type")}
        self._p(url).with_suffix(".body").write_bytes(body)
        self._p(url).with_suffix(".meta.json").write_text(json.dumps(meta))


def retry_after_seconds(value, now=None):
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        t = email.utils.parsedate_to_datetime(value).timestamp()
        return max(0.0, t - (now if now is not None else time.time()))
    except (TypeError, ValueError):
        return None


class HttpClient:
    def __init__(self, transport=None, limiter=None, sleep=time.sleep, attempts=4, backoff_base=2.0,
                 backoff_cap=60.0, max_retry_after=120.0, rng=None):
        self.transport = transport or PooledTransport()
        self.limiter = limiter or RateLimiter(sleep=sleep)
        self.sleep, self.attempts = sleep, attempts
        self.backoff_base, self.backoff_cap, self.max_retry_after = backoff_base, backoff_cap, max_retry_after
        self.rng = rng or random.Random()
        self.requests_sent = 0

    def backoff(self, i):
        """Exponential backoff with full jitter: U(0.5, 1.0) * min(cap, base * 2**(i-1))."""
        return min(self.backoff_cap, self.backoff_base * 2 ** (i - 1)) * (0.5 + 0.5 * self.rng.random())

    def get(self, url, headers, min_interval=1.0, cache=None, host_check=None, max_redirects=5):
        hdrs = {"Accept-Encoding": "gzip", **headers}
        cached = cache.get(url) if cache else None
        if cached:
            meta, _ = cached
            if meta.get("etag"):
                hdrs["If-None-Match"] = meta["etag"]
            if meta.get("last_modified"):
                hdrs["If-Modified-Since"] = meta["last_modified"]
        cur, redirects = url, []
        for _ in range(max_redirects + 1):
            status, rh, body, n = self._with_retries(cur, hdrs, min_interval)
            if status in (301, 302, 303, 307, 308) and rh.get("location"):
                nxt = urljoin(cur, rh["location"])
                if host_check:
                    host_check(nxt)            # policy gate re-applied to every redirect target
                redirects.append(nxt); cur = nxt
                continue
            if status == 304 and cached:
                return Response(cur, 200, {**rh, "x-cache": "revalidated"}, cached[1], True, n, redirects)
            if rh.get("content-encoding", "").lower() == "gzip":
                body = gzip.decompress(body)
            if status == 200 and cache:
                cache.put(url, rh, body)
            return Response(cur, status, rh, body, False, n, redirects)
        raise FetchError(f"too many redirects ({max_redirects})", attempts=len(redirects))

    def _with_retries(self, url, hdrs, min_interval):
        host = urlsplit(url).hostname
        last_err = None
        for i in range(1, self.attempts + 1):
            self.limiter.wait(host, min_interval)
            self.requests_sent += 1
            try:
                status, rh, body = self.transport(url, hdrs)
            except FetchError as e:
                last_err = e
                if i < self.attempts:
                    self.sleep(self.backoff(i))
                continue
            if status in RETRY_STATUS:
                ra = retry_after_seconds(rh.get("retry-after"))
                if ra is not None and ra > self.max_retry_after:
                    raise FetchError(f"HTTP {status}: Retry-After {ra:.0f}s exceeds cap; giving up", status, i)
                last_err = FetchError(f"HTTP {status}", status, i)
                if i < self.attempts:
                    self.sleep(ra if ra is not None else self.backoff(i))
                continue
            return status, rh, body, i
        raise FetchError(f"failed after {self.attempts} attempts: {last_err}",
                         getattr(last_err, "status", None), self.attempts)
