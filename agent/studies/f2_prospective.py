"""PROSPECTIVE F2 (t16u): forecasts of next-quarter YoY revenue growth registered BEFORE the target filings exist,
then scored automatically as filings arrive. First truly prospective validation of F2.

Frozen model (FROZEN_MODEL): the F2 OLS validated once on the 2024-10..2026-09 holdout (docs/protocols/F2_HOLDOUT_PROTOCOL.md,
reports/F2_holdout_2026-10-21.md), with its validated refit rule for origin year 2026: fit on rows of the FROZEN facts file
(quarterly_rev_v1, sha256 73007b19...) whose outcome was filed before 2026-01-01. `frozen_fit()` re-derives the coefficients
and must reproduce the betas stored in the holdout report exactly (checked, else refuse).

Features for each forecast come from a NEWER facts vintage (as filed up to that vintage). Selection: per firm, the latest
reported quarter q (unresolved: no filing of quarter q+1 yet) with g1 present, q end >= 2026-03-01, origin >= 2026-04-01, and
q+1 already ended at registration (end(q)+91d <= registration date). Target y = ln(R_{q+1}/R_{q-3}) on the q+1 filing's basis,
clipped to [-1, 1] -- identical to F2.

Registry: studies/forecasts/f2_prospective.jsonl, hash-chained (agent.common.hashchain format). Records: batch (model, data,
rules), forecast (one per firm), score (appended by the scorer), void (outcome filed on/before the registration date ->
cannot count as prospective). Nothing is ever rewritten."""
import gzip
import json
import math
import os
import fcntl
from datetime import date, timedelta
from pathlib import Path

from ..common import hashchain
from ..common.timeutil import iso_lisbon, iso_utc, now_utc
from . import fundamental_quarterly as FQ
from .fundamental_forecast import _q, ols

FROZEN_FACTS = Path("/workspace/data-cache/sec/derived/quarterly_rev_v1.jsonl.gz")
FROZEN_FACTS_SHA256 = "73007b19ecd834af5ced46f9ea8ebeaa6dc5f6fcd8cb707bfd0efd18569ba2cf"
FROZEN_MODEL = {"id": "F2-OLS/holdout-2026-10-21", "features": ["1", "g", "g1", "lvl"], "fit_rule": "outcome_filed < 2026-01-01, g1 present",
                "interval": "10%/90% training-residual quantiles (80% central)", "clip": [-1, 1], "min_q_rev": FQ.MIN_Q_REV,
                "holdout_report": "reports/F2_holdout_2026-10-21.json", "protocol_sha256": "e47e15af255fb5c71c964cfae55c567b3507c55d1f46981cbba7044e44c3f499"}
REGISTRY = Path(__file__).resolve().parents[2] / "studies" / "forecasts" / "f2_prospective.jsonl"


