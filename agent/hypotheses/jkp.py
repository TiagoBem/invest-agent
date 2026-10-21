"""JKP Global Factor Data (CC BY-NC 4.0; attribution: Jensen, Kelly & Pedersen 2023, jkpfactors.com) — loader and
monthly panel for pre-registered factor research. Vintage files live OUTSIDE the repo in
/workspace/data-cache/jkp/<retrieval date>/ (sha256 in SHA256SUMS; manifest copy in reports/data_vintages/).

Returns: monthly USD excess returns; long-short factor/theme returns (high minus low tercile, capped value weights,
signed so that the published premium is positive) and market excess returns per country/region.
PIT: a month-k return is computable from end-of-month-k prices -> available the first day of month k+1 (UTC).
The JKP files themselves are released with a lag (data through 2025-12 released 2026) and factor DEFINITIONS were
chosen ex post by the literature: results before a factor's publication are subject to look-ahead in the choice of
the factor (reported via the post-2005 split)."""
import csv
import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path

CACHE = Path("/workspace/data-cache/jkp")
VINTAGE = "2026-10-20"
THEMES = ("accruals", "debt_issuance", "investment", "low_leverage", "low_risk", "momentum", "profit_growth",
          "profitability", "quality", "seasonality", "short_term_reversal", "size", "value")
DEVELOPED = ("aus", "aut", "bel", "can", "che", "deu", "dnk", "esp", "fin", "fra", "gbr", "hkg", "irl", "isr", "ita",
             "jpn", "nld", "nor", "nzl", "prt", "sgp", "swe", "usa")
# Monthly cost of running each long-short theme portfolio (both legs, rebalancing + borrow), bp/month, BASE.
# Order of magnitude from Novy-Marx & Velikov (2016, RFS) for value-weighted anomaly strategies; stress = 2x.
THEME_COST_BP = {t: 10.0 for t in THEMES} | {"momentum": 35.0, "seasonality": 50.0, "short_term_reversal": 100.0}


def _rows(name, vintage=VINTAGE):
    z = CACHE / vintage / f"{name}__monthly__vw_cap.zip"
    with zipfile.ZipFile(z) as zf:
        n = zf.namelist()[0]
        return list(csv.DictReader(io.TextIOWrapper(zf.open(n), encoding="utf-8")))


def load(vintage=VINTAGE) -> dict:
    """-> {'location:name': {YYYY-MM: ret}} for themes by region and country, plus markets."""
    out = {}
    for f in ("all_regions__all_themes", "all_countries__all_themes", "all_regions__mkt", "all_countries__mkt"):
        for r in _rows(f, vintage):
            if r["ret"] in ("", "NA", "na"):
                continue
            out.setdefault(f"{r['location']}:{r['name']}", {})[r["date"][:7]] = float(r["ret"])
    return out


def panel(series: dict, keys, first="1986-01", stress=False) -> dict:
    """Monthly panel over the union of months from `first`; ret[key][i] NET of theme running costs (base or stress)."""
    months = sorted({m for k in keys for m in series.get(k, {}) if m >= first})
    ret, gross = {}, {}
    for k in keys:
        t = k.split(":", 1)[1]
        c = THEME_COST_BP.get(t, 0.0) * (2 if stress else 1) / 1e4
        g = [series.get(k, {}).get(m) for m in months]
        gross[k] = g
        ret[k] = [None if x is None else x - c for x in g]
    avail = []
    for m in months:
        y, mo = int(m[:4]), int(m[5:]) + 1
        y, mo = y + (mo - 1) // 12, (mo - 1) % 12 + 1
        avail.append(datetime(y, mo, 1, tzinfo=timezone.utc).isoformat())
    decision = [datetime(int(m[:4]), int(m[5:]), 28, 21, 0, tzinfo=timezone.utc).isoformat() for m in months]
    return {"months": months, "ret": ret, "gross": gross, "cash": [0.0] * len(months),
            "avail": {"ret": avail, "level": avail, "sig": avail}, "decision_time": decision}
