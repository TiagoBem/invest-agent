"""Polite fetch of the CFTC historical compressed COT files (one GET per file, >= 1.5 s apart). Raw files are stored
append-only under RAW/<retrieval date>/ with sha256, size, Last-Modified and URL in manifest.jsonl (never overwritten)."""
import hashlib, json, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://www.cftc.gov/files/dea/history/"
ROOT = Path("/workspace/data-cache/cftc")
RAW = ROOT / "raw"
UA = "invest-agent research (non-commercial; public-domain CFTC data)"
REPORTS = {   # report key -> (history bundle, yearly pattern)
    "legacy_fut": ("deacot1986_2016.zip", "deacot{y}.zip"),
    "legacy_com": ("deahistfo_1995_2016.zip", "deahistfo{y}.zip"),
    "disagg_fut": ("fut_disagg_txt_hist_2006_2016.zip", "fut_disagg_txt_{y}.zip"),
    "disagg_com": ("com_disagg_txt_hist_2006_2016.zip", "com_disagg_txt_{y}.zip"),
    "tff_fut": ("fin_fut_txt_2006_2016.zip", "fut_fin_txt_{y}.zip"),
    "tff_com": ("fin_com_txt_2006_2016.zip", "com_fin_txt_{y}.zip"),
}


def files(last_year=2026):
    for k, (h, pat) in REPORTS.items():
        yield k, h
        for y in range(2017, last_year + 1):
            yield k, pat.format(y=y)


def fetch_all(day=None, sleep=1.5):
    day = day or datetime.now(timezone.utc).date().isoformat()
    d = RAW / day
    d.mkdir(parents=True, exist_ok=True)
    man = ROOT / "manifest.jsonl"
    n = 0
    for k, name in files():
        p = d / name
        if p.exists():
            continue
        time.sleep(sleep)
        req = urllib.request.Request(BASE + name, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            body, lm = r.read(), r.headers.get("Last-Modified")
        tmp = p.with_suffix(".part")
        tmp.write_bytes(body)
        tmp.rename(p)
        rec = {"report": k, "file": name, "url": BASE + name, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "last_modified": lm, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "path": str(p)}
        with open(man, "a") as f:
            f.write(json.dumps(rec) + "\n")
        n += 1
        print(k, name, len(body), flush=True)
    return n


if __name__ == "__main__":
    fetch_all()
