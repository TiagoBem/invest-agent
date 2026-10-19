"""Series validation: duplicates, conflicting duplicates, missing values,
ordering, calendar gaps, unit/currency consistency. Returns findings; never
repairs data silently."""
from collections import defaultdict
from datetime import datetime


def validate_series(obs: list, max_gap_days: float | None = None) -> list[dict]:
    out = []
    seen = defaultdict(list)
    for i, o in enumerate(obs):
        seen[o.key].append(i)
    for k, idx in seen.items():
        if len(idx) > 1:
            vals = {obs[i].value for i in idx}
            out.append({"check": "duplicate", "status": "fail" if len(vals) > 1 else "warn", "key": list(k),
                        "detail": "conflicting values" if len(vals) > 1 else "exact duplicate", "indices": idx})
    for i, o in enumerate(obs):
        if o.value is None:
            out.append({"check": "missing", "status": "warn", "key": list(o.key), "detail": o.missing_reason})
    groups = defaultdict(list)
    for o in obs:
        groups[(o.series_id, o.field)].append(o)
    for g, os_ in groups.items():
        units = {(o.unit, o.currency) for o in os_}
        if len(units) > 1:
            out.append({"check": "unit_consistency", "status": "fail", "key": list(g), "detail": sorted(map(str, units))})
        times = [datetime.fromisoformat(o.observation_time) for o in os_]
        if times != sorted(times):
            out.append({"check": "ordering", "status": "warn", "key": list(g), "detail": "not sorted by observation_time"})
        if max_gap_days is not None:
            ts = sorted(set(times))
            for a, b in zip(ts, ts[1:]):
                gap = (b - a).total_seconds() / 86400
                if gap > max_gap_days:
                    out.append({"check": "gap", "status": "warn", "key": list(g),
                                "detail": f"{gap:.1f} days between {a.isoformat()} and {b.isoformat()}"})
    return out


def dedupe_exact(obs: list) -> list:
    """Drop exact duplicates (same key AND value). Conflicting duplicates are kept
    so that validate_series reports them; resolving a conflict is a human decision."""
    seen = set()
    out = []
    for o in obs:
        k = (o.key, o.value)
        if k in seen:
            continue
        seen.add(k)
        out.append(o)
    return out
