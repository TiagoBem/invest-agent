"""Eurostat + BIS macro series: pinned real fetches into the studies snapshot base, parsed into a point-in-time store.
Not wired into the daily routine (owner constraint for the 21-27 Oct unattended test)."""
import time
from pathlib import Path

from ..adapters import AdapterError, bis, eurostat
from ..core.pit import PointInTimeStore
from ..snapshots import SnapshotStore
from . import STUDIES_BASE


def _key(sid: str) -> str:
    return sid.lower()          # 'eurostat:hicp:...' -> contract 'eurostat' via the source-key prefix


def fetch(base: Path = STUDIES_BASE, eurostat_since: str = "2021-01", bis_start: str = "2024-01-01", fetcher=None) -> list[dict]:
    st = SnapshotStore(base)
    kw = {"fetcher": fetcher} if fetcher else {}
    out = []
    for sid in eurostat.SERIES:
        out.append(st.fetch_and_store(_key(sid), eurostat.url(sid, eurostat_since), "json", attempts=2, **kw))
        time.sleep(0 if fetcher else 1)
    out.append(st.fetch_and_store("bis:cbpol:d", bis.url(start=bis_start), "csv", attempts=2, **kw))
    return out


def load(base: Path = STUDIES_BASE) -> dict:
    """Parse the latest ok snapshot of each series. Returns {'store', 'obs', 'snapshots', 'errors', 'meta'}."""
    st = SnapshotStore(base)
    obs, snaps, errors, meta = [], {}, [], {}
    for sid in eurostat.SERIES:
        e = st.latest_ok(_key(sid))
        if not e:
            errors.append(f"{sid}: no ok snapshot")
            continue
        try:
            b = st.load_bytes(e)
            xs = eurostat.parse(b, sid, e["snapshot_id"], e["retrieved_at_utc"])
            meta[sid] = {"dataset_updated": eurostat.dataset_updated(b), **{k: eurostat.SERIES[sid][k] for k in ("dataset", "label")}}
        except AdapterError as ex:
            errors.append(f"{sid}: {ex}")
            continue
        obs += xs
        snaps[sid] = e["snapshot_id"]
    e = st.latest_ok("bis:cbpol:d")
    if e:
        try:
            xs = bis.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"])
            obs += xs
            for sid in {o.series_id for o in xs}:
                snaps[sid] = e["snapshot_id"]
                meta[sid] = {"label": bis.SERIES[sid]["label"], "dataset": "WS_CBPOL"}
        except AdapterError as ex:
            errors.append(f"BIS: {ex}")
    else:
        errors.append("BIS: no ok snapshot")
    return {"store": PointInTimeStore(obs), "obs": obs, "snapshots": snaps, "errors": errors, "meta": meta}


def latest_values(loaded: dict, cutoff: str) -> dict:
    """Latest value per series visible at `cutoff` (point-in-time: publication_time <= cutoff)."""
    v = loaded["store"].view(cutoff)
    out = {}
    for sid in sorted({o.series_id for o in loaded["obs"]}):
        field = "policy_rate" if sid.startswith("BIS:") else "value"
        h = [o for o in v.history(sid, field) if o.value is not None]
        if h:
            o = h[-1]
            out[sid] = {"value": o.value, "unit": o.unit, "period": o.observation_time[:10],
                        "published_bound": o.publication_time, "snapshot_id": o.snapshot_id,
                        "flags": [t for t in o.transformations if t.startswith("status:")]}
    return out
