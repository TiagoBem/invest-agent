"""End-to-end company analysis: fetch -> snapshot -> facts -> quality ->
metrics -> price -> valuation -> (report, registry).

`fetch_inputs` touches the network and writes snapshots. `analyze` is a pure
function of (snapshots, as_of, assumptions): rerunning it on the same inputs
must give identical facts/metrics/valuation (tested)."""
import csv
import io
import json
from datetime import date, timedelta
from pathlib import Path

from . import METHODOLOGY_VERSION, facts as F, metrics as M, quality as Q, sources as S, valuation as V
from .common import hashchain
from .adapters import AdapterError, treasury as TSY
from .snapshots import SnapshotStore

BALANCE_KEYS = ["cash", "securities_current", "securities_noncurrent", "lt_debt_total",
                "lt_debt_current", "lt_debt_noncurrent", "commercial_paper", "short_term_borrowings", "equity"]


YAHOO_OVERRIDE = ("personal research; Yahoo terms not read; stored locally only, excluded from any "
                  "publication (contract allowed_redistribution=False); flagged unvalidated_source")
XCHECK_OVERRIDE = "single attempt for a price cross-check; terms not read; local only, never published"


def source_keys(ticker: str, cik: str, as_of: str | None = None) -> dict:
    c = S.cik10(cik)
    year = (as_of or date.today().isoformat())[:4]
    return {"companyfacts": f"sec_companyfacts:CIK{c}", "submissions": f"sec_submissions:CIK{c}",
            "price": f"yahoo_chart:{ticker}", "rates": f"us_treasury_par_yield:{year}",
            "xcheck_stooq": f"stooq:{ticker}", "xcheck_nasdaq": f"nasdaq:{ticker}"}


def fetch_inputs(base: Path, ticker: str, cik: str, as_of: str, fetcher=None) -> dict:
    import uuid
    st = SnapshotStore(base)
    kw = {"batch_id": uuid.uuid4().hex[:12]}
    if fetcher is not None:
        kw["fetcher"] = fetcher
    k = source_keys(ticker, cik, as_of)
    out = {
        "companyfacts": st.fetch_and_store(k["companyfacts"], S.sec_companyfacts_url(cik), "json", **kw),
        "submissions": st.fetch_and_store(k["submissions"], S.sec_submissions_url(cik), "json", **kw),
        "price": st.fetch_and_store(k["price"], S.yahoo_chart_url(ticker), "json", licence_override=YAHOO_OVERRIDE, **kw),
        # Risk-free: US Treasury par yield curve (CC0). FRED is no longer fetched (ADR-0001).
        "rates": st.fetch_and_store(k["rates"], TSY.url(int(as_of[:4])), "csv", **kw),
        # second-source price cross-checks: one attempt each, short timeout
        "xcheck_stooq": st.fetch_and_store(k["xcheck_stooq"], S.STOOQ_URL.format(t=ticker.lower()), "csv",
                                           licence_override=XCHECK_OVERRIDE, attempts=1, timeout=10, **kw),
        "xcheck_nasdaq": st.fetch_and_store(k["xcheck_nasdaq"], S.NASDAQ_URL.format(t=ticker), "json",
                                            headers={"Accept": "application/json"},
                                            licence_override=XCHECK_OVERRIDE, attempts=1, timeout=10, **kw),
    }
    return {name: e["snapshot_id"] or f"FAILED:{e['index']}" for name, e in out.items()}


def _snap_meta(e):
    return {k: e.get(k) for k in ("snapshot_id", "source_key", "url", "retrieved_at_utc", "retrieved_at_lisbon",
                                  "http_status", "status", "error", "sha256", "bytes", "path", "index")}


