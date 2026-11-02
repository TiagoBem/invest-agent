"""Load whatever real files prepare has written. Missing files are empty channels, not invented series."""
from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .clock import CACHE
from .corpus import Corpus, GdeltBucket, Point


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def load_jkp(path: Path) -> list[Point]:
    if not path.exists():
        return []
    with zipfile.ZipFile(path) as zf:
        name = zf.namelist()[0]
        rows = csv.DictReader(io.TextIOWrapper(zf.open(name), encoding="utf-8"))
        out = []
        for r in rows:
            raw = (r.get("ret") or "").strip()
            obs = (r.get("date") or "")[:10]
            if r.get("name") not in (None, "", "mkt") or r.get("location") not in (None, "", "usa"):
                continue
            if not raw or not obs:
                continue
            try:
                val = float(raw)
            except ValueError:
                continue
            day = datetime.strptime(obs, "%Y-%m-%d").date() + timedelta(days=1)
            pub = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
            out.append(Point(pub, obs, val, "JKP:usa:mkt"))
    return out


def load_gdelt_agg(path: Path) -> list[GdeltBucket]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        out.append(GdeltBucket(
            pub=_dt(r["pub"]), added=r["added"], sql=r["sql"], n=int(r["n"]),
            mentions=int(r["mentions"]), tone_sum=float(r["tone_sum"]),
            conflict=int(r["conflict"]), coop=int(r["coop"]), material=int(r["material"]),
        ))
    return out


def load_points_json(path: Path, series: str) -> list[Point]:
    if not path.exists():
        return []
    out = []
    for row in json.loads(path.read_text(encoding="utf-8")):
        out.append(Point(_dt(row["pub"]), row["obs"], float(row["value"]), series))
    return out


def load_pit_ext(path: Path) -> dict[str, list[Point]]:
    """D-141 extra channels written by prepare_pit. Missing file -> no channels (gaps, not zeros)."""
    if not path.exists():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema") != "hist_sim_pit_ext/1":
        return {}
    out = {}
    for name, rows in (doc.get("series") or {}).items():
        out[name] = [Point(_dt(r["pub"]), r["obs"], float(r["value"]), f"EXT:{name}") for r in rows]
    return out


def load_corpus(cache: Path | None = None) -> Corpus:
    cache = Path(cache or CACHE)
    notes = []
    jkp = cache / "raw" / "jkp" / "usa_mkt_monthly_vw_cap.zip"
    gdelt = cache / "agg" / "gdelt_1979.jsonl"
    cpi = cache / "agg" / "cpi_nsa.json"
    ust = cache / "agg" / "ust_10y.json"
    fx = cache / "agg" / "eurusd.json"
    if not jkp.exists():
        notes.append("JKP US market zip missing; market channel empty")
    if not gdelt.exists():
        notes.append("GDELT 1979 aggregate missing; news channel empty")
    if not (cache / "agg" / "pit_ext.json").exists():
        notes.append("pit_ext.json missing (run prepare_pit); curve, FX crosses, EFFR and CFTC channels empty")
    corpus = Corpus(
        mkt=load_jkp(jkp),
        cpi=load_points_json(cpi, "BLS:CUUR0000SA0"),
        ust=load_points_json(ust, "UST:PAR:10Yr"),
        fx=load_points_json(fx, "FX:EURUSD"),
        gdelt=load_gdelt_agg(gdelt),
        notes=notes,
        ext=load_pit_ext(cache / "agg" / "pit_ext.json"),
    )
    return corpus
