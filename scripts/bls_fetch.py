#!/usr/bin/env python3
"""Pin BLS v1 vintages (allowlisted CPI / labour series) into the STUDIES snapshot store. Standalone; not daily.
Uses 4 of the 25 unregistered daily queries (10-year windows 1987..2026), >= 1 s apart."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.adapters import AdapterError, bls  # noqa: E402
from agent.snapshots import SnapshotStore  # noqa: E402
from agent.studies import STUDIES_BASE  # noqa: E402

WINDOWS = [(1987, 1996), (1997, 2006), (2007, 2016), (2017, 2026)]


def main():
    st = SnapshotStore(STUDIES_BASE)
    rep = []
    for k, (a, b) in enumerate(WINDOWS):
        if k:
            time.sleep(1.0)
        p = bls.payload(start=a, end=b)
        rec = st.fetch_and_store(f"bls:v1:{a}-{b}", bls.source_url(p), "json", fetcher=bls.post_fetcher(p))
        row = {"window": f"{a}-{b}", "status": rec.get("status"), "http": rec.get("http_status"), "ms": rec.get("elapsed_ms"),
               "sha256": rec.get("sha256"), "bytes": rec.get("bytes")}
        if rec.get("status") == "ok":
            try:
                obs = bls.parse(st.load_bytes(rec), rec["snapshot_id"], rec["retrieved_at_utc"])
                row["obs"] = len(obs)
            except AdapterError as e:
                row["parse_error"] = str(e)
        rep.append(row)
    out = ROOT / "reports" / f"bls_fetch_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return 0 if all(r["status"] == "ok" and "obs" in r for r in rep) else 1


if __name__ == "__main__":
    sys.exit(main())