def _xcheck(st: SnapshotStore, key: str, kind: str, price: float | None, price_date: str | None,
            price_entry: dict, max_main_index: int) -> dict:
    """Try to parse a second-source price fetched in the SAME batch as the price
    snapshot (deterministic for re-analysis). Legacy entries without batch_id:
    the attempt must lie within two manifest entries after the pinned inputs.
    Returns an explicit status, never a guess."""
    e = None
    for x in reversed(st.entries()):
        if x["source_key"] != key:
            continue
        if price_entry.get("batch_id"):
            if x.get("batch_id") == price_entry["batch_id"]:
                e = x
                break
        elif max_main_index < x["index"] <= max_main_index + 2:
            e = x
            break
    if e is None:
        return {"source_key": key, "status": "not_attempted"}
    res = {"source_key": key, "manifest_index": e["index"], "fetch_status": e["status"], "http_status": e["http_status"],
           "url": e["url"], "sha256": e["sha256"], "error": e["error"]}
    if e["status"] != "ok":
        res["status"] = "unavailable"
        return res
    b = st.load_bytes(e)
    try:
        if kind == "stooq":
            rows = list(csv.DictReader(io.StringIO(b.decode("utf-8"))))
            if not rows or "Close" not in rows[-1]:
                raise ValueError("not a Stooq CSV (likely bot-challenge page)")
            p2, d2 = float(rows[-1]["Close"]), rows[-1]["Date"]
        else:
            d = json.loads(b)
            p2 = float(str(d["data"]["primaryData"]["lastSalePrice"]).replace("$", "").replace(",", ""))
            d2 = None
    except Exception as ex:
        res.update(status="unparseable", error=f"{type(ex).__name__}: {ex}")
        return res
    res.update(status="ok", price=p2, price_date=d2,
               rel_diff=(abs(p2 - price) / price) if price else None)
    return res


