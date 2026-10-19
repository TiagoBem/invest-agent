"""Data-quality checks on extracted facts. Each check returns
{check_id, status: pass|fail|warn|not_applicable, detail}. Checks never modify data."""
from datetime import date

from .facts import CONCEPT_BY_KEY, get

TOL = 0.005  # 0.5 % relative tolerance for accounting identities


def _c(cid, status, detail):
    return {"check_id": cid, "status": status, "detail": detail}


def _rel(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1)


def run_checks(extraction: dict, ticker: str, as_of: str, latest_fy_max_age_days: int = 400) -> list[dict]:
    facts, ends, t = extraction["facts"], extraction["fiscal_year_ends"], ticker
    out = []
    # schema
    req = ["fact_id", "concept", "tag", "unit", "period_end", "value", "accession", "form", "filed"]
    bad = [f["fact_id"] for f in facts.values() if any(f.get(k) in (None, "") for k in req)
           or not isinstance(f["value"], (int, float))]
    out.append(_c("schema.required_fields", "fail" if bad else "pass", bad or f"{len(facts)} facts complete"))
    wrong_unit = [f["fact_id"] for f in facts.values() if f["unit"] != CONCEPT_BY_KEY[f["concept"]].unit]
    out.append(_c("schema.units", "fail" if wrong_unit else "pass", wrong_unit or "all units match concept definitions"))
    late = [f["fact_id"] for f in facts.values() if f["filed"] > as_of]
    out.append(_c("pit.filed_on_or_before_as_of", "fail" if late else "pass", late or f"all filed <= {as_of}"))
    # continuity
    gaps = []
    for a, b in zip(ends, ends[1:]):
        d = (date.fromisoformat(b) - date.fromisoformat(a)).days
        if not 357 <= d <= 378:
            gaps.append(f"{a}->{b}: {d} days")
    out.append(_c("continuity.fiscal_years", "fail" if gaps else "pass", gaps or f"{len(ends)} consecutive fiscal years"))
    core = ["revenue", "net_income", "operating_cash_flow", "capex", "equity", "shares_outstanding", "eps_diluted"]
    holes = [f"{k}@{e}" for k in core for e in ends if get(facts, t, k, e) is None]
    out.append(_c("continuity.core_concepts", "warn" if holes else "pass", holes or "core concepts present for every year"))
    # duplicates
    ids = [f["fact_id"] for f in facts.values()]
    out.append(_c("duplicates.fact_ids", "fail" if len(ids) != len(set(ids)) else "pass", "unique" if len(ids) == len(set(ids)) else "duplicates"))
    conf = [f["fact_id"] for f in facts.values() if f.get("conflict_within_filing")]
    out.append(_c("duplicates.conflicting_values_same_filing", "fail" if conf else "pass", conf or "none"))
    tc = extraction.get("tag_conflicts", [])
    out.append(_c("tags.alternative_tag_disagreement", "warn" if tc else "pass",
                  [f"{x['concept']}@{x['period_end']}" for x in tc] or "none"))
    rev = [f"{f['fact_id']}: {f['original_value']} -> {f['value']}" for f in facts.values() if f["revised"]]
    out.append(_c("pit.revisions_present", "warn" if rev else "pass", rev or "no value revised across filings"))
    # signs
    sign_bad = []
    for f in facts.values():
        s = CONCEPT_BY_KEY[f["concept"]].sign
        if (s == "positive" and f["value"] <= 0) or (s == "nonnegative" and f["value"] < 0):
            sign_bad.append(f["fact_id"])
    for e in ends:
        ni, eps = get(facts, t, "net_income", e), get(facts, t, "eps_diluted", e)
        if ni and eps and (ni["value"] > 0) != (eps["value"] > 0):
            sign_bad.append(f"eps/net_income sign mismatch @{e}")
    out.append(_c("signs", "fail" if sign_bad else "pass", sign_bad or "all signs as expected"))
    # identities
    def ident(cid, fn):
        res, n, tol_used = [], 0, [TOL]
        for e in ends:
            r = fn(e)
            if r is None:
                continue
            n += 1
            lhs, rhs, tol = r
            tol_used[0] = tol
            if _rel(lhs, rhs) > tol:
                res.append(f"{e}: {lhs} vs {rhs} ({_rel(lhs, rhs):.2%})")
        if n == 0:
            out.append(_c(cid, "not_applicable", "inputs not available"))
        else:
            out.append(_c(cid, "fail" if res else "pass", res or f"holds for {n} years (tol {tol_used[0]:.1%})"))
    def g(k, e):
        f = get(facts, t, k, e)
        return None if f is None else f["value"]
    ident("identity.gross_profit=revenue-cost", lambda e: None if None in (g("gross_profit", e), g("revenue", e), g("cost_of_revenue", e))
          else (g("gross_profit", e), g("revenue", e) - g("cost_of_revenue", e), TOL))
    ident("identity.assets=liabilities_and_equity", lambda e: None if None in (g("total_assets", e), g("liabilities_and_equity", e))
          else (g("total_assets", e), g("liabilities_and_equity", e), TOL))
    ident("identity.assets~liabilities+equity", lambda e: None if None in (g("total_assets", e), g("total_liabilities", e), g("equity", e))
          else (g("total_assets", e), g("total_liabilities", e) + g("equity", e), 0.02))
    ident("identity.term_debt=current+noncurrent", lambda e: None if None in (g("lt_debt_total", e), g("lt_debt_current", e), g("lt_debt_noncurrent", e))
          else (g("lt_debt_total", e), g("lt_debt_current", e) + g("lt_debt_noncurrent", e), TOL))
    ident("identity.eps_x_diluted_shares~net_income", lambda e: None if None in (g("eps_diluted", e), g("diluted_shares_weighted", e), g("net_income", e))
          else (g("eps_diluted", e) * g("diluted_shares_weighted", e), g("net_income", e), 0.02))
    # splits vs SEC restatements: where a value was restated across a split, the
    # original/selected ratio should equal the split factor difference.
    sp_res, sp_n = [], 0
    for f in facts.values():
        if f.get("split_status") in (None, "unknown") or not f["revised"]:
            continue
        sp_n += 1
        expected = f["split_factor_original"] / f["split_factor"] if "split_factor_original" in f else None
        if expected is None or f["value"] == 0:
            continue
        actual = (f["original_value"] / f["value"]) if f["concept"] == "eps_diluted" else (f["value"] / f["original_value"])
        if _rel(actual, expected) > 0.02:
            sp_res.append(f"{f['fact_id']}: restatement ratio {actual:.3f} vs split-implied {expected:.3f}")
    out.append(_c("splits.consistent_with_sec_restatements", "not_applicable" if sp_n == 0 else ("fail" if sp_res else "pass"),
                  sp_res or (f"{sp_n} restated share-based facts consistent with split table" if sp_n else "no restated share-based facts")))
    # freshness
    age = (date.fromisoformat(as_of) - date.fromisoformat(ends[-1])).days
    out.append(_c("freshness.latest_fiscal_year", "warn" if age > latest_fy_max_age_days else "pass",
                  f"latest FY end {ends[-1]} is {age} days before as_of {as_of}"))
    return out


def summary(checks):
    s = {}
    for c in checks:
        s[c["status"]] = s.get(c["status"], 0) + 1
    return s
