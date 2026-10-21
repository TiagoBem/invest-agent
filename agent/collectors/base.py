"""Collector base class: policy gate -> robots gate -> rate-limited, retried, (optionally cached) fetch ->
fingerprint check -> parse -> validate -> provenance -> append-only vintage store."""
import datetime as dt
from pathlib import Path

from agent.common import config

from . import policy as P
from .http import DiskCache, FetchError, HttpClient
from .provenance import Record
from .robots import RobotsGate
from .store import VintageStore

PRODUCT = "invest-agent/0.2"


def utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


class RobotsRefused(P.PolicyRefused):
    pass


class ValidationFailed(Exception):
    pass


class Collector:
    source_id = ""
    ADAPTER_VERSION = "1"
    METADATA_FIELDS = None              # for storage == metadata_only: allowed payload keys
    SNAPSHOT_SCOPE = None               # set when one run returns a complete snapshot (calendars)

    def __init__(self, policy=None, client=None, store=None, robots=None, cache_dir=None, now=utcnow):
        self.policy = policy or P.POLICIES[self.source_id]
        self.client = client or HttpClient()
        self.store = store or VintageStore()
        self.now = now
        self.robots = robots or RobotsGate(self._robots_fetch)
        self.cache = DiskCache(Path(cache_dir) / self.source_id) if (cache_dir and self.policy.may_cache) else None
        self.format_changes, self.rejected = [], []

    # ---- identity
    def user_agent(self):
        if self.policy.contact_user_agent:
            e = config.sec_contact_email()
            if not e:
                raise P.PolicyRefused(f"{self.source_id}: SEC_CONTACT_EMAIL not set; this source requires a declared "
                                      "contact User-Agent (fail closed)")
            return f"{PRODUCT} personal research {e}"
        return f"{PRODUCT} (personal non-commercial research)"

    def _headers(self, accept=None):
        h = {"User-Agent": self.user_agent()}
        if accept:
            h["Accept"] = accept
        return h

    def _robots_fetch(self, url):
        return self.client.get(url, self._headers(), self.policy.min_interval_s)

    # ---- fetch
    def fetch(self, url, method, accept=None):
        P.gate(self.policy, url, method)                         # 1. policy (no network before this passes)
        ok, mode = self.robots.check(url)                        # 2. robots.txt
        if not ok:
            raise RobotsRefused(f"{self.source_id}: robots.txt disallows {url} (mode={mode})")
        r = self.client.get(url, self._headers(accept), self.policy.min_interval_s, cache=self.cache,
                            host_check=lambda u: (P.gate(self.policy, u, method), self._robots_ok(u)))
        if r.status != 200:
            raise FetchError(f"HTTP {r.status} for {url}", r.status, r.attempts)
        return r

    def _robots_ok(self, url):
        ok, mode = self.robots.check(url)
        if not ok:
            raise RobotsRefused(f"{self.source_id}: robots.txt disallows redirect target {url} (mode={mode})")

    # ---- format-change detection
    def check_format(self, endpoint, fp_detail):
        fp, detail = fp_detail
        ev = self.store.check_fingerprint(self.source_id, endpoint, fp, detail, self.now())
        if ev:
            self.format_changes.append(ev)
        return fp

    # ---- records
    def record(self, key, payload, url, resp, fp, method, published_at=None, reference_period=None, flags=()):
        return Record(self.source_id, key, payload, url, self.now(), published_at, reference_period, method,
                      self.policy.licence[:300], resp.sha256 if resp is not None else "", resp.status if resp else 0,
                      fp, f"{type(self).__name__}/{self.ADAPTER_VERSION}", self.policy.terms_checked_on,
                      flags=list(flags))

    def validate(self, payload) -> list:          # adapters extend
        return []

    def collect(self, **kw) -> list:              # adapters implement; return list[Record]
        raise NotImplementedError

    def _enforce_storage(self, rec):
        if self.policy.storage == "metadata_only":
            extra = set(rec.payload) - set(self.METADATA_FIELDS or ())
            if extra:
                raise P.PolicyRefused(f"{self.source_id}: storage is metadata_only; payload has extra fields {sorted(extra)}")

    def run(self, **kw):
        if self.policy.status != "permitted":          # refuse before any network access, even with no targets
            raise P.PolicyRefused(f"{self.source_id}: policy status is '{self.policy.status}'; collection refused")
        started = self.now()
        recs = self.collect(**kw)
        good = []
        for r in recs:
            errs = self.validate(r.payload)
            if errs:
                self.rejected.append({"record_key": r.record_key, "errors": errs})
                self.store.log_event(self.source_id, {"type": "validation_failure", "record_key": r.record_key,
                                                      "errors": errs, "source_url": r.source_url, "at_utc": self.now()})
                continue
            self._enforce_storage(r)
            good.append(r.to_dict())
        meta = {"started_utc": started, "finished_utc": self.now(), "adapter": type(self).__name__,
                "records_seen": len(recs), "rejected": len(self.rejected), "format_changes": len(self.format_changes),
                "requests_sent": self.client.requests_sent, "robots": self.robots.log[-5:], "params": {
                    k: (v if isinstance(v, (str, int, float, bool, type(None))) else list(v) if isinstance(v, (list, tuple, set)) else str(v))
                    for k, v in kw.items()}}
        summary = self.store.append(self.source_id, good, meta, snapshot_scope=self.SNAPSHOT_SCOPE, now=self.now())
        summary["format_change_events"] = self.format_changes
        summary["rejected_detail"] = self.rejected[:20]
        return summary