def analyze(base: Path, ticker: str, cik: str, as_of: str, assumptions_path: Path,
            snapshot_ids: dict | None = None) -> dict:
    st = SnapshotStore(base)
    keys = source_keys(ticker, cik, as_of)
    used = {}
    for name in ("companyfacts", "submissions", "price", "rates"):
        if snapshot_ids and snapshot_ids.get(name, "").startswith("S:"):
            used[name] = st.get(snapshot_ids[name])
        else:
            used[name] = st.latest_ok(keys[name])
    nulls = []
    if used["companyfacts"] is None:
        raise RuntimeError("no usable SEC companyfacts snapshot; cannot analyse")
    cf = S.parse_json(st.load_bytes(used["companyfacts"]))
    subs = S.parse_json(st.load_bytes(used["submissions"])) if used["submissions"] else None

    # price (unvalidated source) + splits
    price_block, splits = None, None
    if used["price"] is not None:
        try:
            y = S.parse_yahoo_chart(st.load_bytes(used["price"]))
            closes = [c for c in y["closes"] if c[0] <= as_of]
            last_close = closes[-1] if closes else None
            p, pd_ = y["regular_market_price"], y["regular_market_date"]
            if pd_ and pd_ > as_of:   # point-in-time: never use a price after as_of
                p, pd_ = (last_close[1], last_close[0]) if last_close else (None, None)
            price_block = {
                "price": p, "price_date": pd_, "currency": y["currency"], "symbol": y["symbol"],
                "exchange": y["exchange"], "basis": "regularMarketPrice (last regular-session price) from Yahoo chart meta",
                "source": "Yahoo Finance chart endpoint (unofficial, undocumented)",
                "unvalidated_source": True, "snapshot_id": used["price"]["snapshot_id"],
                "url": used["price"]["url"],
                "internal_consistency": {
                    "last_close_date": last_close[0] if last_close else None,
                    "last_close": last_close[1] if last_close else None,
                    "matches_price": bool(last_close and pd_ == last_close[0] and abs(last_close[1] - p) / p < 0.001) if p else None,
                    "note": "same provider; NOT an independent cross-check"},
            }
            splits = [{"date": s_["date"], "ratio": s_["ratio"]} for s_ in y["splits"] if s_["date"] <= as_of]
        except S.ParseError as e:
            nulls.append({"item": "price", "reason": f"Yahoo snapshot unparseable: {e}"})
    else:
        nulls.append({"item": "price", "reason": "no successful price snapshot"})
    if price_block:
        mx = max(v_["index"] for v_ in used.values() if v_)
        price_block["cross_checks"] = [
            _xcheck(st, keys["xcheck_stooq"], "stooq", price_block["price"], price_block["price_date"], used["price"], mx),
            _xcheck(st, keys["xcheck_nasdaq"], "nasdaq", price_block["price"], price_block["price_date"], used["price"], mx)]
        ok = [c for c in price_block["cross_checks"] if c["status"] == "ok"]
        price_block["cross_check_status"] = ("confirmed_within_1pct" if ok and all(c["rel_diff"] is not None and c["rel_diff"] < 0.01 for c in ok)
                                             else "disagreement" if ok else "no_independent_source_available")

    # rates: Treasury 10y par yield (current); legacy FRED DGS10 snapshots are read ONLY to
    # reproduce analyses registered before ADR-0001 (pinned snapshot ids); never fetched.
    rf = None
    e_r = used["rates"]
    if e_r is not None and e_r["source_key"].startswith("fred:"):
        try:
            rf = S.parse_fred_latest(st.load_bytes(e_r))
            if rf["observation_date"] > as_of:
                rf = None
                nulls.append({"item": "risk_free", "reason": "DGS10 observation after as_of"})
            else:
                rf.update(snapshot_id=e_r["snapshot_id"], url=e_r["url"])
        except S.ParseError as e:
            nulls.append({"item": "risk_free", "reason": f"FRED snapshot unparseable: {e}"})
    elif e_r is not None:
        try:
            o = TSY.latest_on_or_before(TSY.parse(st.load_bytes(e_r), e_r["snapshot_id"]), "10 Yr", as_of)
            if o is None:
                nulls.append({"item": "risk_free", "reason": f"no Treasury 10 Yr observation on or before {as_of} in {e_r['source_key']}"})
            else:
                rf = {"series": "UST:PAR:10Yr", "source_id": "us_treasury",
                      "label": "US Treasury 10-year par yield (daily par yield curve)",
                      "observation_date": o.observation_time[:10], "value_percent": o.value,
                      "value_raw": f"{o.value}", "snapshot_id": e_r["snapshot_id"], "url": e_r["url"]}
        except AdapterError as e:
            nulls.append({"item": "risk_free", "reason": f"Treasury snapshot unparseable: {e}"})
    else:
        nulls.append({"item": "risk_free", "reason": "no successful risk-free snapshot (US Treasury)"})

    # facts
    ex = F.extract_annual(cf, ticker, as_of)
    F.apply_split_adjustment(ex["facts"], splits, "yahoo_chart_events (unvalidated; checked vs SEC restatements)")
    bal = F.extract_latest_instants(cf, ticker, as_of, BALANCE_KEYS)
    cover = F.extract_cover_shares(cf, ticker, as_of)
    all_facts = dict(ex["facts"]) | bal["facts"]
    if cover:
        F.apply_split_adjustment({cover["fact_id"]: cover}, splits, "yahoo_chart_events")
        all_facts[cover["fact_id"]] = cover
    for f in all_facts.values():
        f["snapshot_id"] = used["companyfacts"]["snapshot_id"]
    checks = Q.run_checks(ex, ticker, as_of)
    mets = M.compute(ex, ticker)
    last = ex["fiscal_year_ends"][-1]

    # balance for valuation
    bfacts = {f["concept"]: f for f in bal["facts"].values()}
    td_parts, td_in = 0.0, []
    if "lt_debt_total" in bfacts:
        td_parts += bfacts["lt_debt_total"]["value"]; td_in.append(bfacts["lt_debt_total"]["fact_id"])
    elif "lt_debt_current" in bfacts and "lt_debt_noncurrent" in bfacts:
        td_parts += bfacts["lt_debt_current"]["value"] + bfacts["lt_debt_noncurrent"]["value"]
        td_in += [bfacts["lt_debt_current"]["fact_id"], bfacts["lt_debt_noncurrent"]["fact_id"]]
    else:
        td_parts = None
    if td_parts is not None:
        for k_ in ("commercial_paper", "short_term_borrowings"):
            if k_ in bfacts:
                td_parts += bfacts[k_]["value"]; td_in.append(bfacts[k_]["fact_id"])
    liquid = [bfacts.get(k_) for k_ in ("cash", "securities_current", "securities_noncurrent")]
    net_cash = (sum(f["value"] for f in liquid) - td_parts) if td_parts is not None and all(liquid) else None
    net_cash_item = {"value": net_cash, "period_end": bal["period_end"],
                     "formula": "cash + securities_current + securities_noncurrent - (term debt + commercial paper + short-term borrowings)",
                     "inputs": [f["fact_id"] for f in liquid if f] + td_in,
                     "null_reason": None if net_cash is not None else "balance-sheet inputs missing"}

    assumptions = json.loads(Path(assumptions_path).read_text())
    a_sha = hashchain.sha256_hex(Path(assumptions_path).read_bytes())
    fcf0 = mets[f"M:{ticker}:fcf:{last}"]["value"]
    fcf0_sbc = mets[f"M:{ticker}:fcf_after_sbc:{last}"]["value"]
    shares = cover["value"] if cover else None
    val = {"inputs": {"fcf0_metric": f"M:{ticker}:fcf:{last}", "fcf0": fcf0,
                      "fcf0_after_sbc_metric": f"M:{ticker}:fcf_after_sbc:{last}", "fcf0_after_sbc": fcf0_sbc,
                      "net_cash": net_cash_item, "shares_fact": cover["fact_id"] if cover else None, "shares": shares,
                      "risk_free": rf, "assumption_set_id": assumptions["assumption_set_id"], "assumptions_sha256": a_sha},
           "scenarios": {}, "reverse_dcf": None, "null_reasons": []}
    n1, n2 = assumptions["years_stage1"], assumptions["years_fade"]
    can_value = None not in (fcf0, net_cash, shares, rf)
    if not can_value:
        val["null_reasons"].append("valuation skipped: missing FCF, net cash, shares or risk-free rate")
    else:
        rfr = rf["value_percent"] / 100
        for name, sc in assumptions["scenarios"].items():
            r = rfr + sc["equity_risk_premium"]
            res = V.dcf(fcf0, sc["growth_stage1"], n1, n2, sc["terminal_growth"], r, net_cash, shares)
            res_sbc = V.dcf(fcf0_sbc, sc["growth_stage1"], n1, n2, sc["terminal_growth"], r, net_cash, shares) if fcf0_sbc else None
            val["scenarios"][name] = {"assumptions": sc, "discount_rate": r, "per_share": res["per_share"],
                                      "enterprise_value": res["enterprise_value"], "equity_value": res["equity_value"],
                                      "terminal_share_of_value": res["terminal_share_of_value"],
                                      "per_share_sbc_deducted": res_sbc["per_share"] if res_sbc else None,
                                      "flows": res["flows"]}
        if price_block and price_block["price"]:
            b = assumptions["scenarios"]["base"]
            r = rfr + b["equity_risk_premium"]
            g = V.reverse_dcf_growth(price_block["price"], fcf0, n1, n2, b["terminal_growth"], r, net_cash, shares)
            g_sbc = V.reverse_dcf_growth(price_block["price"], fcf0_sbc, n1, n2, b["terminal_growth"], r, net_cash, shares) if fcf0_sbc else None
            val["reverse_dcf"] = {"price": price_block["price"], "discount_rate": r, "terminal_growth": b["terminal_growth"],
                                  "years_stage1": n1, "years_fade": n2, "implied_growth_stage1": g,
                                  "implied_growth_stage1_sbc_deducted": g_sbc,
                                  "null_reason": None if g is not None else "no solution in [-50%, +100%]"}
        else:
            val["null_reasons"].append("reverse DCF skipped: no price")

    # own-history multiples (trailing fiscal year basis, point-in-time at each 10-K filing date)
    mult = {"history": [], "current": None, "null_reasons": []}
    if price_block:
        y = S.parse_yahoo_chart(st.load_bytes(used["price"]))
        closes = [c for c in y["closes"] if c[0] <= as_of]
        for e in ex["fiscal_year_ends"]:
            eps = F.get(ex["facts"], ticker, "eps_diluted", e)
            ocf, capex = F.get(ex["facts"], ticker, "operating_cash_flow", e), F.get(ex["facts"], ticker, "capex", e)
            sh = F.get(ex["facts"], ticker, "shares_outstanding", e)
            if eps is None:
                continue
            filed = eps["original_filed"]
            pc = S.close_on_or_before(closes, filed)
            if pc is None:
                mult["history"].append({"period_end": e, "null_reason": "no price history on/before filing date"})
                continue
            eps_adj = eps["original_value"] / eps.get("split_factor_original", 1.0)
            pe = pc[1] / eps_adj if eps_adj > 0 else None
            pfcf = None
            if ocf and capex and sh:
                fcf_o = ocf["original_value"] - capex["original_value"]
                mcap = pc[1] * sh["original_value"] * sh.get("split_factor_original", 1.0)
                pfcf = mcap / fcf_o if fcf_o > 0 else None
            mult["history"].append({"period_end": e, "filing_date": filed, "price_date": pc[0], "price": pc[1],
                                    "eps_split_adjusted": eps_adj, "pe": pe, "p_fcf": pfcf,
                                    "inputs": [eps["fact_id"]] + ([ocf["fact_id"], capex["fact_id"], sh["fact_id"]] if ocf and capex and sh else [])})
        eps_l = F.get(ex["facts"], ticker, "eps_diluted", last)
        if eps_l and price_block["price"] and shares and fcf0:
            pe_c = price_block["price"] / F.value(eps_l)
            pfcf_c = price_block["price"] * shares / fcf0
            hist_pe = [h.get("pe") for h in mult["history"][:-1]]
            hist_pf = [h.get("p_fcf") for h in mult["history"][:-1]]
            mult["current"] = {"pe": pe_c, "p_fcf": pfcf_c, "pe_hist_median": V.median(hist_pe),
                               "pe_hist_min": min([x for x in hist_pe if x], default=None),
                               "pe_hist_max": max([x for x in hist_pe if x], default=None),
                               "pe_percentile_vs_history": V.percentile_rank(hist_pe, pe_c),
                               "p_fcf_hist_median": V.median(hist_pf),
                               "p_fcf_percentile_vs_history": V.percentile_rank(hist_pf, pfcf_c),
                               "basis": "current price / latest fiscal-year diluted EPS (not TTM); history = price at each 10-K filing date / that 10-K's EPS",
                               "history_window": [h["period_end"] for h in mult["history"][:-1]]}
    else:
        mult["null_reasons"].append("no price source")

    company = None
    if subs:
        company = {k: subs.get(k) for k in ("name", "cik", "sic", "sicDescription", "tickers", "exchanges",
                                            "fiscalYearEnd", "stateOfIncorporation", "category")}
        r = subs["filings"]["recent"]
        tenk = [(r["filingDate"][i], r["accessionNumber"][i], r["reportDate"][i], r["primaryDocument"][i])
                for i in range(len(r["form"])) if r["form"][i] == "10-K" and r["filingDate"][i] <= as_of]
        if tenk:
            fd, acc, rd, doc = max(tenk)
            company["latest_10k"] = {"filed": fd, "accession": acc, "report_date": rd,
                                     "url": f"https://www.sec.gov/Archives/edgar/data/{int(S.cik10(cik))}/{acc.replace('-', '')}/{doc}"}
        nxt = [(r["filingDate"][i], r["form"][i]) for i in range(len(r["form"])) if r["form"][i] == "10-Q" and r["filingDate"][i] <= as_of]
        company["latest_10q_filed"] = max(nxt)[0] if nxt else None

    return {
        "schema": "analysis_bundle/1", "methodology_version": METHODOLOGY_VERSION,
        "ticker": ticker, "cik": S.cik10(cik), "as_of": as_of,
        "snapshots": {k: _snap_meta(v) for k, v in used.items() if v},
        "company": company, "fiscal_year_ends": ex["fiscal_year_ends"], "facts": all_facts,
        "missing_facts": ex["missing"] + [{"concept": k, "period_end": bal["period_end"], "reason": "not in latest balance sheet"} for k in bal["missing"]],
        "tag_conflicts": ex["tag_conflicts"], "quality_checks": checks, "quality_summary": Q.summary(checks),
        "metrics": mets, "price": price_block, "valuation": val, "multiples": mult,
        "latest_balance_period_end": bal["period_end"], "cover_shares_fact": cover["fact_id"] if cover else None,
        "assumptions": assumptions, "nulls": nulls,
    }


def bundle_core_hash(bundle: dict) -> str:
    core = {k: bundle[k] for k in ("facts", "metrics", "valuation", "multiples", "quality_checks", "price")}
    return hashchain.sha256_hex(hashchain.canonical_json(core))
