#!/usr/bin/env python3
"""Polite one-off fetch of SEC 'Insider Transactions Data Sets' (Forms 3/4/5, public domain) — one GET per quarterly
file, >= 1.2 s apart, declared User-Agent from SEC_CONTACT_EMAIL (env). Writes a vintage record with sha256 per file."""
import hashlib, json, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path("/workspace/data-cache/sec/form345")
INDEX = "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"


def get(url, ua):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(), dict(r.headers)


def main():
    ua = f"invest-agent research {os.environ['SEC_CONTACT_EMAIL']}"
    CACHE.mkdir(parents=True, exist_ok=True)
    html, _ = get(INDEX, ua)
    links = sorted(set(re.findall(r'href="(/files/[^"]*?(\d{4}q\d)_form345\.zip)"', html.decode())), key=lambda t: t[1])
    rec = {"source": "sec_edgar insider transactions data sets", "index": INDEX, "files": {}}
    for path, q in links:
        f = CACHE / f"{q}_form345.zip"
        if not f.exists():
            time.sleep(1.2)
            body, h = get("https://www.sec.gov" + path, ua)
            f.write_bytes(body)
            (CACHE / f"{q}.last_modified").write_text(h.get("Last-Modified", ""))
        rec["files"][q] = {"url": "https://www.sec.gov" + path, "bytes": f.stat().st_size,
                           "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                           "last_modified": (CACHE / f"{q}.last_modified").read_text() if (CACHE / f"{q}.last_modified").exists() else None}
        print(q, rec["files"][q]["bytes"], flush=True)
    rec["retrieved_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (ROOT / "reports/data_vintages/sec_form345_2026-10-20.json").write_text(json.dumps(rec, indent=1))


if __name__ == "__main__":
    sys.exit(main())
