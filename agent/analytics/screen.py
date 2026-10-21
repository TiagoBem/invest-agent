"""Fundamental screening and ranking on SEC data only (no prices).

Universe rule U/1 (documented, reproducible, NOT a recommendation list): the N largest US-GAAP filers by
calendar-year revenue in SEC XBRL frames for tags RevenueFromContractWithCustomerExcludingAssessedTax and
Revenues (one row per CIK, larger value). Known biases: size and survivorship (only current filers),
frames reflect the latest filed values (not point-in-time), US-GAAP filers only.

Ranking R/1: for each screen metric, percentile rank among companies with a value (direction-aware);
composite = mean of available percentiles; a company needs >= MIN_METRICS metrics to be ranked, otherwise it
is listed as excluded with the reason. The ranking measures reported fundamental QUALITY/GROWTH only. It says
nothing about valuation or expected returns, because no validated price is available."""
from .. import facts as F, metrics as M, quality as Q
from ..agents.tools import _digit_free, sec_available_at

RULE_U = "U/1"
RULE_R = "R/1"
FRAME_TAGS = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues")
SCREEN = [  # (metric key, higher_is_better, label words)
    ("fcf_margin", True, "free-cash-flow margin"),
    ("operating_margin", True, "operating margin"),
    ("roic_approx", True, "return on invested capital (approximation)"),
    ("revenue_cagr_3y", True, "three-year revenue growth rate"),
    ("fcf_cagr_3y", True, "three-year free-cash-flow growth rate"),
    ("fcf_conversion", True, "free cash flow relative to net income"),
    ("share_change_yoy", False, "year-on-year change in share count (lower = less dilution)"),
    ("sbc_to_revenue", False, "share-based compensation relative to revenue"),
]
MIN_METRICS = 5


def frames_url(tag: str, period: str) -> str:
    return f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{period}.json"


def build_universe(frames: list[dict], n: int) -> list[dict]:
    best = {}
    for fr in frames:
        for r in fr.get("data", []):
            k = int(r["cik"])
            if k not in best or r["val"] > best[k]["revenue"]:
                best[k] = {"cik": k, "name": r["entityName"], "revenue": r["val"], "period_end": r["end"], "accn": r["accn"],
                           "tag": fr.get("tag")}
    return sorted(best.values(), key=lambda x: (-x["revenue"], x["cik"]))[:n]


def company_screen(cf: dict, cik: int, name: str, as_of: str) -> dict:
    tid = f"CIK{cik}"
    out = {"cik": cik, "name": name, "id": tid, "metrics": {}, "nulls": []}
    try:
        ex = F.extract_annual(cf, tid, as_of)
    except F.ExtractionError as e:
        out["excluded_reason"] = f"no annual 10-K facts usable: {e}"
        return out
    mets = M.compute(ex, tid)
    fy = ex["fiscal_year_ends"][-1]
    out["fy_end"] = fy
    out["quality"] = Q.summary(Q.run_checks(ex, tid, as_of))
    filed = {fid: f["filed"] for fid, f in ex["facts"].items()}
    rev = ex["facts"].get(f"F:{tid}:revenue:{fy}")
    out["revenue_fact"] = {k: rev[k] for k in ("fact_id", "value", "filed", "accession", "tag")} if rev else None
    for key, _, _ in SCREEN:
        m = mets.get(f"M:{tid}:{key}:{fy}")
        if m is None or m["value"] is None:
            out["nulls"].append({"metric": key, "reason": (m or {}).get("null_reason") or "not computed (inputs missing)"})
            continue
        out["metrics"][key] = {"value": m["value"], "metric_id": m["metric_id"], "inputs": m["inputs"], "formula": m["formula"],
                               "filed_max": max((filed.get(i, "") for i in m["inputs"]), default=None)}
    return out


