"""Fetch and validate reference data from licence-cleared sources:
US Treasury par yield curve (CC0) and ECB euro reference rates (reproduction
permitted with attribution). Stores snapshots (contracts permit storage),
parses to Observations, runs series validation, prints a JSON summary.

Usage: .venv/bin/python scripts/fetch_reference_data.py [--year 2026]
"""
import argparse
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.adapters import ecb_fx, treasury as TSY           # noqa: E402
from agent.core.validation import validate_series            # noqa: E402
from agent.snapshots import SnapshotStore                     # noqa: E402


def summarise(findings):
    from collections import Counter
    c = Counter((f["check"], f["status"]) for f in findings)
    return {f"{k[0]}:{k[1]}": v for k, v in sorted(c.items())} | {"examples": findings[:3]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026)
    a = ap.parse_args()
    base = Path(__file__).resolve().parent.parent
    st = SnapshotStore(base)
    bid = uuid.uuid4().hex[:12]
    out = {}
    e = st.fetch_and_store(f"us_treasury_par_yield:{a.year}", TSY.url(a.year), "csv", batch_id=bid)
    if e["status"] == "ok":
        o = TSY.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"])
        ten = TSY.latest_on_or_before(o, "10 Yr", "9999-12-31")
        out["treasury"] = {"snapshot_id": e["snapshot_id"], "observations": len(o),
                           "latest_10y": [ten.observation_time, ten.value] if ten else None,
                           "validation": summarise(validate_series(o, max_gap_days=5))}
    else:
        out["treasury"] = {"status": e["status"], "error": e["error"]}
    e = st.fetch_and_store("ecb_eurofxref:hist90d", ecb_fx.URL_90D, "xml", batch_id=bid)
    if e["status"] == "ok":
        o = ecb_fx.parse(st.load_bytes(e), e["snapshot_id"], e["retrieved_at_utc"])
        usd = sorted((x for x in o if x.series_id == "FX:EURUSD"), key=lambda x: x.observation_time)
        out["ecb"] = {"snapshot_id": e["snapshot_id"], "observations": len(o), "latest_EURUSD": [usd[-1].observation_time, usd[-1].value],
                      "validation": summarise(validate_series(o, max_gap_days=5))}
    else:
        out["ecb"] = {"status": e["status"], "error": e["error"]}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
