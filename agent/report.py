"""Markdown report generator. Every number is emitted through Refs.num(),
which attaches a reference label resolving to a fact, metric, price, rate,
assumption, valuation output or quality check, each traceable to a snapshot."""
from datetime import date

from . import METHODOLOGY_VERSION
from .facts import value as fval



def rate_ref_id(rf: dict) -> str:
    """Legacy FRED records keep their original reference id (reproducibility)."""
    return f"FRED:DGS10:{rf['observation_date']}" if rf.get("series") == "DGS10" else f"{rf['series']}:{rf['observation_date']}"


def rate_label(rf: dict) -> str:
    if rf.get("series") == "DGS10":
        return "US 10-year Treasury constant-maturity yield (DGS10, FRED; legacy source, see ADR-0001)"
    return rf.get("label", rf["series"])


def rate_short(rf: dict) -> str:
    return "DGS10" if rf.get("series") == "DGS10" else "UST 10y par yield"

class Refs:
    PREFIX = {"fact": "F", "metric": "M", "price": "P", "rate": "R", "assumption": "A",
              "valuation": "V", "quality": "Q", "snapshot": "S", "filing": "D"}

    def __init__(self, bundle):
        self.b = bundle
        self.index = {}        # label -> entry
        self.by_id = {}
        self.counters = {}

    def ref(self, kind: str, obj_id: str, description: str, snapshot_id: str | None, url: str | None = None, **extra) -> str:
        key = (kind, obj_id)
        if key in self.by_id:
            return self.by_id[key]
        p = self.PREFIX[kind]
        self.counters[p] = self.counters.get(p, 0) + 1
        label = f"[{p}{self.counters[p]}]"
        snap = None
        if snapshot_id:
            for s in self.b["snapshots"].values():
                if s["snapshot_id"] == snapshot_id:
                    snap = s
        self.index[label] = {"kind": kind, "id": obj_id, "description": description, "snapshot_id": snapshot_id,
                             "url": url or (snap["url"] if snap else None), "sha256": snap["sha256"] if snap else None, **extra}
        self.by_id[key] = label
        return label

    # helpers -------------------------------------------------------------
    def fact(self, f):
        return self.ref("fact", f["fact_id"], f"{f['label']} ({f['taxonomy']}:{f['tag']}), period end {f['period_end']}, "
                        f"{f['form']} accession {f['accession']} filed {f['filed']}", f["snapshot_id"])

    def metric(self, m):
        return self.ref("metric", m["metric_id"], f"{m['name']} = {m['formula']}; inputs: {', '.join(m['inputs'])}",
                        self.b["snapshots"]["companyfacts"]["snapshot_id"])

    @staticmethod
    def fmt(v, style):
        if v is None:
            return None
        if style == "bn":
            return f"{v / 1e9:,.2f}"
        if style == "pct":
            return f"{v * 100:.1f}%"
        if style == "x":
            return f"{v:.1f}"
        if style == "usd":
            return f"{v:,.2f}"
        if style == "shares_bn":
            return f"{v / 1e9:,.3f}"
        if style == "rate":
            return f"{v:.2f}%"
        raise ValueError(style)

    def num(self, v, style, label):
        if v is None:
            return "n/a"
        return f"{self.fmt(v, style)} {label}"


def _fact(b, concept, end):
    return b["facts"].get(f"F:{b['ticker']}:{concept}:{end}")


def _met(b, name, end):
    return b["metrics"].get(f"M:{b['ticker']}:{name}:{end}")


