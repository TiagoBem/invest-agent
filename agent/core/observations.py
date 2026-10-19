"""Observations: one value of one field of one series/instrument at one time,
with full time semantics and provenance.

  observation_time  : the time the value describes (e.g. market close of the row date)
  publication_time  : earliest time the value was publicly available (point-in-time key)
  effective_time    : time the value applies from (often == observation_time)
  retrieval_time    : when WE fetched it

kind = "observed" (from a source) or "model_estimate" (computed by us). A model
estimate must name its model_version and inputs; it can never be stored with
kind="observed" (validated). Values are never filled in: missing -> value None +
missing_reason.
"""
from dataclasses import dataclass, field, replace
from datetime import datetime

KINDS = ("observed", "model_estimate")


class ObservationError(ValueError):
    pass


def _ts(s: str | None, name: str, required=True):
    if s is None:
        if required:
            raise ObservationError(f"{name} required")
        return None
    try:
        d = datetime.fromisoformat(s)
    except (TypeError, ValueError) as e:
        raise ObservationError(f"{name} not ISO-8601: {s!r}") from e
    if d.tzinfo is None:
        raise ObservationError(f"{name} must carry a timezone: {s!r}")
    return d


@dataclass(frozen=True)
class Observation:
    series_id: str
    field: str
    value: float | None
    unit: str
    currency: str | None
    frequency: str
    observation_time: str
    publication_time: str
    effective_time: str
    retrieval_time: str | None
    source_id: str
    snapshot_id: str | None
    kind: str = "observed"
    missing_reason: str | None = None
    model_version: str | None = None
    inputs: tuple = ()
    transformations: tuple = ()          # ordered descriptions, e.g. ("percent->decimal",)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ObservationError(f"kind must be one of {KINDS}")
        o = _ts(self.observation_time, "observation_time")
        p = _ts(self.publication_time, "publication_time")
        _ts(self.effective_time, "effective_time")
        _ts(self.retrieval_time, "retrieval_time", required=False)
        if p < o and self.kind == "observed":
            raise ObservationError("publication_time before observation_time for an observed value")
        if self.value is None and not self.missing_reason:
            raise ObservationError("value None requires missing_reason")
        if self.value is not None and self.value != self.value:
            raise ObservationError("NaN is not allowed; use None + missing_reason")
        if self.kind == "model_estimate" and not (self.model_version and self.inputs):
            raise ObservationError("model_estimate requires model_version and inputs")
        if self.kind == "observed" and (self.model_version or self.inputs):
            raise ObservationError("observed values must not carry model_version/inputs")

    @property
    def key(self):
        return (self.series_id, self.field, self.observation_time)

    def transformed(self, new_value, note: str, unit: str | None = None) -> "Observation":
        return replace(self, value=new_value, unit=unit or self.unit,
                       transformations=self.transformations + (note,))

    def to_dict(self):
        from dataclasses import asdict
        return asdict(self)
