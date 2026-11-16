"""D-153 live packet block: official nowcasts and SEC Form 4 insider breadth (descriptive evidence, never odds).

Reads the git-ignored cache written by scripts/historical_sim/prepare_d153.py (refreshed by
model_questions.refresh_cache in the morning routine / dac_repack). No network here.

Keys (tool outputs, `is_probability` false):
  T:nowcast:gdpnow:<YYYYqN>               Atlanta Fed GDPNow latest real-GDP nowcast (% SAAR), vintage date in meta
  T:nowcast:cle:cpi_mm:<YYYY-MM>          Cleveland Fed CPI m/m nowcast (SA, %) for each open target month
  T:nowcast:cle:core_cpi_mm:<YYYY-MM>     same, core CPI
  T:nowcast:cle:cpi_mm_prev_print:<YYYY-MM>   last released CPI m/m (from the same feed) for the comparison
  T:insider:sec_form4:buy_issuers_5d      distinct issuers with Form 4 open-market purchases, last 5 filing days
  T:insider:sec_form4:buy_issuers_5d_z    z vs trailing 250 filing days; meta.stale_days when the quarterly data set
                                          lags (it usually does: data sets are quarterly)
Only vintages dated on or before the cutoff date are used. Attribution: "Source: Federal Reserve Bank of Atlanta,
GDPNow" / "Federal Reserve Bank of Cleveland, Inflation Nowcasting" / "SEC EDGAR". Personal non-commercial use."""
from __future__ import annotations

import json
import math
import os
from datetime import date
from pathlib import Path

STALE_GDPNOW_DAYS = 10
STALE_CLE_DAYS = 7


def _cache() -> Path:
    env = os.environ.get("INVEST_AGENT_HIST_CACHE")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "data-cache" / "historical_sim"


