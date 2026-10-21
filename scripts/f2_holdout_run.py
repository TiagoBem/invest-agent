#!/usr/bin/env python3
"""ONE-SHOT F2 holdout run per docs/protocols/F2_HOLDOUT_PROTOCOL.md. Refuses to run unless every frozen hash matches,
the protocol is committed and unmodified, and no H-SF2-* holdout touch exists. Writes the touches BEFORE computing."""
import gzip, hashlib, json, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.hypotheses.registry import HypothesisRegistry
from agent.studies import STUDIES_BASE, fundamental_quarterly as FQ, f2_holdout as H

PROTOCOL = ROOT / "docs/protocols/F2_HOLDOUT_PROTOCOL.md"
FROZEN = ROOT / "docs/protocols/F2_HOLDOUT_FROZEN.json"
OUT_JSON = ROOT / "reports/F2_holdout_2026-10-21.json"
FC_STORE = Path("/workspace/data-cache/sec/derived/f2_holdout_forecasts_2026-10-21.jsonl.gz")
HIDS = {"OLS": "H-SF2-OLS", "SRWD": "H-SF2-SRWD", "RW": "H-SF2-RW"}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def preflight(reg):
    fz = json.loads(FROZEN.read_text())
    errs = []
    for p, h in fz["data_sha256"].items():
        if sha(p) != h:
            errs.append(f"data hash mismatch {p}")
    for p, h in fz["code_sha256"].items():
        if sha(ROOT / p) != h:
            errs.append(f"code hash mismatch {p}")
    if git("status", "--porcelain", "--", "docs/protocols", "agent/studies", "scripts/f2_holdout_run.py"):
        errs.append("protocol/code paths not committed")
    if sha(PROTOCOL) != fz["protocol_sha256"]:
        errs.append("protocol changed after freezing")
    for hid in HIDS.values():
        if reg.holdout_touched(hid):
            errs.append(f"{hid} holdout already touched")
    if OUT_JSON.exists() or FC_STORE.exists():
        errs.append("holdout outputs already exist (run once only)")
    return fz, errs


def main():
    reg = HypothesisRegistry(STUDIES_BASE / "hypotheses/registry.jsonl")
    fz, errs = preflight(reg)
    if errs:
        raise SystemExit("REFUSED: " + "; ".join(errs))
    head = git("rev-parse", "HEAD")
    now = datetime.now(ZoneInfo("Europe/Lisbon")).isoformat(timespec="seconds")
    for m, hid in HIDS.items():
        reg.touch_holdout(hid, "one-shot F2 holdout authorised by Tiago (t14u), protocol " + fz["protocol_sha256"][:16],
                          {"model": m, "code_commit": head, "protocol_sha256": fz["protocol_sha256"]}, [H.HOLDOUT["origin_from"], H.HOLDOUT["origin_to"]])
    rows = FQ.load_rows()
    in_win = [r for r in rows if H.HOLDOUT["origin_from"] <= r["origin"] <= H.HOLDOUT["origin_to"]]
    F = H.forecasts(rows, H.in_holdout, [2024, 2025, 2026])
    with gzip.open(FC_STORE, "wt") as fo:
        for f in F:
            fo.write(json.dumps({k: v for k, v in f.items() if k != "beta"}) + "\n")
    res = {"generated": now, "code_commit": head, "protocol_sha256": fz["protocol_sha256"], "forecast_store": str(FC_STORE),
           "forecast_store_sha256": sha(FC_STORE), "holdout": H.HOLDOUT,
           "counts": {"rows_origin_in_window_with_outcome_any_date": len(in_win), "evaluated": len(F),
                      "excluded_outcome_after_2026_09_30": sum(1 for r in in_win if r["outcome_filed"] > H.HOLDOUT["outcome_filed_to"]),
                      "excluded_g1_missing": sum(1 for r in in_win if r["outcome_filed"] <= H.HOLDOUT["outcome_filed_to"] and r["g1"] is None)},
           "betas": {Y: next(f["beta"] for f in F if f["Y"] == Y) for Y in sorted({f["Y"] for f in F})},
           "primary": {}, "secondary": {}}
    for m in ("OLS", "SRWD", "RW"):
        s = H.summary(F, m, "SRW"); ok, need = H.passes(s); s["passes"] = ok; s["quarters_needed"] = need
        (res["primary"] if m == "OLS" else res["secondary"])[f"{m}_vs_SRW"] = s
        reg.record_holdout_result(HIDS[m], {k: v for k, v in s.items() if k not in ("by_quarter",)}, ok, fz["decision_rule"])
    for a, b in (("OLS", "SRWD"), ("OLS", "RW")):
        s = H.summary(F, a, b); res["secondary"][f"{a}_vs_{b}"] = s
    res["secondary"]["SRW_coverage80"] = H.summary(F, "SRW", "SRW")["coverage80"]
    OUT_JSON.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({"evaluated": len(F), "OLS_pass": res["primary"]["OLS_vs_SRW"]["passes"]}))


if __name__ == "__main__":
    main()