def render(bundle: dict, record_id: str, generated_at_lisbon: str) -> tuple[str, dict]:
    b, t = bundle, bundle["ticker"]
    R = Refs(b)
    L = []
    co = b["company"] or {}
    ends = b["fiscal_year_ends"]
    show = ends[-6:]
    last = ends[-1]
    snap_cf = b["snapshots"]["companyfacts"]["snapshot_id"]
    snap_sub = b["snapshots"].get("submissions", {}).get("snapshot_id")

    L += [f"# Company analysis: {co.get('name', t)} (`{t}`, CIK `{b['cik']}`)", "",
          f"- Analysis record: `{record_id}`; methodology `{b['methodology_version']}`; data as of {b['as_of']} (point in time: only filings filed on or before this date)",
          f"- Generated: {generated_at_lisbon} (Europe/Lisbon)",
          "- **Not investment advice.** This is a research aid. Tiago makes all investment decisions.",
          "- Every number carries a reference label resolving in Appendix A to a fact, metric, price, rate, assumption or valuation output and its raw snapshot (sha256).",
          ""]

    # 1 business summary
    L += ["## 1. Business summary (from filing data only)", ""]
    if co:
        sic_ref = R.ref("filing", f"submissions:{b['cik']}:profile", "Company profile fields in SEC submissions JSON", snap_sub)
        rev = _fact(b, "revenue", last)
        L += [f"- Registrant: {co.get('name')} {sic_ref}; SEC industry classification (SIC `{co.get('sic')}`): {co.get('sicDescription')} {sic_ref}.",
              f"- Exchanges / tickers per SEC: {', '.join(co.get('exchanges') or [])} / {', '.join(co.get('tickers') or [])} {sic_ref}; fiscal year end code `{co.get('fiscalYearEnd')}` {sic_ref}.",
              f"- Revenue in the latest fiscal year (period ending {last}): USD bn {R.num(fval(rev), 'bn', R.fact(rev))}." if rev else "- Latest revenue: n/a"]
        if co.get("latest_10k"):
            k = co["latest_10k"]
            d = R.ref("filing", f"10-K:{k['accession']}", f"Latest 10-K (accession {k['accession']}, report date {k['report_date']}, filed {k['filed']})", snap_sub, url=k["url"])
            L.append(f"- Latest annual report: 10-K filed {k['filed']} for the period ending {k['report_date']} {d}; latest 10-Q filed {co.get('latest_10q_filed')} {sic_ref}.")
    L += ["- No narrative description of products, segments or strategy has been extracted from filing text yet (10-K Item 1 / Item 1A parsing is not implemented). "
          "Any qualitative statement in this report is explicitly labelled **Analyst inference**.", ""]

    # 2 data quality
    qs = b["quality_summary"]
    L += ["## 2. Data quality", ""]
    qref = {}
    for c in b["quality_checks"]:
        qref[c["check_id"]] = R.ref("quality", c["check_id"], f"Quality check {c['check_id']}: {c['status']}; detail: {str(c['detail'])[:300]}", snap_cf)
    L.append("| Check | Status |")
    L.append("|---|---|")
    for c in b["quality_checks"]:
        L.append(f"| `{c['check_id']}` | {c['status']} {qref[c['check_id']]} |")
    L += ["", f"Missing (concept, period) pairs: {R.num(len(b['missing_facts']), 'x', R.ref('quality', 'missing_facts', 'Count of missing concept/period pairs; full list in Appendix C', snap_cf)).replace('.0 ', ' ')}. "
          "Missing values are left empty, never estimated.", ""]

    # 3 financials
    L += ["## 3. Key financials (annual, 10-K, USD bn unless stated)", "",
          "| Item | " + " | ".join(f"FY{e[:4]}" for e in show) + " |", "|---|" + "---|" * len(show)]
    rows = [("Revenue", "revenue", "bn"), ("Gross profit", "gross_profit", "bn"), ("Operating income", "operating_income", "bn"),
            ("Net income", "net_income", "bn"), ("Operating cash flow", "operating_cash_flow", "bn"), ("Capex", "capex", "bn"),
            ("FCF (OCF minus capex)", ("metric", "fcf"), "bn"), ("Share-based compensation", "sbc", "bn"),
            ("Dividends paid", "dividends_paid", "bn"), ("Buybacks", "buybacks", "bn"),
            ("Cash and equivalents", "cash", "bn"), ("Marketable securities, current", "securities_current", "bn"),
            ("Marketable securities, non-current", "securities_noncurrent", "bn"), ("Total debt", ("metric", "total_debt"), "bn"),
            ("Shareholders' equity", "equity", "bn"),
            ("Shares outstanding, bn (split-adjusted)", "shares_outstanding", "shares_bn"), ("Diluted EPS, USD (split-adjusted)", "eps_diluted", "usd")]
    for label, key, style in rows:
        cells = []
        for e in show:
            if isinstance(key, tuple):
                m = _met(b, key[1], e)
                cells.append(R.num(m["value"], style, R.metric(m)) if m else "n/a")
            else:
                f = _fact(b, key, e)
                cells.append(R.num(fval(f), style, R.fact(f)) if f else "n/a")
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    L += ["", "FY labels use the calendar year of the fiscal period end. Values are the latest filed on or before the as-of date (restatements included); "
          "original values and revisions are kept in the facts file.", ""]

    # 4 ratios
    L += ["## 4. Profitability, returns and capital allocation", "",
          "| Ratio | " + " | ".join(f"FY{e[:4]}" for e in show) + " |", "|---|" + "---|" * len(show)]
    for label, name, style in [("Gross margin", "gross_margin", "pct"), ("Operating margin", "operating_margin", "pct"),
                               ("Net margin", "net_margin", "pct"), ("FCF margin", "fcf_margin", "pct"),
                               ("FCF conversion (FCF / net income)", "fcf_conversion", "pct"), ("Effective tax rate", "effective_tax_rate", "pct"),
                               ("ROE (avg equity)", "roe", "pct"), ("ROIC (approximation, see definition)", "roic_approx", "pct"),
                               ("Dividend payout", "dividend_payout", "pct"), ("Total payout (dividends + buybacks)", "total_payout", "pct"),
                               ("Buybacks / FCF", "buybacks_to_fcf", "pct"), ("SBC / revenue", "sbc_to_revenue", "pct"),
                               ("Share count change YoY", "share_change_yoy", "pct")]:
        cells = []
        for e in show:
            m = _met(b, name, e)
            cells.append(R.num(m["value"], style, R.metric(m)) if m and m["value"] is not None else "n/a")
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    L += ["", "Definitions are in `agent/metrics.py` and in each metric's reference entry. ROE and ROIC are inflated by a small equity base after large buybacks; "
          "treat them as descriptive, not comparable across companies (**Analyst inference**).", ""]

    # 5 growth
    L += ["## 5. Growth (CAGR to the latest fiscal year)", "", "| Series | 3y | 5y | 10y |", "|---|---|---|---|"]
    for label, key in [("Revenue", "revenue"), ("Net income", "net_income"), ("Free cash flow", "fcf"),
                       ("Diluted EPS (split-adjusted)", "eps_diluted"), ("Shares outstanding (split-adjusted)", "shares_outstanding")]:
        cells = []
        for n in (3, 5, 10):
            m = b["metrics"].get(f"M:{t}:{key}_cagr_{n}y:{last}")
            cells.append(R.num(m["value"], "pct", R.metric(m)) if m and m["value"] is not None else "n/a")
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    L.append("")

    # 6 price
    p = b["price"]
    L += ["## 6. Market price", ""]
    pref = None
    if p and p["price"] is not None:
        pref = R.ref("price", f"price:{t}:{p['price_date']}", f"{p['basis']}; {p['source']}; UNVALIDATED SOURCE", p["snapshot_id"])
        L += [f"- Price used: USD {R.num(p['price'], 'usd', pref)} on {p['price_date']} ({p['exchange']}).",
              "- **Flag: `unvalidated_source`.** The Yahoo chart endpoint is unofficial and undocumented, and its terms do not clearly allow this use.",
              f"- Independent cross-check: **{p['cross_check_status']}**. Attempts: " +
              "; ".join(f"`{c['source_key']}` → {c['status']}" + (f" ({c.get('error') or ''})".replace('\n', ' ')[:120] if c['status'] != 'ok' else '') for c in p["cross_checks"]) + ".",
              f"- Same-provider consistency (not independent): last daily close date {p['internal_consistency']['last_close_date']}, matches price: `{p['internal_consistency']['matches_price']}`.", ""]
    else:
        L += ["- No usable price. Valuation comparisons that need a price are omitted.", ""]

    # 7 valuation
    v = b["valuation"]
    L += ["## 7. Valuation (DCF scenarios; all inputs below marked *Assumption* are analyst assumptions, not data)", ""]
    if v["scenarios"]:
        inp = v["inputs"]
        a = b["assumptions"]
        aref = R.ref("assumption", a["assumption_set_id"], f"Assumption set {a['assumption_set_id']} (config file, sha256 {inp['assumptions_sha256']}): {a['status']}", None)
        fcf_m = b["metrics"][inp["fcf0_metric"]]
        fcfs_m = b["metrics"][inp["fcf0_after_sbc_metric"]]
        nc = inp["net_cash"]
        ncref = R.ref("valuation", f"V:{t}:net_cash:{nc['period_end']}", f"Net cash = {nc['formula']}; inputs: {', '.join(nc['inputs'])}", snap_cf)
        sh = b["facts"][inp["shares_fact"]]
        rf = inp["risk_free"]
        rref = R.ref("rate", rate_ref_id(rf), f"{rate_label(rf)}, observation {rf['observation_date']}", rf["snapshot_id"])
        L += [f"- Base FCF (latest fiscal year): USD bn {R.num(fcf_m['value'], 'bn', R.metric(fcf_m))}; with SBC deducted: USD bn {R.num(fcfs_m['value'], 'bn', R.metric(fcfs_m))}.",
              f"- Net cash at {nc['period_end']} (latest balance sheet): USD bn {R.num(nc['value'], 'bn', ncref)}. Includes non-current marketable securities (*Assumption* {aref}).",
              f"- Shares: bn {R.num(sh['value'], 'shares_bn', R.fact(sh))} (cover page of the filing dated {sh['period_end']}).",
              f"- Risk-free rate: {rate_short(rf)} {R.num(rf['value_percent'], 'rate', rref)} on {rf['observation_date']}. Discount rate = risk-free + equity risk premium (*Assumption*, no beta).",
              f"- Structure: stage one of `{a['years_stage1']}` years at constant growth, then `{a['years_fade']}` years fading linearly to terminal growth (*Assumption* {aref}).", "",
              "| Scenario | Stage-one growth | Terminal growth | ERP | Discount rate | Value/share USD | Value/share, SBC deducted | Terminal value share of EV |",
              "|---|---|---|---|---|---|---|---|"]
        for name in ("bear", "base", "bull"):
            s = v["scenarios"].get(name)
            if not s:
                continue
            sa = s["assumptions"]
            ar = R.ref("assumption", f"{a['assumption_set_id']}:{name}", f"Scenario {name}: {sa['rationale']}", None)
            vr = R.ref("valuation", f"V:{t}:dcf:{name}", f"DCF {name}: per-share value = (PV explicit FCF + PV terminal + net cash) / shares; discount rate = " + rate_short(rf) + " + ERP", snap_cf)
            vr2 = R.ref("valuation", f"V:{t}:dcf_sbc:{name}", f"DCF {name} with base FCF after SBC", snap_cf)
            L.append(f"| {name} | {R.num(sa['growth_stage1'], 'pct', ar)} | {R.num(sa['terminal_growth'], 'pct', ar)} | {R.num(sa['equity_risk_premium'], 'pct', ar)} | "
                     f"{R.num(s['discount_rate'], 'pct', vr)} | {R.num(s['per_share'], 'usd', vr)} | {R.num(s['per_share_sbc_deducted'], 'usd', vr2)} | "
                     f"{R.num(s['terminal_share_of_value'], 'pct', vr)} |")
        lo, hi = v["scenarios"]["bear"]["per_share"], v["scenarios"]["bull"]["per_share"]
        L += ["", f"Valuation range (bear to bull, SBC not deducted): USD {R.num(lo, 'usd', R.by_id[('valuation', f'V:{t}:dcf:bear')])} to "
                  f"USD {R.num(hi, 'usd', R.by_id[('valuation', f'V:{t}:dcf:bull')])}."]
        rd = v.get("reverse_dcf")
        if rd and rd["implied_growth_stage1"] is not None:
            rr = R.ref("valuation", f"V:{t}:reverse_dcf", "Reverse DCF: stage-one growth that equates base-scenario DCF to the price (bisection)", snap_cf)
            L.append(f"Reverse DCF at the price used (base discount rate and terminal growth): implied stage-one FCF growth {R.num(rd['implied_growth_stage1'], 'pct', rr)}"
                     + (f"; with SBC deducted {R.num(rd['implied_growth_stage1_sbc_deducted'], 'pct', R.ref('valuation', f'V:{t}:reverse_dcf_sbc', 'Reverse DCF with FCF after SBC', snap_cf))}." if rd["implied_growth_stage1_sbc_deducted"] is not None else "."))
        L += ["", "Simplifications: annual end-of-year discounting from the valuation date; base FCF is the last reported fiscal year, not trailing twelve months; "
              "no beta, peer data or dilution modelling. The scenario numbers are assumptions chosen by the analyst (Grok Bot draft) and have **not** been reviewed by Tiago.", ""]
    else:
        L += ["- Valuation not computed: " + "; ".join(v["null_reasons"]), ""]

    # 8 multiples
    mu = b["multiples"]
    L += ["## 8. Multiples versus the company's own history (no peer data)", ""]
    if mu["history"]:
        L += ["| Fiscal year | Price at 10-K filing, USD | P/E | P/FCF |", "|---|---|---|---|"]
        pr_snap = b["price"]["snapshot_id"] if b["price"] else None
        for h in mu["history"]:
            if h.get("pe") is None and h.get("p_fcf") is None:
                continue
            hr = R.ref("valuation", f"V:{t}:multiples:{h['period_end']}", f"Price close on/before 10-K filing date {h['filing_date']} (Yahoo, unvalidated) / that 10-K's split-adjusted EPS and FCF; inputs: {', '.join(h['inputs'])}", pr_snap)
            L.append(f"| FY{h['period_end'][:4]} | {R.num(h['price'], 'usd', hr)} | {R.num(h['pe'], 'x', hr)} | {R.num(h['p_fcf'], 'x', hr)} |")
        c = mu["current"]
        if c:
            cr = R.ref("valuation", f"V:{t}:multiples:current", f"Current multiples: {c['basis']}", pr_snap)
            L += ["", f"Current P/E {R.num(c['pe'], 'x', cr)} vs historical median {R.num(c['pe_hist_median'], 'x', cr)} "
                      f"(range {R.num(c['pe_hist_min'], 'x', cr)} to {R.num(c['pe_hist_max'], 'x', cr)}; percentile vs history {R.num(c['pe_percentile_vs_history'], 'pct', cr)}). "
                      f"Current P/FCF {R.num(c['p_fcf'], 'x', cr)} vs historical median {R.num(c['p_fcf_hist_median'], 'x', cr)} "
                      f"(percentile {R.num(c['p_fcf_percentile_vs_history'], 'pct', cr)}).",
                  "Historical prices come from the same unvalidated source. A company's own history is a weak anchor: it says nothing about whether past multiples were justified.", ""]
    else:
        L += ["- Not available: " + "; ".join(mu["null_reasons"]), ""]

    # 9-12 judgement sections, driven by the numbers above
    rev3 = b["metrics"].get(f"M:{t}:revenue_cagr_3y:{last}")
    rev5 = b["metrics"].get(f"M:{t}:revenue_cagr_5y:{last}")
    fcf3 = b["metrics"].get(f"M:{t}:fcf_cagr_3y:{last}")
    tp = _met(b, "total_payout", last)
    fresh = next(c for c in b["quality_checks"] if c["check_id"] == "freshness.latest_fiscal_year")
    L += ["## 9. Key risks (**Analyst inference** grounded in the cited figures)", ""]
    if rev3 and rev5:
        L.append(f"- **Growth deceleration:** revenue CAGR 3y {R.num(rev3['value'], 'pct', R.metric(rev3))} vs 5y {R.num(rev5['value'], 'pct', R.metric(rev5))}; "
                 + (f"FCF CAGR 3y {R.num(fcf3['value'], 'pct', R.metric(fcf3))}." if fcf3 and fcf3["value"] is not None else "FCF trend n/a."))
    if v["scenarios"]:
        bs = v["scenarios"]["base"]
        L.append(f"- **Terminal-value dependence:** terminal value is {R.num(bs['terminal_share_of_value'], 'pct', R.by_id[('valuation', f'V:{t}:dcf:base')])} of base-case enterprise value, "
                 "so the result is driven mostly by long-run assumptions that cannot be verified.")
        L.append(f"- **Discount-rate sensitivity:** the risk-free rate is {R.num(v['inputs']['risk_free']['value_percent'], 'rate', R.by_id[('rate', rate_ref_id(v['inputs']['risk_free']))])}; "
                 "small changes in rates or the equity risk premium move the value materially.")
    if tp and tp["value"] is not None:
        L.append(f"- **Capital-return dependence:** total payout was {R.num(tp['value'], 'pct', R.metric(tp))} of net income in the latest year. "
                 "Per-share growth has partly come from buybacks, which depend on continued high FCF.")
    age = (date.fromisoformat(b["as_of"]) - date.fromisoformat(last)).days
    L += [f"- **Data recency:** the latest fiscal year ended {last}, {R.num(age, 'x', qref['freshness.latest_fiscal_year']).replace('.0 ', ' ')} days before the as-of date "
          f"(freshness check: {fresh['status']}). A new 10-K for the following fiscal year is probably close but is not in the data (**Analyst inference**). Quarterly (TTM) data is not used yet.",
          "- **Price-data risk:** the price and history come from an unvalidated source with no independent cross-check (section 6).",
          "- **Not covered:** risk factors disclosed in the 10-K (Item 1A), legal and regulatory matters, segment and geographic concentration, "
          "competition and product cycles. These are not extracted, so this list is incomplete by construction.", ""]

    L += ["## 10. Strongest counter-arguments", ""]
    if v["scenarios"] and p and p["price"]:
        base_v = v["scenarios"]["base"]["per_share"]
        bref = R.by_id[("valuation", f"V:{t}:dcf:base")]
        if p["price"] > base_v:
            L += [f"- *Against \"the price looks rich\":* the market may be pricing durable growth or capital returns above our base assumption. "
                  f"The implied stage-one growth (section 7) may be achievable if recent margins persist. The equity risk premium is a round-number *Assumption* {R.by_id[('assumption', b['assumptions']['assumption_set_id'])]}, and a lower one raises value sharply.",
                  "- *Against the method:* FCF-based DCF on a single fiscal year ignores the trend since then. Own-history multiples ignore regime changes in interest rates."]
        else:
            L += ["- *Against \"the price looks cheap\":* the base growth may be too optimistic given the three-year history, and the terminal value dominates the result.",
                  "- *Against the method:* the base-year FCF may be cyclically high."]
        L += [f"- *Against the data:* the price is unvalidated {pref}. The latest annual figures are about a year old. "
              f"The base-case value USD {R.num(base_v, 'usd', bref)} is only as good as unreviewed assumptions.", ""]

    L += ["## 11. Invalidation conditions (what would change this analysis)", "",
          "- The next 10-K reports FY revenue or FCF growth outside the bear-to-bull growth range in section 7. Revisit the assumptions.",
          "- The ten-year Treasury yield moves by more than one percentage point from the value used. Recompute the discount rates.",
          "- Price moves outside the bear-to-bull valuation range, or a validated price source disagrees with the price used by more than one percent.",
          "- A quality check in section 2 turns to `fail` on refreshed data, or a restatement changes any input used in section 7.",
          "- Material events in filings (8-K) that this pipeline does not yet read. A manual review is required until 8-K monitoring exists.", ""]

    L += ["## 12. Conclusion", ""]
    if v["scenarios"] and p and p["price"]:
        sc = v["scenarios"]
        pr = p["price"]
        lo, base_v, hi = sc["bear"]["per_share"], sc["base"]["per_share"], sc["bull"]["per_share"]
        pos = ("below the bear-case value" if pr < lo else "between the bear and base values" if pr < base_v
               else "between the base and bull values" if pr <= hi else "above the bull-case value")
        L += [f"- The price used, USD {R.num(pr, 'usd', pref)}, is **{pos}** of the DCF range USD {R.num(lo, 'usd', R.by_id[('valuation', f'V:{t}:dcf:bear')])} "
              f"to USD {R.num(hi, 'usd', R.by_id[('valuation', f'V:{t}:dcf:bull')])} (base USD {R.num(base_v, 'usd', R.by_id[('valuation', f'V:{t}:dcf:base')])}).",
              "- **Confidence: low.** Reasons: the price source is unvalidated with no independent cross-check; the scenario assumptions are unreviewed drafts; "
              "fundamentals are annual, not TTM; there are no peer comparisons or text-based risk review; and the methodology has no forecast track record yet.",
              "- This is a description of how the price relates to explicit assumptions, not a recommendation. **Not investment advice; Tiago decides.**", ""]
    else:
        L += ["- No conclusion: valuation or price missing (see null reasons). **Not investment advice.**", ""]

    # appendices
    L += ["## Appendix A. Reference index", "", "| Ref | Kind | Id | Description | Snapshot | URL |", "|---|---|---|---|---|---|"]
    for lab, e in R.index.items():
        L.append(f"| {lab} | {e['kind']} | `{e['id']}` | {e['description'].replace('|', '/')} | `{e['snapshot_id']}` | {e['url'] or ''} |")
    L += ["", "## Appendix B. Snapshots used", "", "| Name | Snapshot id | Retrieved (UTC) | HTTP | sha256 | URL |", "|---|---|---|---|---|---|"]
    for name, s in b["snapshots"].items():
        L.append(f"| {name} | `{s['snapshot_id']}` | `{s['retrieved_at_utc']}` | `{s['http_status']}` | `{s['sha256']}` | {s['url']} |")
    if p:
        for c in p["cross_checks"]:
            L.append(f"| cross-check ({c['status']}) | `{c['source_key']}` | `n/a` | `{c.get('http_status')}` | `{c.get('sha256')}` | {c.get('url', '')} |")
    L += ["", "## Appendix C. Missing data and null reasons", ""]
    for m in b["missing_facts"]:
        L.append(f"- `{m['concept']}` @ {m['period_end']}: {m['reason']}")
    for n in b["nulls"]:
        L.append(f"- {n['item']}: {n['reason']}")
    L.append("")
    return "\n".join(L), R.index