def sha256_file(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def frozen_fit(path=FROZEN_FACTS, fit_cut="2026-01-01"):
    train = [r for r in FQ.load_rows(path) if r["outcome_filed"] < fit_cut and r["g1"] is not None]
    X = [[1.0, r["g"], r["g1"], r["lvl"]] for r in train]
    b = ols(X, [r["y"] for r in train])
    res = [r["y"] - sum(c * v for c, v in zip(b, x)) for r, x in zip(train, X)]
    return {"beta": b, "q10": _q(res, .1), "q90": _q(res, .9), "n_train": len(train),
            "baseline_q": {"SRW": (_q([r["y"] for r in train], .1), _q([r["y"] for r in train], .9)),
                           "RW": (_q([r["y"] - r["lvl"] for r in train], .1), _q([r["y"] - r["lvl"] for r in train], .9)),
                           "SRWD": (_q([r["y"] - r["g"] for r in train], .1), _q([r["y"] - r["g"] for r in train], .9))}}


def select(rec, reg_date):
    """Latest unresolved quarter of one firm that qualifies; None otherwise."""
    f = FQ.QFirm(rec)
    rows = FQ.rows_for(f, keep_unresolved=True)
    if not rows:
        return None
    last = max(rows, key=lambda r: r["end"])
    if "y" in last or last["g1"] is None or last["end"] < "2026-03-01" or last["origin"] < "2026-04-01":
        return None
    tgt = (date.fromisoformat(last["end"]) + timedelta(91)).isoformat()
    if tgt > reg_date:
        return None
    return last, tgt


def make_forecast(row, tgt, fit, name=None):
    b = fit["beta"]
    yh = b[0] + b[1] * row["g"] + b[2] * row["g1"] + b[3] * row["lvl"]
    return {"record_type": "forecast", "forecast_id": f"F2P:{row['cik']}:{tgt[:7]}", "cik": row["cik"], "name": name,
            "base_quarter_end": row["end"], "target_quarter_end_approx": tgt, "origin_filed": row["origin"], "revenue_tag": row["tag"],
            "features": {"g": row["g"], "g1": row["g1"], "lvl": row["lvl"]},
            "forecast": {"OLS": yh, "SRW": 0.0, "RW": row["lvl"], "SRWD": row["g"]},
            "interval80": {"OLS": [yh + fit["q10"], yh + fit["q90"]]},
            "target": "ln(R_{q+1}/R_{q-3}) clipped to [-1,1], first filing reporting quarter q+1 (F2 definition)"}


def append_many(path, payloads):
    """Append several entries under one lock with one verification pass (same format as hashchain.append)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = []
    with open(str(path) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        v = hashchain.verify(path)
        if not v.ok:
            raise hashchain.IntegrityError(f"refusing to append: index {v.first_broken_index}: {v.reason}")
        idx, prev = v.entries, v.head_hash or hashchain.GENESIS_PREV_HASH
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            for p in payloads:
                t = now_utc()
                e = {k: val for k, val in p.items() if k != "entry_hash"}
                e.update(created_at_utc=iso_utc(t), created_at_lisbon=iso_lisbon(t), index=idx, prev_hash=prev)
                e["entry_hash"] = hashchain.compute_entry_hash(e)
                os.write(fd, hashchain.canonical_json(e) + b"\n")
                idx, prev = idx + 1, e["entry_hash"]
                out.append(e)
            os.fsync(fd)
        finally:
            os.close(fd)
    return out


def score_one(fc, rows_by_end, reg_date):
    """-> score/void/pending record for one forecast given the firm's current rows_for output (dict end -> row)."""
    r = rows_by_end.get(fc["base_quarter_end"])
    if not r or "y" not in r:
        return None
    if r["outcome_filed"] <= reg_date:
        return {"record_type": "void", "forecast_id": fc["forecast_id"], "reason": "outcome filed on/before registration date",
                "outcome_filed": r["outcome_filed"]}
    y = r["y"]
    lo, hi = fc["interval80"]["OLS"]
    return {"record_type": "score", "forecast_id": fc["forecast_id"], "outcome_filed": r["outcome_filed"], "y": y,
            "abs_err": {m: abs(y - v) for m, v in fc["forecast"].items()}, "covered80": lo <= y <= hi}


def evaluate(entries):
    """Aggregate scored forecasts (pre-registered rule H-SF2P-OLS)."""
    import random
    from statistics import fmean
    S = [e for e in entries if e["record_type"] == "score"]
    if not S:
        return {"n_scored": 0}
    ae = lambda m, xs: sum(x["abs_err"][m] for x in xs)  # noqa: E731
    out = {"n_scored": len(S), "n_void": sum(e["record_type"] == "void" for e in entries),
           "n_forecasts": sum(e["record_type"] == "forecast" for e in entries),
           "ratio": {f"{a}/{b}": ae(a, S) / ae(b, S) for a, b in (("OLS", "SRW"), ("OLS", "SRWD"), ("OLS", "RW"), ("SRWD", "SRW"))},
           "coverage80": fmean(1.0 if x["covered80"] else 0.0 for x in S), "mae_OLS": ae("OLS", S) / len(S)}
    rng = random.Random(20261021)
    vals = sorted(ae("OLS", bs) / max(ae("SRW", bs), 1e-12) for bs in ([rng.choice(S) for _ in S] for _ in range(2000)))
    out["OLS/SRW_ci95"] = [vals[50], vals[1949]]
    out["passes_rule"] = out["ratio"]["OLS/SRW"] < 1 and vals[1949] < 1
    return out
