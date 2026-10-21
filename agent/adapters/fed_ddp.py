"""Federal Reserve Board Data Download Program (DDP) — whole-release packages (SDMX-ML) (D-095).

Licence: federalreserve.gov Website Policies, "Copyright/trademark": "Unless otherwise indicated, information on
Board's website is in the public domain and may be copied and distributed without permission. Please cite to the
Board as the source of the information." Allowlisted releases/series only (Board-produced): H.10 (FX rates and
the nominal broad / AFE / EME dollar indexes, daily) and H.15 (selected interest rates).
NOT FRED (FRED stays excluded, ADR-0001). Note: the DDP header says the "Build Your Package" feature is being
removed the week of 9 Nov 2026 and DDP retired later; the whole-release package URL used here may stop working —
the adapter fails loudly and the source must then be re-checked (data release pages)."""
from __future__ import annotations

import hashlib, io, json, os, re, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

URL = "https://www.federalreserve.gov/datadownload/Output.aspx?rel={rel}&filetype=zip"
CACHE = Path(os.environ.get("FED_CACHE", "/workspace/data-cache/fed"))
ALLOW = {"H10": None, "H15": re.compile(r"^RIFSPFF_N\.B$|^RIFLGFC[YM]\d+_N\.B$")}
LICENCE = {"source": "Federal Reserve Board DDP", "terms_url": "https://www.federalreserve.gov/disclaimer.htm",
           "storage": True, "derived": True, "ai_use": True, "redistribution": "public domain, cite the Board", "decision": "D-095"}


def fetch(rel: str, refresh=False) -> Path:
    if rel not in ALLOW:
        raise ValueError(f"release {rel} not allowlisted")
    day = datetime.now().date().isoformat()
    p = CACHE / f"{rel}_{day}.zip"
    if p.exists() and not refresh:
        return p
    req = urllib.request.Request(URL.format(rel=rel), headers={"User-Agent": "Mozilla/5.0 invest-agent research"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
    zipfile.ZipFile(io.BytesIO(body)).testzip()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(body)
    with open(CACHE / "manifest.jsonl", "a") as f:
        f.write(json.dumps({"release": rel, "file": p.name, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                            "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "url": URL.format(rel=rel)}) + "\n")
    return p


def parse(path: Path, rel: str) -> dict[str, dict]:
    """-> {series_name: {"desc": str, "unit": str, "obs": {date: value}}} for allowlisted series (daily '.B' only)."""
    with zipfile.ZipFile(path) as z:
        xml = z.read(f"{rel}_data.xml").decode("utf-8")
    out = {}
    pat = ALLOW[rel]
    for m in re.finditer(r'<kf:Series ([^>]*)>(.*?)</kf:Series>', xml, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m[1]))
        name = attrs.get("SERIES_NAME", "")
        if "_N.B" not in name or (pat is not None and not pat.match(name)):
            continue
        desc = re.search(r"Short Description</common:AnnotationType>\s*<common:AnnotationText>(.*?)</", m[2], re.S)
        obs = {}
        for o in re.finditer(r'OBS_VALUE="([^"]*)" TIME_PERIOD="([^"]*)"', m[2]):
            try:
                obs[o[2]] = float(o[1])
            except ValueError:
                pass
        out[name] = {"desc": desc[1].strip() if desc else "", "unit": attrs.get("UNIT"), "obs": obs}
    return out