def _read(agg: Path, name: str):
    try:
        return json.loads((agg / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _out(oid, label, value, unit, at, source, meta):
    return {"output_id": oid, "tool": "nowcast" if "nowcast" in oid else "insider", "label": label, "value": value,
            "unit": unit, "inputs": [], "sources": [source], "available_at": at, "null_reason": None,
            "meta": {"is_probability": False, **meta}}


def _q(qe: str) -> str:
    d = date.fromisoformat(qe)
    return f"{d.year}q{(d.month - 1) // 3 + 1}"


def build(cutoff: str, cache: Path | None = None) -> tuple[dict, list[dict], list[str]]:
    agg = Path(cache or _cache()) / "agg"
    day = cutoff[:10]
    outs, gaps = [], []
    block = {"schema": "d153_nowcasts/1", "decision": "D-153", "cutoff": cutoff,
             "note": "Official model nowcasts and filing counts; descriptive evidence, not probabilities. Scored "
                     "use goes through model_questions (cpi_mm_accel_cle etc.).", "gdpnow": None, "cleveland": None,
             "insider": None}
    g = _read(agg, "gdpnow.json")
    if g and g.get("vintages"):
        v = [x for x in g["vintages"] if x["date"] <= day]
        if v:
            last = v[-1]
            stale = (date.fromisoformat(day) - date.fromisoformat(last["date"])).days
            q = _q(last["quarter_end"])
            meta = {"vintage_date": last["date"], "quarter": q, "stale_days": stale,
                    "attribution": "Federal Reserve Bank of Atlanta, GDPNow (not an official Atlanta Fed forecast)"}
            outs.append(_out(f"T:nowcast:gdpnow:{q}", f"GDPNow real GDP nowcast {q} (% SAAR)", round(last["gdp"], 3),
                             "pct_saar", last["date"] + "T16:00:00Z", "frb_atlanta_gdpnow", meta))
            prev = [x for x in v if x["quarter_end"] == last["quarter_end"]]
            block["gdpnow"] = {**meta, "value": round(last["gdp"], 3),
                               "first_vintage_this_quarter": round(prev[0]["gdp"], 3) if prev else None}
            if stale > STALE_GDPNOW_DAYS:
                gaps.append(f"nowcasts: GDPNow vintage {last['date']} is {stale} days old")
    else:
        gaps.append("nowcasts: GDPNow cache missing (python -m scripts.historical_sim.prepare_d153)")
    c = _read(agg, "cle_nowcast.json")
    if c and c.get("rows"):
        rows = c["rows"]
        released = [r for r in rows if r.get("release") and r["release"] <= day and r.get("actual_cpi") is not None]
        prev = released[-1] if released else None
        cl = []
        for r in rows:
            if (r.get("release") and r["release"] <= day) or (prev and r["target"] <= prev["target"]):
                continue  # released, or never released and superseded (Oct 2025 CPI was cancelled)
            nc = [x for x in r.get("nowcast_cpi") or [] if x[0] <= day]
            nk = [x for x in r.get("nowcast_core") or [] if x[0] <= day]
            if not nc:
                continue
            at = nc[-1][0] + "T15:00:00Z"
            meta = {"vintage_date": nc[-1][0], "target_month": r["target"],
                    "attribution": "Federal Reserve Bank of Cleveland, Inflation Nowcasting"}
            outs.append(_out(f"T:nowcast:cle:cpi_mm:{r['target']}", f"Cleveland Fed CPI m/m nowcast {r['target']} (%)",
                             round(nc[-1][1], 3), "pct_mm_sa", at, "frb_cleveland_nowcast", meta))
            if nk:
                outs.append(_out(f"T:nowcast:cle:core_cpi_mm:{r['target']}",
                                 f"Cleveland Fed core CPI m/m nowcast {r['target']} (%)", round(nk[-1][1], 3),
                                 "pct_mm_sa", at, "frb_cleveland_nowcast", meta))
            cl.append({"target": r["target"], "cpi_mm": round(nc[-1][1], 3),
                       "core_cpi_mm": round(nk[-1][1], 3) if nk else None, "vintage_date": nc[-1][0]})
        if prev:
            outs.append(_out(f"T:nowcast:cle:cpi_mm_prev_print:{prev['target']}",
                             f"CPI m/m print {prev['target']} as shown in the Cleveland feed (%)",
                             round(prev["actual_cpi"], 3), "pct_mm_sa", prev["release"] + "T13:30:00Z",
                             "frb_cleveland_nowcast", {"release": prev["release"]}))
        block["cleveland"] = {"open_targets": cl, "last_print": {"target": prev["target"], "cpi_mm": round(prev["actual_cpi"], 3),
                                                                 "core_cpi_mm": prev.get("actual_core"),
                                                                 "release": prev["release"]} if prev else None}
        if cl and (date.fromisoformat(day) - date.fromisoformat(cl[-1]["vintage_date"])).days > STALE_CLE_DAYS:
            gaps.append("nowcasts: Cleveland vintage stale")
    else:
        gaps.append("nowcasts: Cleveland cache missing (python -m scripts.historical_sim.prepare_d153)")
    ins = _read(agg, "sec_insider.json")
    if ins and ins.get("rows"):
        r = [x for x in ins["rows"] if x["obs"] < day]
        if len(r) >= 260:
            b = [x["buy_issuers"] for x in r]
            b5 = [sum(b[max(0, i - 4):i + 1]) for i in range(len(b))]
            w = b5[-251:-1]
            m = sum(w) / len(w)
            sd = math.sqrt(max(1e-9, sum((v - m) ** 2 for v in w) / len(w)))
            z = round((b5[-1] - m) / sd, 3)
            stale = (date.fromisoformat(day) - date.fromisoformat(r[-1]["obs"])).days
            meta = {"last_filing_day": r[-1]["obs"], "stale_days": stale,
                    "note": "SEC quarterly Insider Transactions Data Sets; stale until the next quarterly file"}
            at = r[-1]["obs"] + "T22:00:00Z"
            outs.append(_out("T:insider:sec_form4:buy_issuers_5d", "Issuers with Form 4 open-market purchases, last "
                             "5 filing days", b5[-1], "issuers", at, "sec_edgar", meta))
            outs.append(_out("T:insider:sec_form4:buy_issuers_5d_z", "Form 4 purchase breadth z vs trailing 250 filing "
                             "days", z, "z", at, "sec_edgar", meta))
            block["insider"] = {**meta, "buy_issuers_5d": b5[-1], "z": z,
                                "offline_check": "as a feature for ust10y_dir_20d it was worse than climatology "
                                                 "(BSS -0.11): context only"}
            if stale > 45:
                gaps.append(f"insider: SEC Form 4 data set ends {r[-1]['obs']} ({stale} days; quarterly files lag)")
    else:
        gaps.append("insider: SEC Form 4 aggregate missing (python -m scripts.historical_sim.prepare_d153 --only insider)")
    block["keys"] = [o["output_id"] for o in outs]
    return block, outs, gaps
