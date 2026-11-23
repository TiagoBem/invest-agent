"""Gross-profit facts from SEC companyfacts (bulk zip already held; SEC data is public information), for the ML4T
gross-profitability factor (plan ML4T-2026-11-22, D-173). Same conventions as `sec_bulk`: only 10-K / 10-K/A facts,
annual durations (350-380 days), every fact keeps its filing date so values can be rebuilt as known at a date D.

Kept concepts: GrossProfit, CostOfRevenue, CostOfGoodsAndServicesSold, CostOfGoodsSold (us-gaap, USD).
Output: /workspace/data-cache/sec/derived/annual_gp_v1.jsonl.gz (outside git; rebuilt from the zip)."""
import gzip
import json
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .sec_bulk import ZIP, _dur

OUT = Path("/workspace/data-cache/sec/derived/annual_gp_v1.jsonl.gz")
CONCEPTS = ("GrossProfit", "CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold")
FORMS = {"10-K", "10-K/A"}


def extract_one(name: str, zip_path=ZIP):
    with zipfile.ZipFile(zip_path) as z:
        try:
            d = json.loads(z.read(name))
        except Exception:
            return None
    g = d.get("facts", {}).get("us-gaap", {})
    out = {}
    for c in CONCEPTS:
        fs = g.get(c, {}).get("units", {}).get("USD", [])
        keep = [[f["start"], f["end"], f["val"], f["filed"], f["form"], f.get("accn")] for f in fs
                if f.get("form") in FORMS and (_dur(f) or 0) and 350 <= _dur(f) <= 380]
        if keep:
            out[c] = keep
    if not out or d.get("cik") is None:
        return None
    return {"cik": d.get("cik"), "facts": out}


def build(workers=6, zip_path=ZIP, out=OUT):
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.endswith(".json")]
    n_ok = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with gzip.open(tmp, "wt") as fo, ProcessPoolExecutor(workers) as ex:
        for r in ex.map(extract_one, names, chunksize=64):
            if r:
                fo.write(json.dumps(r, separators=(",", ":")) + "\n")
                n_ok += 1
    tmp.replace(out)
    return {"files": len(names), "companies_with_gp_facts": n_ok, "out": str(out)}


if __name__ == "__main__":
    print(build())
