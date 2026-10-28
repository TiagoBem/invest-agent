"""Stage 1: fetch and PIN the run's input snapshots (licence-checked by SnapshotStore before any network access).

Recovery: daily/<as_of>/inputs.json pins snapshot ids and the information cutoff. A re-run with the same as_of
reuses them unless refresh=True, so request ids (which hash the packets) are reproduced and queued host-session
answers are picked up."""
import json
import os
import time
from datetime import date
from pathlib import Path

from ..adapters import ecb_fx as ECB, treasury as TSY
from ..analytics import screen as S
from urllib.parse import urlparse

from ..common import config
from ..common.fetch import fetch as default_fetch
from ..common.timeutil import iso_lisbon, now_utc
from ..snapshots import SnapshotStore
from ..sources import cik10, sec_companyfacts_url
from .free_evidence import collect_live, empty_free_evidence

FRAMES_PERIOD = "CY2024"


def run_dir(base: Path, as_of: str) -> Path:
    return Path(base) / "daily" / as_of


def _rec(e):
    return {k: e.get(k) for k in ("snapshot_id", "source_key", "url", "status", "http_status", "error", "sha256", "retrieved_at_utc")}


def fetch_inputs(base: Path, as_of: str, n_universe: int = 25, fetcher=default_fetch, sec_sleep: float = 0.25,
                 refresh: bool = False, cutoff: str | None = None, free_evidence: dict | None = None) -> dict:
    """SEC fetches run only when SEC_CONTACT_EMAIL is configured; otherwise (and on any SEC fetch failure) the latest
    pinned OK snapshot for the same source key is used and labelled pinned_fallback with its original retrieval time."""
    p = run_dir(base, as_of) / "inputs.json"
    if p.exists() and not refresh:
        d = json.loads(p.read_text())
        d["reused"] = True
        return d
    st = SnapshotStore(base)
    batch = f"daily-{as_of}"
    year = date.fromisoformat(as_of).year
    sec_ok = config.sec_contact_email() is not None
    got, failures, fallbacks = {}, [], []
    net = {"requests": 0, "attempts": 0, "by_host": {}, "bytes": 0}

    def counting(url, headers=None, **kw):
        r = fetcher(url, headers=headers, **kw)
        host = urlparse(url).hostname or "?"
        net["requests"] += 1
        net["attempts"] += r.attempts or 0
        net["by_host"][host] = net["by_host"].get(host, 0) + 1
        net["bytes"] += len(r.body or b"")
        return r

    def fallback(name, key, why):
        e = st.latest_ok(key)
        if e:
            rec = dict(_rec(e), pinned_fallback=True, fallback_reason=why)
            got[name] = rec
            fallbacks.append({"name": name, "source_key": key, "snapshot_id": e["snapshot_id"],
                              "retrieved_at_utc": e["retrieved_at_utc"], "reason": why})
            return e
        got[name] = {"source_key": key, "status": "unavailable", "snapshot_id": None, "error": why}
        failures.append(got[name])
        return None

    def take(name, key, url, ext, sec=False):
        if sec and not sec_ok:
            return fallback(name, key, config.sec_status())
        e = st.fetch_and_store(key, url, ext, fetcher=counting, batch_id=batch)
        if sec:
            time.sleep(sec_sleep)            # polite: well under the SEC 10 requests/s limit
        if e["status"] != "ok":
            failures.append(_rec(e))
            if sec:
                return fallback(name, key, f"fetch {e['status']}: {e.get('error')}")
            got[name] = _rec(e)
            return None
        got[name] = _rec(e)
        return e

    take("treasury", f"us_treasury_par_yield:{year}", TSY.url(year), "csv")
    take("ecb", "ecb_eurofxref:hist90d", ECB.URL_90D, "xml")
    frames = []
    for tag in S.FRAME_TAGS:
        e = take(f"frames:{tag}", f"sec_frames:{tag}:{FRAMES_PERIOD}", S.frames_url(tag, FRAMES_PERIOD), "json", sec=True)
        if e is not None:
            fr = json.loads(st.load_bytes(e))
            fr["tag"] = tag
            frames.append(fr)
    universe = S.build_universe(frames, n_universe) if frames else []
    for u in universe:
        take(f"companyfacts:{u['cik']}", f"sec_companyfacts:CIK{cik10(u['cik'])}", sec_companyfacts_url(u["cik"]), "json", sec=True)
    provisional = cutoff or iso_lisbon(now_utc())
    if free_evidence is not None:
        fe = free_evidence
    elif os.environ.get("INVEST_AGENT_DAILY_BOX_ENV") == "1":
        fe = collect_live(base, as_of, counting, provisional, universe=universe)
    else:
        fe = empty_free_evidence(as_of)
    t = now_utc()
    d = {"schema": "daily_inputs/2", "as_of": as_of, "batch_id": batch, "frames_period": FRAMES_PERIOD, "n_universe": n_universe,
         "snapshots": got, "universe": universe, "fetch_failures": failures, "pinned_fallbacks": fallbacks,
         "sec_status": config.sec_status(), "network": net, "free_evidence": fe,
         "information_cutoff": cutoff or iso_lisbon(t), "pinned_at_lisbon": iso_lisbon(t), "reused": False}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, sort_keys=True))
    return d
