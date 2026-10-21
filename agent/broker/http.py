"""Minimal JSON-over-HTTPS transport with the host allow-list enforced on EVERY request and redirects refused.
Tests inject a fake transport (no network)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from . import guard


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise guard.LiveEndpointRefused(f"redirect refused ({code})")


_OPENER = urllib.request.build_opener(_NoRedirect)


class HTTPError(Exception):
    def __init__(self, status, message):
        super().__init__(f"HTTP {status}: {message}")
        self.status, self.message = status, message


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float = 20.0):
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw) if raw else None
        except ValueError:
            payload = {"message": raw[:300].decode(errors="replace")}
        return e.code, payload


class Client:
    def __init__(self, creds: dict, transport=None, retries: int = 2, sleep=time.sleep):
        self._creds = creds
        self._transport = transport or urllib_transport
        self.retries, self._sleep = retries, sleep
        self.calls = 0

    def request(self, method: str, url: str, params: dict | None = None, body: dict | None = None):
        if params:
            from urllib.parse import urlencode
            url = url + ("&" if "?" in url else "?") + urlencode({k: v for k, v in params.items() if v is not None})
        guard.check_url(url)
        headers = {"APCA-API-KEY-ID": self._creds["key_id"], "APCA-API-SECRET-KEY": self._creds["secret"],
                   "Accept": "application/json", "User-Agent": "invest-agent-paper/1"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        for attempt in range(self.retries + 1):
            self.calls += 1
            status, payload = self._transport(method, url, headers, data)
            if status in (429, 500, 502, 503, 504) and attempt < self.retries and method == "GET":
                self._sleep(1.5 * (attempt + 1))
                continue
            break
        if status >= 400:
            msg = (payload or {}).get("message", "") if isinstance(payload, dict) else str(payload)
            raise HTTPError(status, guard.redact(msg, [self._creds["key_id"], self._creds["secret"]]))
        return payload