def rank(companies: list[dict]) -> dict:
    eligible = [c for c in companies if "excluded_reason" not in c and len(c["metrics"]) >= MIN_METRICS]
    excluded = [{"cik": c["cik"], "name": c["name"],
                 "reason": c.get("excluded_reason") or f"only {len(c['metrics'])} of {len(SCREEN)} screen metrics available (< {MIN_METRICS})"}
                for c in companies if c not in eligible]
    pct = {c["cik"]: {} for c in eligible}
    for key, hib, _ in SCREEN:
        vals = sorted((c["metrics"][key]["value"], c["cik"]) for c in eligible if key in c["metrics"])
        n = len(vals)
        for i, (v, cik) in enumerate(vals):
            ties = [j for j, (w, _) in enumerate(vals) if w == v]
            r = (sum(ties) / len(ties)) / (n - 1) if n > 1 else 0.5
            pct[cik][key] = r if hib else 1 - r
    scored = sorted(((sum(p.values()) / len(p), cik) for cik, p in pct.items()), key=lambda x: (-x[0], x[1]))
    return {"rule": RULE_R, "ranked": [{"cik": cik, "composite": s, "position": i + 1, "percentiles": pct[cik]}
                                       for i, (s, cik) in enumerate(scored)], "excluded": excluded}


def outputs(universe: list, companies: list, ranking: dict) -> tuple[list, list]:
    outs, ev = [], []
    by = {c["cik"]: c for c in companies}

    def o(oid, tool, label, value, unit, inputs, avail, meta=None):
        outs.append({"output_id": oid, "tool": tool, "label": label, "value": value,
                     "unit": unit, "inputs": inputs, "sources": ["sec_edgar"], "available_at": avail, "null_reason": None,
                     "meta": meta or {}})
    for c in companies:
        if "fy_end" not in c:
            continue
        nm = _digit_free(c["name"])
        rf = c.get("revenue_fact")
        if rf:
            outs.append({"output_id": f"T:sec:obs:{c['cik']}:revenue:{c['fy_end']}", "tool": "screen",
                         "label": f"{nm}: revenue, fiscal year ending {c['fy_end']} (SEC 10-K)", "value": rf["value"], "unit": "USD",
                         "inputs": [rf["fact_id"]], "sources": ["sec_edgar"], "available_at": sec_available_at(rf["filed"]),
                         "null_reason": None, "meta": {"accession": rf["accession"], "tag": rf["tag"]}})
        for key, hib, words in SCREEN:
            m = c["metrics"].get(key)
            if not m:
                continue
            o(f"T:screen:{c['cik']}:{key}", "screen", f"{nm}: {words}, fiscal year ending {c['fy_end']}", m["value"], "ratio",
              m["inputs"], sec_available_at(m["filed_max"]) if m["filed_max"] else None, {"formula": m["formula"], "metric_id": m["metric_id"]})
    for r in ranking["ranked"]:
        c = by[r["cik"]]
        av = max((sec_available_at(m["filed_max"]) for m in c["metrics"].values() if m["filed_max"]), default=None)
        nm = _digit_free(c["name"])
        o(f"T:rank:{r['cik']}:composite", "rank", f"{nm}: fundamental composite score (mean direction-aware percentile)", r["composite"],
          "score", [f"T:screen:{r['cik']}:{k}" for k in r["percentiles"]], av, {"percentiles": r["percentiles"]})
        o(f"T:rank:{r['cik']}:position", "rank", f"{nm}: position in the fundamental ranking", r["position"], "rank",
          [f"T:rank:{r['cik']}:composite"], av)
    ev.append({"evidence_id": "E:universe:rule", "kind": "universe", "sources": ["internal", "sec_edgar"], "available_at": None,
               "content": {"rule": RULE_U, "description": __doc__.split("\n\n")[1].strip(),
                           "members": [{"cik": u["cik"], "name": u["name"], "frames_period_end": u["period_end"]} for u in universe]}})
    ev.append({"evidence_id": "E:ranking:rule", "kind": "universe", "sources": ["internal"], "available_at": None,
               "content": {"rule": RULE_R, "metrics": [{"metric": k, "higher_is_better": h, "meaning": w} for k, h, w in SCREEN],
                           "min_metrics": MIN_METRICS, "excluded": ranking["excluded"],
                           "limitation": "fundamentals only; no valuation or expected-return content (no validated price)"}})
    for c in companies:
        ev.append({"evidence_id": f"E:company:{c['cik']}", "kind": "company", "sources": ["sec_edgar"],
                   "available_at": None,
                   "content": {k: c.get(k) for k in ("cik", "name", "fy_end", "quality", "nulls", "excluded_reason")}})
    return outs, ev
