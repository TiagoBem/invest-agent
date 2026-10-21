"""BIS statistics SDMX API v1 (CSV) — central bank policy rates (WS_CBPOL), allowlisted series only. Contract: bis.

Per-series terms (owner decision 2, verified 2026-10-20, data.bis.org/help/legal): "The use of the statistics is
unrestricted, provided that" the BIS is cited as source, translations are marked unofficial, use does not imply BIS
endorsement, commercial products do not charge extra for BIS data, and no warranty / not investment advice. Policy
rates are BIS-published statistics compiled from central banks -> storage, private research, AI inference and
historical evaluation allowed. Attribution: "Source: BIS (WS_CBPOL)".

Time conventions (conservative): observation_time = TIME_PERIOD 00:00 UTC (daily) or month start (monthly);
publication_time = max(observation_time, retrieval time of this snapshot) because the API does not timestamp
observations — a vintage is what we retrieved, when we retrieved it."""
import csv
import io
from datetime import datetime, timezone

from . import AdapterError
from ..core.observations import Observation

SOURCE_ID = "bis"
API = "https://stats.bis.org/api/v1/data/WS_CBPOL"
AREAS = {"US": "United States (Federal Reserve; BIS uses the mid-point of the target range)", "XM": "Euro area (ECB)", "GB": "United Kingdom (Bank of England)",
         "JP": "Japan (Bank of Japan)", "CH": "Switzerland (SNB)", "AU": "Australia (RBA)", "CA": "Canada (BoC)",
         "SE": "Sweden (Riksbank)", "NO": "Norway (Norges Bank)", "NZ": "New Zealand (RBNZ)"}
SERIES = {f"BIS:CBPOL:D:{a}": {"label": f"Central bank policy rate, {n}, daily", "area": a, "freq": "D",
                               "terms": {"scope": "BIS-published policy-rate statistics", "decision": "allowed", "checked": "2026-10-20"}}
          for a, n in AREAS.items()}
SERIES.update({f"BIS:CBPOL:M:{a}": {"label": f"Central bank policy rate, {n}, monthly (end of period)", "area": a, "freq": "M",
                                    "terms": {"scope": "BIS-published policy-rate statistics", "decision": "allowed",
                                              "checked": "2026-10-20"}} for a, n in AREAS.items()})


def url(areas=tuple(AREAS), freq: str = "D", start: str = "2024-01-01") -> str:
    bad = [a for a in areas if f"BIS:CBPOL:{freq}:{a}" not in SERIES]
    if bad:
        raise AdapterError(f"not allowlisted: {bad}")
    return f"{API}/{freq}.{'+'.join(areas)}/all?startPeriod={start}&format=csv"


def _ot(p: str) -> datetime:
    if len(p) == 10:
        return datetime.fromisoformat(p).replace(tzinfo=timezone.utc)
    if len(p) == 7:
        return datetime(int(p[:4]), int(p[5:]), 1, tzinfo=timezone.utc)
    raise AdapterError(f"unsupported period {p!r}")


def parse(b: bytes, snapshot_id: str | None = None, retrieval_time: str | None = None) -> list[Observation]:
    if not retrieval_time:
        raise AdapterError("BIS parse needs the snapshot retrieval_time (publication bound)")
    rt = datetime.fromisoformat(retrieval_time.replace("Z", "+00:00"))
    try:
        rows = list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))
    except UnicodeDecodeError as e:
        raise AdapterError("BIS CSV not UTF-8") from e
    if not rows or not {"FREQ", "REF_AREA", "TIME_PERIOD", "OBS_VALUE", "UNIT_MEASURE"} <= set(rows[0]):
        raise AdapterError(f"unexpected BIS CSV header {list(rows[0]) if rows else None}")
    out = []
    for r in rows:
        sid = f"BIS:CBPOL:{r['FREQ']}:{r['REF_AREA']}"
        if sid not in SERIES:
            continue
        if r["UNIT_MEASURE"] != "368":                    # 368 = per cent per annum in BIS codelists
            raise AdapterError(f"unexpected unit {r['UNIT_MEASURE']} for {sid}")
        ot = _ot(r["TIME_PERIOD"])
        v = r["OBS_VALUE"].strip()
        val = float(v) if v not in ("", "NaN") else None
        out.append(Observation(sid, "policy_rate", val, "percent_pa", None, "daily" if r["FREQ"] == "D" else "monthly",
                               ot.isoformat(), max(ot, rt).isoformat(), ot.isoformat(), retrieval_time, SOURCE_ID, snapshot_id,
                               missing_reason=None if val is not None else f"no value ({r.get('OBS_STATUS') or 'blank'})",
                               transformations=(f"status:{r['OBS_STATUS']}",) if r.get("OBS_STATUS") not in (None, "", "A") else ()))
    out.sort(key=lambda o: (o.series_id, o.observation_time))
    return out


def latest(obs: list[Observation], series_id: str):
    xs = [o for o in obs if o.series_id == series_id and o.value is not None]
    return xs[-1] if xs else None


def changes(obs: list[Observation], series_id: str) -> list[tuple[str, float, float]]:
    """Policy-rate change dates: (date, old, new)."""
    xs = [o for o in obs if o.series_id == series_id and o.value is not None]
    return [(b.observation_time[:10], a.value, b.value) for a, b in zip(xs, xs[1:]) if b.value != a.value]
