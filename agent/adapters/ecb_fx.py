"""ECB euro foreign exchange reference rates (eurofxref XML: daily / 90d / hist).
Contract: ecb_eurofxref. Rates are quote-currency units per 1 EUR, for
information only (ECB discourages transactional use).

Time conventions: observation_time = date 14:15 Europe/Berlin (concertation
snapshot); publication_time = date 16:00 Europe/Berlin; effective = observation."""
import xml.etree.ElementTree as ET
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from . import AdapterError
from ..core.observations import Observation

CET = ZoneInfo("Europe/Berlin")
SOURCE_ID = "ecb_eurofxref"
URL_DAILY = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
URL_90D = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
NS = "{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}"


def parse(b: bytes, snapshot_id: str | None = None, retrieval_time: str | None = None) -> list[Observation]:
    try:
        root = ET.fromstring(b)
    except ET.ParseError as e:
        raise AdapterError(f"ECB XML unparseable: {e}") from e
    days = root.findall(f"{NS}Cube/{NS}Cube[@time]")
    if not days:
        raise AdapterError("no dated Cube elements")
    out = []
    for dc in days:
        try:
            d = date.fromisoformat(dc.get("time"))
        except (TypeError, ValueError) as e:
            raise AdapterError(f"bad time {dc.get('time')!r}") from e
        ot = datetime.combine(d, time(14, 15), CET).isoformat()
        pt = datetime.combine(d, time(16, 0), CET).isoformat()
        for c in dc.findall(f"{NS}Cube"):
            cur, rate = c.get("currency"), c.get("rate")
            if not cur or len(cur) != 3:
                raise AdapterError(f"bad currency {cur!r}")
            try:
                v = float(rate)
            except (TypeError, ValueError) as e:
                raise AdapterError(f"bad rate {rate!r} for {cur} on {d}") from e
            if not v > 0:
                raise AdapterError(f"non-positive rate {v} for {cur}")
            out.append(Observation(f"FX:EUR{cur}", "ecb_reference_rate", v, f"{cur}_per_EUR", cur, "daily",
                                   ot, pt, ot, retrieval_time, SOURCE_ID, snapshot_id))
    out.sort(key=lambda o: (o.series_id, o.observation_time))   # source is newest-first
    return out


def cross_rate(obs: list[Observation], base: str, quote: str, on: str) -> dict:
    """Derived (model_estimate-like) cross: quote per base = (quote/EUR) / (base/EUR).
    Returned as a dict with its inputs; callers must label it 'derived', not 'observed'."""
    def rate(cur):
        if cur == "EUR":
            return 1.0, None
        m = [o for o in obs if o.series_id == f"FX:EUR{cur}" and o.observation_time[:10] == on]
        if not m:
            raise AdapterError(f"no ECB rate for {cur} on {on}")
        return m[0].value, m[0]
    qb, qo = rate(quote)
    bb, bo = rate(base)
    return {"pair": f"{base}{quote}", "date": on, "value": qb / bb, "kind": "derived_cross_rate",
            "formula": f"(EUR{quote}) / (EUR{base})", "inputs": [o.key for o in (qo, bo) if o]}
