"""BLS Public Data API v1 (unregistered, no key) — allowlisted CPI / labour series. Contract: bls.

Terms (read 2026-10-20, https://www.bls.gov/bls/linksite.htm): "everything that we publish ... is in the public domain,
except for previously copyrighted photographs and illustrations. You are free to use our public domain material
without specific permission, although we do ask that you cite the Bureau of Labor Statistics as the source."
(The BLS emblem is a registered trademark — not used.) -> storage, research, AI inference allowed. Cite "Source: BLS".

API v1 limits (https://www.bls.gov/developers/api_faqs.htm, read 2026-10-20): 25 queries/day, 25 series/query,
10 years/query, 50 requests per 10 s; v2 needs registration (not used: no sign-ups). GET returns only the last 3 years;
history needs the documented POST signature (https://www.bls.gov/developers/api_signature.htm).

Vintages / PIT (conservative):
  publication_time = max(observation month start, retrieval time): the API does not timestamp releases, so what we hold
  is the vintage we retrieved, when we retrieved it (same convention as bis).
  For HISTORICAL studies `assumed_available(series, month)` gives an availability ASSUMPTION (end of the following month;
  CPI is normally released mid-month, the employment situation on the first Friday) — labelled pit_basis "assumption".
  CPI-U NSA (CUUR0000SA0) is not revised after release; SA CPI is revised for 5 years; payrolls (CES) are revised
  monthly and benchmarked annually -> only the latest vintage is available here, so historical payroll values are NOT
  what was known at the time (revision bias, flagged in each observation)."""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from . import AdapterError
from ..common import config
from ..common.fetch import FetchResult
from ..core.observations import Observation

SOURCE_ID = "bls"
API = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
MAX_YEARS = 10
MAX_SERIES = 25
SERIES = {
    "CUUR0000SA0": {"label": "CPI-U, all items, US city average, NSA (1982-84=100)", "unit": "index", "revised": False, "sa": False},
    "CUSR0000SA0": {"label": "CPI-U, all items, US city average, SA", "unit": "index", "revised": True, "sa": True},
    "CUUR0000SA0L1E": {"label": "CPI-U, all items less food and energy, NSA", "unit": "index", "revised": False, "sa": False},
    "CES0000000001": {"label": "All employees, total nonfarm, SA (thousands)", "unit": "thousands", "revised": True, "sa": True},
    "LNS14000000": {"label": "Unemployment rate, 16+, SA", "unit": "percent", "revised": True, "sa": True},
}


def payload(series=tuple(SERIES), start: int = 2017, end: int = 2026) -> dict:
    bad = [s for s in series if s not in SERIES]
    if bad:
        raise AdapterError(f"not allowlisted: {bad}")
    if not 0 <= end - start < MAX_YEARS:
        raise AdapterError(f"v1 allows at most {MAX_YEARS} years per query")
    if len(series) > MAX_SERIES:
        raise AdapterError(f"v1 allows at most {MAX_SERIES} series per query")
    return {"seriesid": list(series), "startyear": str(start), "endyear": str(end)}


def source_url(p: dict) -> str:
    """Stable descriptive URL for the snapshot record (the request itself is a POST of `p`)."""
    return f"{API}#POST:{','.join(p['seriesid'])}:{p['startyear']}-{p['endyear']}"


def post_fetcher(p: dict, timeout: float = 30.0, attempts: int = 2, sleep=time.sleep):
    """Return a fetcher(url, headers=None) compatible with SnapshotStore.fetch_and_store that POSTs `p`."""
    body = json.dumps(p).encode()

    def fetch(url, headers=None, **_):
        hdrs = {"User-Agent": config.user_agent(API), "Content-Type": "application/json", "Accept-Encoding": "identity"}
        t0, errs, last = time.monotonic(), [], None
        for i in range(1, attempts + 1):
            try:
                req = urllib.request.Request(API, data=body, headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return FetchResult(url, "ok", r.status, r.read(5_000_000), None, i, int((time.monotonic() - t0) * 1000), errs)
            except urllib.error.HTTPError as e:
                errs.append(f"HTTP {e.code}")
                last = FetchResult(url, "http_error", e.code, None, f"HTTP {e.code}", i, 0, errs)
                if e.code != 429 and e.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                errs.append(f"network_error: {e}")
                last = FetchResult(url, "network_error", None, None, str(e), i, 0, errs)
            if i < attempts:
                sleep(2.0 * i)
        return last
    return fetch


def check(b: bytes) -> dict:
    try:
        j = json.loads(b)
    except (ValueError, UnicodeDecodeError) as e:
        raise AdapterError("BLS response not JSON") from e
    msgs = j.get("message") or []
    if j.get("status") != "REQUEST_SUCCEEDED":
        raise AdapterError(f"BLS status {j.get('status')}: {msgs[:2]}")
    if any("threshold" in m.lower() for m in msgs):
        raise AdapterError(f"BLS daily threshold reached: {msgs[:1]}")
    return j


def parse(b: bytes, snapshot_id: str | None = None, retrieval_time: str | None = None) -> list[Observation]:
    if not retrieval_time:
        raise AdapterError("BLS parse needs the snapshot retrieval_time (vintage bound)")
    rt = datetime.fromisoformat(retrieval_time.replace("Z", "+00:00"))
    j = check(b)
    out = []
    for s in j.get("Results", {}).get("series", []):
        sid = s.get("seriesID")
        if sid not in SERIES:
            continue
        meta = SERIES[sid]
        for d in s.get("data", []):
            per = d.get("period", "")
            if not (per.startswith("M") and per != "M13"):
                continue                                         # annual averages / semi-annual skipped
            ot = datetime(int(d["year"]), int(per[1:]), 1, tzinfo=timezone.utc)
            v = (d.get("value") or "").strip()
            try:
                val = float(v)
            except ValueError:
                val = None
            notes = tuple(f"footnote:{f['code']}" for f in d.get("footnotes", []) if f and f.get("code"))
            if meta["revised"]:
                notes += ("latest_vintage_only:revised_series",)
            out.append(Observation(f"BLS:{sid}", "value", val, meta["unit"], None, "monthly", ot.isoformat(),
                                   max(ot, rt).isoformat(), ot.isoformat(), retrieval_time, SOURCE_ID, snapshot_id,
                                   missing_reason=None if val is not None else f"no value ({v or 'blank'})", transformations=notes))
    out.sort(key=lambda o: (o.series_id, o.observation_time))
    return out


def merge(obs_lists: list[list[Observation]]) -> list[Observation]:
    """Merge snapshots covering different year windows; on overlap the later retrieval wins."""
    best = {}
    for xs in obs_lists:
        for o in xs:
            k = (o.series_id, o.observation_time)
            if k not in best or (o.retrieval_time or "") >= (best[k].retrieval_time or ""):
                best[k] = o
    return sorted(best.values(), key=lambda o: (o.series_id, o.observation_time))


def assumed_available(series_id: str, month: str) -> str:
    """ASSUMPTION for historical studies: a month's value is usable from the first day of month+2 (UTC).
    Conservative vs the usual release (mid month+1). Payrolls/SA CPI remain revision-biased (latest vintage)."""
    y, m = int(month[:4]), int(month[5:7])
    m += 2
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return datetime(y, m, 1, tzinfo=timezone.utc).isoformat()
