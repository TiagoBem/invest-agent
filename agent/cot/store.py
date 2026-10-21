"""Parse raw CFTC files into a normalised, append-only parsed store with provenance and validation.

Parsed rows: {report, code, name, as_of, available_utc, oi, cat: {category: [long, short, spread]}, src: file, sha256}.
Every parse run writes a NEW file parsed/<report>__<raw vintage>.jsonl.gz (never overwritten) plus a validation JSON.
Revisions: when several raw vintages exist, `revisions()` compares the same (report, code, as_of) across vintages."""
import csv, gzip, io, json, re, zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

from .calendar import available_utc
from .fetch import RAW, ROOT, REPORTS

PARSED = ROOT / "parsed"
CATS = {
    "legacy": {"noncomm": ("noncommercial_positions_long_all", "noncommercial_positions_short_all", "noncommercial_positions_spreading_all"),
               "comm": ("commercial_positions_long_all", "commercial_positions_short_all", None),
               "nonrept": ("nonreportable_positions_long_all", "nonreportable_positions_short_all", None)},
    "disagg": {"prod_merc": ("prod_merc_positions_long_all", "prod_merc_positions_short_all", None),
               "swap": ("swap_positions_long_all", "swap_positions_short_all", "swap_positions_spread_all"),
               "m_money": ("m_money_positions_long_all", "m_money_positions_short_all", "m_money_positions_spread_all"),
               "other_rept": ("other_rept_positions_long_all", "other_rept_positions_short_all", "other_rept_positions_spread_all"),
               "nonrept": ("nonrept_positions_long_all", "nonrept_positions_short_all", None)},
    "tff": {"dealer": ("dealer_positions_long_all", "dealer_positions_short_all", "dealer_positions_spread_all"),
            "asset_mgr": ("asset_mgr_positions_long_all", "asset_mgr_positions_short_all", "asset_mgr_positions_spread_all"),
            "lev_money": ("lev_money_positions_long_all", "lev_money_positions_short_all", "lev_money_positions_spread_all"),
            "other_rept": ("other_rept_positions_long_all", "other_rept_positions_short_all", "other_rept_positions_spread_all"),
            "nonrept": ("nonrept_positions_long_all", "nonrept_positions_short_all", None)},
}


def norm(h):
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", h.strip().lower())).strip("_")


def family(report):
    return report.split("_")[0]


def _num(x):
    x = (x or "").strip().replace(",", "")
    if x in ("", "."):
        return None
    try:
        return float(x)
    except ValueError:
        return None


def parse_zip(path: Path, report: str):
    z = zipfile.ZipFile(path)
    cats = CATS[family(report)]
    for name in z.namelist():
        with z.open(name) as f:
            rd = csv.reader(io.TextIOWrapper(f, encoding="latin-1"))
            hdr = [norm(h) for h in next(rd)]
            ix = {h: i for i, h in enumerate(hdr)}
            dk = "as_of_date_in_form_yyyy_mm_dd" if "as_of_date_in_form_yyyy_mm_dd" in ix else "report_date_as_yyyy_mm_dd"
            for row in rd:
                if len(row) < len(hdr) // 2:
                    continue
                g = lambda k: row[ix[k]] if k in ix and ix[k] < len(row) else None     # noqa: E731
                d = (g(dk) or "").strip()
                m = re.match(r"(\d\d?)/(\d\d?)/(\d{4})", d)          # history bundles: "12/27/2016 12:00:00 AM"
                d = f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}" if m else d[:10]
                if not re.match(r"\d{4}-\d\d-\d\d", d):
                    continue
                yield {"report": report, "code": (g("cftc_contract_market_code") or "").strip(), "name": (g("market_and_exchange_names") or "").strip(),
                       "as_of": d, "oi": _num(g("open_interest_all")),
                       "cat": {c: [_num(g(l)), _num(g(s)), _num(g(sp)) if sp else None] for c, (l, s, sp) in cats.items()}}


def build(vintage: str, tag: str = ""):
    """Parse every raw file of one retrieval vintage -> parsed/<report>__<vintage>.jsonl.gz + validation."""
    man = {json.loads(l)["file"]: json.loads(l) for l in (ROOT / "manifest.jsonl").read_text().splitlines()}
    PARSED.mkdir(parents=True, exist_ok=True)
    val = {}
    for report, (hist, pat) in REPORTS.items():
        out = PARSED / f"{report}__{vintage}{tag}.jsonl.gz"
        if out.exists():
            raise FileExistsError(f"{out} exists (append-only store: new vintage needs a new name)")
        rows, src = {}, {}
        dups = conflicts = 0
        for p in sorted((RAW / vintage).glob("*.zip")):
            if not (p.name == hist or re.fullmatch(pat.replace("{y}", r"\d{4}"), p.name)):
                continue
            for r in parse_zip(p, report):
                k = (r["code"], r["as_of"])
                r["src"], r["sha256"] = p.name, man.get(p.name, {}).get("sha256")
                if k in rows:
                    dups += 1
                    if rows[k]["oi"] != r["oi"] or rows[k]["cat"] != r["cat"]:
                        conflicts += 1
                    continue
                rows[k] = r
        val[report] = validate(rows, report)
        val[report].update(duplicates=dups, duplicate_conflicts=conflicts)
        with gzip.open(out, "wt") as f:
            for k in sorted(rows):
                r = rows[k]
                r["available_utc"] = available_utc(r["as_of"]) if r["as_of"] >= "2000-10-01" else None
                f.write(json.dumps(r) + "\n")
    (PARSED / f"validation__{vintage}{tag}.json").write_text(json.dumps(val, indent=1))
    return val


def validate(rows, report):
    """Duplicates handled in build. Here: per-market weekly gaps, OI identity (long side and short side), negatives."""
    fam = family(report)
    by = defaultdict(list)
    for (c, d) in rows:
        by[c].append(d)
    gaps, gap_markets = 0, 0
    for c, ds in by.items():
        ds.sort()
        g = sum(1 for a, b in zip(ds, ds[1:]) if a >= "2000-10-01" and (date.fromisoformat(b) - date.fromisoformat(a)).days > 8)
        gaps += g
        gap_markets += g > 0
    ok = bad = neg = 0
    worst = []
    for k, r in rows.items():
        if not r["oi"]:
            continue
        L = sum((v[0] or 0) + (v[2] or 0) for v in r["cat"].values())
        S = sum((v[1] or 0) + (v[2] or 0) for v in r["cat"].values())
        if fam == "legacy":   # legacy spreading counted once on each side as well
            pass
        e = max(abs(L - r["oi"]), abs(S - r["oi"])) / r["oi"]
        neg += any((x or 0) < 0 for v in r["cat"].values() for x in v)
        if e <= 0.001:
            ok += 1
        else:
            bad += 1
            if len(worst) < 5 or e > worst[-1][0]:
                worst = sorted(worst + [(e, k)], reverse=True)[:5]
    return {"rows": len(rows), "markets": len(by), "first": min(d for _, d in rows) if rows else None, "last": max(d for _, d in rows) if rows else None,
            "weekly_gaps_post2000": gaps, "markets_with_gaps": gap_markets, "oi_identity_ok": ok, "oi_identity_fail": bad,
            "oi_identity_worst": [[round(e, 4), list(k)] for e, k in worst], "negative_values": neg}


def load(report, vintage="2026-10-21_r2", codes=None):
    out = []
    with gzip.open(PARSED / f"{report}__{vintage}.jsonl.gz", "rt") as f:
        for l in f:
            r = json.loads(l)
            if codes is None or r["code"] in codes:
                out.append(r)
    return out
