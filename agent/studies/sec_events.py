"""SEC corporate-event datasets with point-in-time timestamps (no prices).

insider: SEC Insider Transactions Data Sets (Forms 3/4/5). Open-market purchases (code P, acquired) and sales (code S,
  disposed) on non-derivative securities, aggregated per (issuer, filing date). Availability = FILING_DATE + 1 day
  00:00 UTC (the data sets carry the filing date, not the acceptance time; conservative). Only counts/sums are stored —
  no insider names or addresses (personal data stays out of the derived set and the repo).
corporate: from the companyfacts annual extract — buyback intensity (repurchases / assets) and net share issuance
  (cover-page shares vs one year earlier) per 10-K, available from the 10-K filing date + 1 day."""
import csv
import gzip
import io
import json
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

F345 = Path("/workspace/data-cache/sec/form345")
OUT_INSIDER = Path("/workspace/data-cache/sec/derived/insider_events_v1.jsonl.gz")
OUT_CORP = Path("/workspace/data-cache/sec/derived/corporate_events_v1.jsonl.gz")
csv.field_size_limit(10 ** 8)


def _iso(d):
    return datetime.strptime(d, "%d-%b-%Y").date().isoformat() if d else None


def _tsv(z, name):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t", quoting=csv.QUOTE_NONE)


def insider_quarter(path):
    z = zipfile.ZipFile(path)
    sub = {r["ACCESSION_NUMBER"]: r for r in _tsv(z, "SUBMISSION.tsv") if r["DOCUMENT_TYPE"] in ("4", "4/A")}
    rel = defaultdict(set)
    for r in _tsv(z, "REPORTINGOWNER.tsv"):
        if r["ACCESSION_NUMBER"] in sub:
            rel[r["ACCESSION_NUMBER"]].update(x.strip().lower() for x in (r["RPTOWNER_RELATIONSHIP"] or "").split(","))
    agg = {}
    for r in _tsv(z, "NONDERIV_TRANS.tsv"):
        a = r["ACCESSION_NUMBER"]
        if a not in sub or r["TRANS_CODE"] not in ("P", "S"):
            continue
        try:
            sh, px = float(r["TRANS_SHARES"] or 0), float(r["TRANS_PRICEPERSHARE"] or 0)
        except ValueError:
            continue
        s = sub[a]
        k = (s["ISSUERCIK"].lstrip("0"), _iso(s["FILING_DATE"]))
        e = agg.setdefault(k, {"cik": k[0], "symbol": (s["ISSUERTRADINGSYMBOL"] or "").upper(), "filed": k[1],
                               "available_utc": (datetime.fromisoformat(k[1]) + timedelta(days=1)).isoformat() + "Z",
                               "buy_filings": set(), "sell_filings": set(), "buy_usd": 0.0, "sell_usd": 0.0,
                               "officer_buy": False, "director_buy": False, "amend": False, "first_trans": None})
        if r["TRANS_CODE"] == "P" and r["TRANS_ACQUIRED_DISP_CD"] == "A":
            e["buy_filings"].add(a); e["buy_usd"] += sh * px
            e["officer_buy"] |= "officer" in rel[a]; e["director_buy"] |= "director" in rel[a]
        elif r["TRANS_CODE"] == "S" and r["TRANS_ACQUIRED_DISP_CD"] == "D":
            e["sell_filings"].add(a); e["sell_usd"] += sh * px
        e["amend"] |= s["DOCUMENT_TYPE"] == "4/A"
        td = _iso(r["TRANS_DATE"]) if r["TRANS_DATE"] else None
        if td and (e["first_trans"] is None or td < e["first_trans"]):
            e["first_trans"] = td
    for e in agg.values():
        e["n_buy_filings"], e["n_sell_filings"] = len(e.pop("buy_filings")), len(e.pop("sell_filings"))
    return list(agg.values())


def build_insider():
    OUT_INSIDER.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with gzip.open(OUT_INSIDER, "wt") as f:
        for p in sorted(F345.glob("*_form345.zip")):
            for e in insider_quarter(p):
                f.write(json.dumps(e) + "\n"); n += 1
    return n


def build_corporate(rows):
    """rows: fundamental_forecast.load_rows() output (origin = 10-K filing date)."""
    n = 0
    with gzip.open(OUT_CORP, "wt") as f:
        for r in rows:
            e = {"cik": r["cik"], "fy_end": r["end"], "filed": r["origin"],
                 "available_utc": (datetime.fromisoformat(r["origin"]) + timedelta(days=1)).isoformat() + "Z",
                 "buyback_to_assets": r.get("buyback"), "net_issuance_ln": r.get("issuance")}
            f.write(json.dumps(e) + "\n"); n += 1
    return n
