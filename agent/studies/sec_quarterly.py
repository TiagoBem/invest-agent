"""Quarterly revenue facts from SEC companyfacts.zip (bulk file already cached; no network). Keeps 3-month (80-100 day)
revenue facts from 10-Q/10-K (+ amendments) with filing dates, and annual (350-380 day) facts from 10-K to DERIVE a
missing fiscal Q4 = FY - (Q1+Q2+Q3), stamped with the 10-K filing date (the earliest date all parts were public)."""
import gzip, json, zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

from .sec_bulk import ZIP, REVENUE, _dur

OUT = Path("/workspace/data-cache/sec/derived/quarterly_rev_v1.jsonl.gz")
FORMS = {"10-Q", "10-Q/A", "10-K", "10-K/A"}


def extract_one(name):
    with zipfile.ZipFile(ZIP) as z:
        try:
            d = json.loads(z.read(name))
        except Exception:
            return None
    g = d.get("facts", {}).get("us-gaap", {})
    out = {}
    for c in REVENUE:
        if c not in g:
            continue
        q, a = [], []
        for f in g[c]["units"].get("USD", []):
            if f.get("form") not in FORMS:
                continue
            dd = _dur(f)
            if dd is None:
                continue
            if 80 <= dd <= 100:
                q.append([f["start"], f["end"], f["val"], f["filed"], f["form"]])
            elif 350 <= dd <= 380 and f["form"].startswith("10-K"):
                a.append([f["start"], f["end"], f["val"], f["filed"], f["form"]])
        if q:
            out[c] = {"q": q, "a": a}
    return {"cik": d.get("cik"), "facts": out} if out else None


def build(workers=6):
    with zipfile.ZipFile(ZIP) as z:
        names = [n for n in z.namelist() if n.endswith(".json")]
    n = 0
    with gzip.open(OUT, "wt") as fo, ProcessPoolExecutor(workers) as ex:
        for r in ex.map(extract_one, names, chunksize=64):
            if r:
                fo.write(json.dumps(r, separators=(",", ":")) + "\n"); n += 1
    return {"files": len(names), "companies": n}


if __name__ == "__main__":
    print(build())
