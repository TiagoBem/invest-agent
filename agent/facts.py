"""Extraction of point-in-time annual facts from SEC XBRL companyfacts.

Rules (methodology m0.1.0):
* Annual = form 10-K or 10-K/A. Duration concepts must span 350-380 days.
  Instant concepts must sit on a fiscal-year end (taken from the annual
  durations of the anchor concept, revenue).
* Tag variation: each concept has an ordered tag list. For each period the
  first tag that has any value is used, and the tag is recorded.
* Point in time: only facts filed on or before `as_of` are considered. For each
  (concept, period) we keep the ORIGINAL value (earliest filing) and the
  SELECTED value (latest filing on/before as_of, i.e. restatements included).
  `revised` is true if values differ across filings.
* Missing data is never filled in: absent concepts/periods simply do not
  appear and are reported in `missing`.
"""
from dataclasses import dataclass
from datetime import date

ANNUAL_FORMS = {"10-K", "10-K/A"}
QUARTERLY_FORMS = {"10-Q", "10-Q/A"}


@dataclass(frozen=True)
class Concept:
    key: str
    kind: str          # duration | instant
    unit: str
    tags: tuple
    sign: str          # positive | nonnegative | any
    label: str
    taxonomy: str = "us-gaap"


CONCEPTS = [
    Concept("revenue", "duration", "USD", ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"), "positive", "Revenue"),
    Concept("cost_of_revenue", "duration", "USD", ("CostOfGoodsAndServicesSold", "CostOfRevenue"), "nonnegative", "Cost of revenue"),
    Concept("gross_profit", "duration", "USD", ("GrossProfit",), "any", "Gross profit"),
    Concept("operating_income", "duration", "USD", ("OperatingIncomeLoss",), "any", "Operating income"),
    Concept("pretax_income", "duration", "USD", ("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                                                "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"), "any", "Pre-tax income"),
    Concept("income_tax", "duration", "USD", ("IncomeTaxExpenseBenefit",), "any", "Income tax expense"),
    Concept("net_income", "duration", "USD", ("NetIncomeLoss",), "any", "Net income"),
    Concept("operating_cash_flow", "duration", "USD", ("NetCashProvidedByUsedInOperatingActivities",
                                                      "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"), "any", "Operating cash flow"),
    Concept("capex", "duration", "USD", ("PaymentsToAcquirePropertyPlantAndEquipment",), "nonnegative", "Capital expenditure (payments for PP&E)"),
    Concept("d_and_a", "duration", "USD", ("DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet"), "nonnegative", "Depreciation & amortisation"),
    Concept("sbc", "duration", "USD", ("ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"), "nonnegative", "Share-based compensation"),
    Concept("dividends_paid", "duration", "USD", ("PaymentsOfDividends", "PaymentsOfDividendsCommonStock"), "nonnegative", "Dividends paid"),
    Concept("buybacks", "duration", "USD", ("PaymentsForRepurchaseOfCommonStock",), "nonnegative", "Share repurchases (cash)"),
    Concept("eps_diluted", "duration", "USD/shares", ("EarningsPerShareDiluted",), "any", "Diluted EPS"),
    Concept("diluted_shares_weighted", "duration", "shares", ("WeightedAverageNumberOfDilutedSharesOutstanding",), "positive", "Weighted diluted shares"),
    Concept("cash", "instant", "USD", ("CashAndCashEquivalentsAtCarryingValue",), "nonnegative", "Cash and cash equivalents"),
    Concept("securities_current", "instant", "USD", ("MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"), "nonnegative", "Marketable securities, current"),
    Concept("securities_noncurrent", "instant", "USD", ("MarketableSecuritiesNoncurrent", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent"), "nonnegative", "Marketable securities, non-current"),
    Concept("lt_debt_total", "instant", "USD", ("LongTermDebt",), "nonnegative", "Term debt, total (current + non-current)"),
    Concept("lt_debt_current", "instant", "USD", ("LongTermDebtCurrent",), "nonnegative", "Term debt, current"),
    Concept("lt_debt_noncurrent", "instant", "USD", ("LongTermDebtNoncurrent",), "nonnegative", "Term debt, non-current"),
    Concept("commercial_paper", "instant", "USD", ("CommercialPaper",), "nonnegative", "Commercial paper"),
    Concept("short_term_borrowings", "instant", "USD", ("ShortTermBorrowings",), "nonnegative", "Other short-term borrowings"),
    Concept("total_assets", "instant", "USD", ("Assets",), "positive", "Total assets"),
    Concept("total_liabilities", "instant", "USD", ("Liabilities",), "nonnegative", "Total liabilities"),
    Concept("liabilities_and_equity", "instant", "USD", ("LiabilitiesAndStockholdersEquity",), "positive", "Total liabilities and equity"),
    Concept("equity", "instant", "USD", ("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"), "any", "Shareholders' equity"),
    Concept("shares_outstanding", "instant", "shares", ("CommonStockSharesOutstanding",), "positive", "Shares outstanding (balance sheet)"),
]
CONCEPT_BY_KEY = {c.key: c for c in CONCEPTS}
COVER_SHARES = Concept("shares_outstanding_cover", "instant", "shares", ("EntityCommonStockSharesOutstanding",),
                       "positive", "Shares outstanding (filing cover page)", "dei")
ANCHOR = "revenue"


class ExtractionError(Exception):
    pass


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _raw_rows(cf: dict, concept: Concept, tag: str):
    node = cf.get("facts", {}).get(concept.taxonomy, {}).get(tag)
    if not node:
        return []
    return node.get("units", {}).get(concept.unit, [])


def _annual_candidates(cf, concept, tag, as_of, fy_ends):
    out = []
    for r in _raw_rows(cf, concept, tag):
        if r.get("form") not in ANNUAL_FORMS or r.get("filed", "9999") > as_of:
            continue
        if concept.kind == "duration":
            if not r.get("start") or not (350 <= _days(r["start"], r["end"]) <= 380):
                continue
        else:
            if "start" in r or (fy_ends is not None and r["end"] not in fy_ends):
                continue
        out.append(r)
    return out


def _fact_record(ticker, concept, tag, end, cands):
    cands = sorted(cands, key=lambda r: (r["filed"], r["accn"]))
    orig, sel = cands[0], cands[-1]
    values = sorted({r["val"] for r in cands})
    same_accn_conflict = len({(r["accn"], r["val"]) for r in cands}) > len({r["accn"] for r in cands})
    return {
        "fact_id": f"F:{ticker}:{concept.key}:{end}",
        "concept": concept.key, "label": concept.label, "taxonomy": concept.taxonomy, "tag": tag,
        "unit": concept.unit, "kind": concept.kind,
        "period_start": sel.get("start"), "period_end": end,
        "value": sel["val"], "accession": sel["accn"], "form": sel["form"], "filed": sel["filed"],
        "original_value": orig["val"], "original_accession": orig["accn"], "original_filed": orig["filed"],
        "revised": len(values) > 1, "n_filings": len({r["accn"] for r in cands}),
        "conflict_within_filing": same_accn_conflict,
    }


def fiscal_year_ends(cf: dict, as_of: str) -> list[str]:
    c = CONCEPT_BY_KEY[ANCHOR]
    ends = set()
    for tag in c.tags:
        for r in _annual_candidates(cf, c, tag, as_of, None):
            ends.add(r["end"])
    return sorted(ends)


def extract_annual(cf: dict, ticker: str, as_of: str, max_years: int = 11) -> dict:
    """Return {'fiscal_year_ends', 'facts': {fact_id: rec}, 'missing': [...], 'tag_conflicts': [...]}"""
    fy_ends_all = fiscal_year_ends(cf, as_of)
    if not fy_ends_all:
        raise ExtractionError("no annual revenue facts found; cannot determine fiscal years")
    fy_ends = fy_ends_all[-max_years:]
    fy_set = set(fy_ends_all)
    facts, missing, tag_conflicts = {}, [], []
    for c in CONCEPTS:
        by_tag = {t: _annual_candidates(cf, c, t, as_of, fy_set) for t in c.tags}
        for end in fy_ends:
            chosen = None
            seen = {}
            for t in c.tags:
                cands = [r for r in by_tag[t] if r["end"] == end]
                if cands:
                    seen[t] = sorted(cands, key=lambda r: r["filed"])[-1]["val"]
                    if chosen is None:
                        chosen = (t, cands)
            if chosen is None:
                missing.append({"concept": c.key, "period_end": end, "reason": f"no 10-K value for tags {list(c.tags)} filed on/before {as_of}"})
                continue
            if len(set(seen.values())) > 1:
                tag_conflicts.append({"concept": c.key, "period_end": end, "values_by_tag": seen})
            rec = _fact_record(ticker, c, chosen[0], end, chosen[1])
            facts[rec["fact_id"]] = rec
    return {"fiscal_year_ends": fy_ends, "facts": facts, "missing": missing, "tag_conflicts": tag_conflicts}


def extract_latest_instants(cf: dict, ticker: str, as_of: str, keys: list[str]) -> dict:
    """Most recent balance-sheet values from 10-K or 10-Q filed on/before as_of.
    All keys are taken from the SAME period end (the latest one where the
    first key exists) to keep the balance sheet internally consistent."""
    forms = ANNUAL_FORMS | QUARTERLY_FORMS
    def rows(c):
        for t in c.tags:
            rs = [r for r in _raw_rows(cf, c, t) if r.get("form") in forms and r.get("filed", "9999") <= as_of and "start" not in r]
            if rs:
                return t, rs
        return None, []
    t0, r0 = rows(CONCEPT_BY_KEY[keys[0]])
    if not r0:
        return {"period_end": None, "facts": {}, "missing": keys}
    end = max(r["end"] for r in r0)
    out, missing = {}, []
    for k in keys:
        c = CONCEPT_BY_KEY[k]
        t, rs = rows(c)
        cands = [r for r in rs if r["end"] == end]
        if not cands:
            missing.append(k)
            continue
        rec = _fact_record(ticker, c, t, end, cands)
        rec["fact_id"] = f"F:{ticker}:{k}:{end}:latest"
        out[rec["fact_id"]] = rec
    return {"period_end": end, "facts": out, "missing": missing}


def extract_cover_shares(cf: dict, ticker: str, as_of: str) -> dict | None:
    rs = [r for r in _raw_rows(cf, COVER_SHARES, COVER_SHARES.tags[0]) if r.get("filed", "9999") <= as_of]
    if not rs:
        return None
    end = max(r["end"] for r in rs)
    rec = _fact_record(ticker, COVER_SHARES, COVER_SHARES.tags[0], end, [r for r in rs if r["end"] == end])
    return rec


SHARE_BASED = {"eps_diluted": "per_share", "shares_outstanding": "shares", "diluted_shares_weighted": "shares",
               "shares_outstanding_cover": "shares"}


def apply_split_adjustment(facts: dict, splits: list | None, split_source: str) -> None:
    """Adds value_split_adjusted / split_factor to share-based facts, in place.
    factor = product of split ratios with split date AFTER the filing date of the
    selected value (a filing made after a split already reports post-split
    figures). `splits` = [{"date", "ratio"}]; None means unknown -> facts are
    marked split_status='unknown' and metrics must not compare them across time."""
    for f in facts.values():
        kind = SHARE_BASED.get(f["concept"])
        if not kind:
            continue
        if splits is None:
            f["split_status"] = "unknown"
            continue
        factor = 1.0
        for sp in splits:
            if sp["date"] > f["filed"]:
                factor *= sp["ratio"]
        f["split_factor"] = factor
        fo = 1.0
        for sp in splits:
            if sp["date"] > f["original_filed"]:
                fo *= sp["ratio"]
        f["split_factor_original"] = fo
        f["split_source"] = split_source
        f["split_status"] = "adjusted" if factor != 1.0 else "no_adjustment_needed"
        f["value_split_adjusted"] = f["value"] / factor if kind == "per_share" else f["value"] * factor


def value(f: dict | None):
    """Comparable value: split-adjusted for share-based concepts, else as reported."""
    if f is None:
        return None
    return f.get("value_split_adjusted", f["value"])


def get(facts: dict, ticker: str, concept: str, end: str) -> dict | None:
    return facts.get(f"F:{ticker}:{concept}:{end}")
