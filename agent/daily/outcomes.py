"""Official outcome resolver for daily forecasts (Treasury, ECB). Pure function of the given observations.

A forecast resolves only when the snapshot contains an observation dated ON OR AFTER the evaluation date
(so the 'last on or before' value is final). Otherwise: missing, with the reason."""
from datetime import datetime


def resolver(obs_by_source: dict, now_iso: str):
    now = datetime.fromisoformat(now_iso)

    def fn(fc):
        spec = fc.get("outcome_spec")
        if not spec:
            return {"status": "missing", "reason": "forecast has no machine-readable outcome_spec"}
        src = spec["source_id"]
        obs = [o for o in obs_by_source.get(src, []) if o.series_id == spec["series"] and o.value is not None
               and datetime.fromisoformat(o.publication_time) <= now]
        if not obs:
            return {"status": "missing", "reason": f"no published {spec['series']} observations available", "source_id": src}
        ev = fc["evaluation_date"]
        if max(o.observation_time[:10] for o in obs) < ev:
            return {"status": "missing", "reason": f"no {spec['series']} observation dated on/after {ev} published yet", "source_id": src}
        before = [o for o in obs if o.observation_time[:10] <= ev]
        if not before:
            return {"status": "ambiguous", "reason": "snapshot does not cover the evaluation date", "source_id": src}
        o = max(before, key=lambda x: x.observation_time)
        if spec["type"] == "binary_above":
            return {"status": "observed", "value": 1 if o.value > spec["threshold"] else 0, "source_id": src,
                    "observation": {"date": o.observation_time[:10], "value": o.value, "snapshot_id": o.snapshot_id}}
        if spec["type"] == "level":
            return {"status": "observed", "value": o.value, "source_id": src,
                    "observation": {"date": o.observation_time[:10], "value": o.value, "snapshot_id": o.snapshot_id}}
        return {"status": "ambiguous", "reason": f"unknown outcome_spec type {spec['type']}", "source_id": src}
    return fn
