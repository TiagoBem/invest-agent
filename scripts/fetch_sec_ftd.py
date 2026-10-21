#!/usr/bin/env python3
"""Polite fetch of SEC 'Fails-to-Deliver Data' (public information on sec.gov; NSCC CNS fails with the previous-day
closing price). One GET per half-month file, >= 1.2 s apart, declared User-Agent from SEC_CONTACT_EMAIL (env).
Cache outside the repo: /workspace/data-cache/sec/ftd. Writes a vintage record (url, bytes, sha256, Last-Modified)
to reports/data_vintages/sec_ftd_<date>.json. Skips files already cached (FTD files are not revised in place)."""
import hashlib, json, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path("/workspace/data-cache/sec/ftd")
INDEX = "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data"


def get(url, ua):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(), dict(r.headers)


def main():
    ua = f"invest-agent research {os.environ['SEC_CONTACT_EMAIL']}"
    CACHE.mkdir(parents=True, exist_ok=True)
    html, _ = get(INDEX, ua)
    links = sorted(set(re.findall(r'href="(/files/data/[^"]*?/(cnsfails\d{6}[ab]?(?:_0)?|cnsp_sec_fails_\d{4}q\d)\.zip)"', html.decode())), key=lambda t: t[1])
    rec = {"source": "sec fails-to-deliver data", "index": INDEX, "files": {}}
    for path, name in links:
        f = CACHE / f"{name}.zip"
        meta = CACHE / f"{name}.last_modified"
        if not f.exists():
            time.sleep(1.2)
            try:
                body, h = get("https://www.sec.gov" + path, ua)
            except Exception as e:  # record and continue; never retry aggressively
                rec["files"][name] = {"url": "https://www.sec.gov" + path, "error": str(e)[:200]}
                print(name, "ERROR", e, flush=True)
                continue
            f.write_bytes(body)
            meta.write_text(h.get("Last-Modified", ""))
        rec["files"][name] = {"url": "https://www.sec.gov" + path, "bytes": f.stat().st_size,
                              "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                              "last_modified": meta.read_text() if meta.exists() else None}
        print(name, rec["files"][name]["bytes"], flush=True)
    rec["retrieved_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = ROOT / f"reports/data_vintages/sec_ftd_{datetime.now().date().isoformat()}.json"
    out.write_text(json.dumps(rec, indent=1))
    print("vintage", out)


if __name__ == "__main__":
    sys.exit(main())
