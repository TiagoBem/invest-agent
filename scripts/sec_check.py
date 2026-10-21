#!/usr/bin/env python3
"""Real SEC integration check (standalone; NOT the daily path). Loads SEC_CONTACT_EMAIL via agent.common.settings
(process env > box env file), sends a fair-access User-Agent, spaces requests >= 1 s (SEC limit: 10 req/s), stores
responses as pinned snapshots in studies/ and writes metadata only (status, latency, sha256, bytes) to
reports/sec_check_<UTC>.json. The contact address is never printed."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.common import config, settings  # noqa: E402
from agent.snapshots import SnapshotStore  # noqa: E402
from agent.studies import STUDIES_BASE  # noqa: E402

REQS = [("sec_tickers:company_tickers", "https://www.sec.gov/files/company_tickers.json"),
        ("sec_companyfacts:CIK0000320193", "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json")]


def main():
    origin = settings.load(["SEC_CONTACT_EMAIL"])["SEC_CONTACT_EMAIL"]
    print("SEC_CONTACT_EMAIL origin:", origin, "| sec_status:", config.sec_status().split(":")[0])
    st = SnapshotStore(STUDIES_BASE)
    out = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "contact_origin": origin,
           "user_agent_shape": "invest-agent/0.2 personal research <contact email>", "results": []}
    for i, (key, url) in enumerate(REQS):
        if i:
            time.sleep(1.0)
        e = st.fetch_and_store(key, url, "json", attempts=2)
        r = {k: e.get(k) for k in ("source_key", "url", "http_status", "status", "elapsed_ms", "attempts", "sha256", "bytes",
                                   "snapshot_id", "retrieved_at_lisbon", "error")}
        if e.get("path"):
            body = json.loads(st.load_bytes(e))
            r["schema_check"] = (f"{len(body)} tickers" if key.startswith("sec_tickers") else
                                 f"entityName={body.get('entityName')!r}, taxonomies={sorted(body.get('facts', {}))}")
        out["results"].append(r)
        print(r["source_key"], r["http_status"], r["status"], f"{r['elapsed_ms']} ms", r["bytes"], (r["sha256"] or "")[:16],
              r.get("schema_check", ""))
    p = ROOT / "reports" / f"sec_check_{out['run_utc'][:19].replace(':', '').replace('-', '')}Z.json"
    p.write_text(json.dumps(out, indent=1))
    print(p)
    return 0 if all(r["status"] == "ok" for r in out["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
