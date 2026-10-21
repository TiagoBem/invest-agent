"""Collected record with mandatory provenance."""
from dataclasses import asdict, dataclass, field

from .fingerprint import canonical_hash

REQUIRED = ("source_id", "record_key", "source_url", "collected_at_utc", "extraction_method", "licence", "content_hash")


@dataclass
class Record:
    source_id: str
    record_key: str                 # stable identity of the thing described (e.g. accession number, feed guid)
    payload: dict
    source_url: str
    collected_at_utc: str           # ISO-8601 with +00:00
    published_at: str | None        # when the source says it was published (ISO-8601, tz-aware) or None
    reference_period: str | None    # period the content refers to (e.g. "2026-Q3", "2026-09") or None
    extraction_method: str          # e.g. "api_json:submissions+html:index", "rss:item", "ics:vevent"
    licence: str
    raw_sha256: str                 # hash of the HTTP body the record was extracted from
    http_status: int
    fingerprint: str
    adapter_version: str
    policy_checked_on: str
    content_hash: str = ""
    flags: list = field(default_factory=list)

    def __post_init__(self):
        if not self.content_hash:
            self.content_hash = canonical_hash(self.payload)

    def to_dict(self):
        d = asdict(self)
        missing = [k for k in REQUIRED if not d.get(k)]
        if missing:
            raise ValueError(f"record {self.record_key}: missing provenance {missing}")
        return d
