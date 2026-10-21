"""Eurostat dissemination API (JSON-stat 2.0) — allowlisted series only. Contract: eurostat.

Per-series terms (owner decision 2, verified 2026-10-20): Eurostat copyright notice — reuse of statistical data for
commercial or non-commercial purposes authorised with the source acknowledged and modifications stated; exceptions are
non-EU/EFTA/candidate-country data (commercial reuse only), some CH/LI/AT trade data and third-party data. Every
series below is a Eurostat-produced EU / euro-area aggregate -> inside the permitted scope (storage, private research,
AI inference, historical evaluation). Attribution: "Source: Eurostat (<dataset code>)".

Time conventions (documented, conservative):
  observation_time = first day of the reference period 00:00 Europe/Brussels (flash estimates can be published
                     before the period ends, so the period START keeps publication >= observation)
  publication_time = the dataset 'updated' timestamp of THIS response (a vintage: revised values become available
                     only at that time; earlier vintages must come from earlier pinned snapshots)
  status flags (p = provisional, e = estimated, ...) are kept in `transformations` as 'status:<flag>'."""
import json
from datetime import datetime
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from . import AdapterError
from ..core.observations import Observation

SOURCE_ID = "eurostat"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
BRU = ZoneInfo("Europe/Brussels")

SERIES = {
    "EUROSTAT:HICP:EA:TOTAL:RCH_A": {
        "dataset": "prc_hicp_minr", "params": {"geo": "EA", "unit": "RCH_A", "coicop18": "TOTAL"},
        "label": "HICP all-items, annual rate of change, euro area (evolving composition), ECOICOP ver.2",
        "unit": "percent_yoy", "frequency": "monthly",
        "terms": {"scope": "EU aggregate produced by Eurostat", "decision": "allowed", "checked": "2026-10-20",
                  "note": "replaces prc_hicp_manr (frozen at 2025-12 after the ECOICOP ver.2 switch, last update 2026-02-06)"}},
    "EUROSTAT:UNE:EA21:SA:PC_ACT": {
        "dataset": "une_rt_m", "params": {"geo": "EA21", "s_adj": "SA", "age": "TOTAL", "sex": "T", "unit": "PC_ACT"},
        "label": "Unemployment rate, seasonally adjusted, total, % of active population, euro area (EA21)",
        "unit": "percent", "frequency": "monthly",
        "terms": {"scope": "EU aggregate produced by Eurostat", "decision": "allowed", "checked": "2026-10-20",
                  "note": "geo EA (evolving) returns no rows in une_rt_m; EA21 is the current composition"}},
    "EUROSTAT:UNE:EU27_2020:SA:PC_ACT": {
        "dataset": "une_rt_m", "params": {"geo": "EU27_2020", "s_adj": "SA", "age": "TOTAL", "sex": "T", "unit": "PC_ACT"},
        "label": "Unemployment rate, seasonally adjusted, total, % of active population, EU27 (from 2020)",
        "unit": "percent", "frequency": "monthly",
        "terms": {"scope": "EU aggregate produced by Eurostat", "decision": "allowed", "checked": "2026-10-20"}},
}


def url(series_id: str, since: str = "2021-01") -> str:
    s = SERIES.get(series_id)
    if s is None:
        raise AdapterError(f"{series_id} is not an allowlisted Eurostat series (terms checked per series)")
    return f"{API}/{s['dataset']}?{urlencode({**s['params'], 'sinceTimePeriod': since, 'lang': 'en'})}"


def _period_start(p: str) -> datetime:
    if len(p) == 7 and p[4] == "-":                       # YYYY-MM
        return datetime(int(p[:4]), int(p[5:]), 1, tzinfo=BRU)
    if len(p) == 7 and p[4] == "Q":                       # YYYY-Qn
        return datetime(int(p[:4]), 3 * (int(p[5:]) - 1) + 1, 1, tzinfo=BRU)
    if len(p) == 4:
        return datetime(int(p), 1, 1, tzinfo=BRU)
    raise AdapterError(f"unsupported period {p!r}")


def parse(b: bytes, series_id: str, snapshot_id: str | None = None, retrieval_time: str | None = None) -> list[Observation]:
    try:
        d = json.loads(b)
    except ValueError as e:
        raise AdapterError(f"Eurostat response not JSON: {e}") from e
    if "error" in d:
        raise AdapterError(f"Eurostat error: {str(d['error'])[:200]}")
    try:
        ids, size, dims = d["id"], d["size"], d["dimension"]
        upd = d["updated"]
    except KeyError as e:
        raise AdapterError(f"not JSON-stat 2.0 (missing {e})") from e
    if "time" not in ids:
        raise AdapterError("no time dimension")
    for k, n in zip(ids, size):
        if k != "time" and n != 1:
            raise AdapterError(f"dimension {k} has {n} categories; query must select exactly one series")
    pub = datetime.fromisoformat(upd[:-2] + ":" + upd[-2:] if upd[-5] in "+-" and ":" not in upd[-6:] else upd)
    tidx = dims["time"]["category"]["index"]
    vals, stat = d.get("value", {}), d.get("status", {}) or {}
    spec = SERIES[series_id]
    out = []
    for period, pos in sorted(tidx.items(), key=lambda kv: kv[1]):
        v = vals.get(str(pos)) if isinstance(vals, dict) else (vals[pos] if pos < len(vals) else None)
        flag = stat.get(str(pos)) if isinstance(stat, dict) else None
        ot = _period_start(period)
        p = max(pub, ot)
        kw = dict(missing_reason=f"no value published for {period}" + (f" (status {flag})" if flag else "")) if v is None else {}
        out.append(Observation(series_id, "value", None if v is None else float(v), spec["unit"], None, spec["frequency"],
                               ot.isoformat(), p.isoformat(), ot.isoformat(), retrieval_time, SOURCE_ID, snapshot_id,
                               transformations=(f"status:{flag}",) if flag else (), **kw))
    return out


def dataset_updated(b: bytes) -> str:
    return json.loads(b)["updated"]
