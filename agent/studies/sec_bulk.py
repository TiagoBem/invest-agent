"""Extract a compact, point-in-time-ready annual fact table from SEC companyfacts.zip (bulk, one request; SEC data is
public information). Every kept fact retains its filing date ('filed'), form and accession, so any value can be
reconstructed as known at a date D (latest filing with filed <= D).

Kept: 10-K / 10-K/A facts; durations 350-380 days for flow concepts; instants for stock concepts; dei cover-page shares
outstanding (any form, instant)."""
import gzip
import json
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

ZIP = Path("/workspace/data-cache/sec/companyfacts.zip")
OUT = Path("/workspace/data-cache/sec/derived/annual_v1.jsonl.gz")
REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
           "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "RevenuesNetOfInterestExpense")
FLOW = REVENUE + ("EarningsPerShareDiluted", "EarningsPerShareBasic", "NetIncomeLoss", "NetCashProvidedByUsedInOperatingActivities",
                  "PaymentsForRepurchaseOfCommonStock", "ProceedsFromIssuanceOfCommonStock", "PaymentsOfDividendsCommonStock",
                  "WeightedAverageNumberOfDilutedSharesOutstanding")
STOCK = ("Assets", "StockholdersEquity")
FORMS = {"10-K", "10-K/A"}


def _dur(f):
    try:
        return (date.fromisoformat(f["end"]) - date.fromisoformat(f["start"])).days
    except (KeyError, ValueError):
        return None


def extract_one(name: str):
    with zipfile.ZipFile(ZIP) as z:
        try:
            d = json.loads(z.read(name))
        except Exception:
            return None
    g = d.get("facts", {}).get("us-gaap", {})
    out = {}
    for c in FLOW + STOCK:
        if c not in g:
            continue
        for unit, fs in g[c]["units"].items():
            if unit not in ("USD", "USD/shares", "shares"):
                continue
            keep = []
            for f in fs:
                if f.get("form") not in FORMS:
                    continue
                if c in STOCK:
                    if "start" in f:
                        continue
                    keep.append([None, f["end"], f["val"], f["filed"], f["form"], f.get("accn")])
                else:
                    dd = _dur(f)
                    if dd is not None and 350 <= dd <= 380:
                        keep.append([f["start"], f["end"], f["val"], f["filed"], f["form"], f.get("accn")])
            if keep:
                out[c] = keep
    dei = d.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    if dei:
        out["dei:SharesOutstanding"] = [[None, f["end"], f["val"], f["filed"], f.get("form"), f.get("accn")] for f in dei]
    if not out:
        return None
    return {"cik": d.get("cik"), "name": d.get("entityName"), "facts": out}


def build(workers=6):
    with zipfile.ZipFile(ZIP) as z:
        names = [n for n in z.namelist() if n.endswith(".json")]
    n_ok = 0
    with gzip.open(OUT, "wt") as fo, ProcessPoolExecutor(workers) as ex:
        for r in ex.map(extract_one, names, chunksize=64):
            if r:
                fo.write(json.dumps(r, separators=(",", ":")) + "\n")
                n_ok += 1
    return {"files": len(names), "companies_with_facts": n_ok}


if __name__ == "__main__":
    print(build())
