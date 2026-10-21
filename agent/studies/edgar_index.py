"""EDGAR full-index master.gz (public SEC data; SEC fair-access policy: declared User-Agent with contact from env
SEC_CONTACT_EMAIL, <= 10 requests/s — we use 1 request / 2 s). Quarters 2009Q1..2023Q4 only (dev range for H-NT; the
F1 vault origins >= 2024 are not needed). Raw files kept verbatim with sha256 in /workspace/data-cache/sec/full-index/.
Derived: NT 10-K / NT 10-Q filings (CIK, form, date filed) -> nt_filings_v1.jsonl.gz."""
import gzip, hashlib, json, os, time, urllib.request
from pathlib import Path

ROOT = Path("/workspace/data-cache/sec/full-index")
OUT = Path("/workspace/data-cache/sec/derived/nt_filings_v1.jsonl.gz")
NT_FORMS = {"NT 10-K", "NT 10-Q", "NT 10-K/A", "NT 10-Q/A"}


def fetch(first=2009, last=2023, pause=2.0):
    ua = os.environ.get("SEC_CONTACT_EMAIL", "")
    if not ua or "example" in ua or ua.endswith(".invalid"):
        raise SystemExit("SEC_CONTACT_EMAIL not set (fail closed)")
    ROOT.mkdir(parents=True, exist_ok=True)
    man = ROOT / "manifest.jsonl"
    for y in range(first, last + 1):
        for q in range(1, 5):
            f = ROOT / f"{y}Q{q}_master.gz"
            if f.exists():
                continue
            url = f"https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/master.gz"
            req = urllib.request.Request(url, headers={"User-Agent": f"invest-agent research {ua}"})
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=120) as r:
                        b = r.read(); lm = r.headers.get("Last-Modified")
                    break
                except Exception as e:  # noqa: BLE001
                    if attempt == 2:
                        raise
                    time.sleep(10 * (attempt + 1))
            f.write_bytes(b)
            with man.open("a") as m:
                m.write(json.dumps({"file": f.name, "url": url, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b),
                                    "last_modified": lm, "retrieved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
            time.sleep(pause)


def extract():
    n = 0
    with gzip.open(OUT, "wt") as fo:
        for f in sorted(ROOT.glob("*_master.gz")):
            with gzip.open(f, "rt", errors="replace") as fh:
                for line in fh:
                    p = line.rstrip("\n").split("|")
                    if len(p) == 5 and p[2] in NT_FORMS:
                        fo.write(json.dumps({"cik": int(p[0]), "form": p[2], "filed": p[3]}) + "\n"); n += 1
    return n


if __name__ == "__main__":
    fetch(); print({"nt_filings": extract()})
