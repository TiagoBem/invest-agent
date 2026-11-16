"""Stage 2: deterministic research context (bundle kind "precomputed") from pinned, licence-cleared inputs only.

When `inputs["free_evidence"]` carries IEX closes, news metadata or paper holdings (D-111), the matching tool
outputs and evidence are emitted and the E:missing:* item for that key is left out. Otherwise the catalog entry
stays empty and the role abstains without an LLM call."""
import json

from ..adapters import ecb_fx as ECB, treasury as TSY
from ..analytics import macro as MAC, screen as S
from ..core import contracts as C
from ..snapshots import SnapshotStore
from .free_evidence import SERIES_PREFERRED_DAYS, empty_free_evidence

TOOL_CATALOG = {
    "rates": "US Treasury daily par yield curve: levels, spreads, changes (us_treasury, public domain)",
    "fx": "ECB euro reference rates: levels and changes (ecb_eurofxref)",
    "screen": "SEC XBRL fundamental screen metrics per company (sec_edgar)",
    "rank": "Fundamental ranking R/1 over the screen (derived)",
    "market_price": "Validated market prices: NO validated, licence-cleared source configured (no outputs)",
    "news": "Licence-cleared news/events: NO source configured (no outputs)",
    "portfolio": "Owner holdings: none supplied (no outputs)",
    "data_quality": "Run coverage and data-quality counts (internal)",
    "policy_odds": "Polymarket public prices as a policy-odds proxy. Derived bucket weights only. Not CME FedWatch.",
    "positioning": "CFTC TFF positioning, descriptive. Earlier COT tests were not supported.",
}

# Catalog entries added after the v1 bundle profile (D-120 Polymarket odds proxy, D-121 CFTC TFF positioning).
POST_V1_CATALOG = ("policy_odds", "positioning")

MISSING = {
    "prices": ("No validated, licence-cleared market price source is configured. Yahoo chart data are unvalidated and excluded "
               "from agents; Stooq timed out for an honest User-Agent; FRED terms do not permit storage or AI use here. "
               "Consequences: no valuation multiples, no expected returns, no technical analysis, no price-based opportunity "
               "or entry/exit statement is possible in this run."),
    "news": ("No licence-cleared news or event source is integrated (candidates under review in docs/DATA_SOURCES.md). "
             "Geopolitical and news-verification roles cannot run; no statement about current events is made."),
    "portfolio": ("The owner has not supplied holdings. Exposure, concentration and constraint checks exist as research tools "
                  "but have nothing to analyse; no position statement is possible."),
}


def _out(oid, tool, label, value, unit, inputs, sources, available_at, meta=None):
    return {"output_id": oid, "tool": tool, "label": label, "value": value, "unit": unit, "inputs": inputs, "sources": sources,
            "available_at": available_at, "null_reason": None, "meta": meta or {}}


def _apply_free(fe: dict, cutoff: str):
    """-> (tool outputs, evidence, catalog overrides). Prices are IEX only; the SIP close is not in `fe`."""
    outs, ev, cat = [], [], {}
    for p in fe.get("prices") or []:
        if not _avail_ok(p.get("available_at"), cutoff):
            continue
        oid = f"T:price:validated:iex:{p['symbol']}:{p['session']}"
        chk = p.get("price_validation") or {"status": "unchecked"}
        outs.append(_out(oid, "market_price", f"{p['symbol']} IEX session close", p["close"], "USD/share", [],
                         ["iex_hist"], p["available_at"],
                         {"price_validation": chk, "trades": p.get("trades"),
                          "basis": "IEX HIST venue close (D-095). Alpaca SIP is an in-memory flag only."}))
        if chk.get("rel_diff") is not None:
            outs.append(_out(f"T:price:validated:iex:{p['symbol']}:rel_diff", "market_price",
                             f"{p['symbol']} absolute relative difference of the in-memory SIP cross-check",
                             chk["rel_diff"], "ratio", [oid], ["internal"], p["available_at"],
                             {"status": chk.get("status"), "threshold": chk.get("threshold"), "feed": chk.get("feed")}))
    for row in fe.get("price_series") or []:
        closes = [c for c in (row.get("closes") or []) if _avail_ok(c.get("available_at"), cutoff) and c.get("close")]
        if not closes or not row.get("symbol"):
            continue
        sym = row["symbol"]
        outs.append(_out(f"T:price:series:iex:{sym}", "market_price", f"{sym} IEX daily close series",
                         [{"session": c["session"], "close": c["close"]} for c in closes], "series", [],
                         ["iex_hist"], closes[-1]["available_at"],
                         {"sessions": len(closes), "basis": "IEX HIST venue closes only. Alpaca series are not stored."}))
    for o in fe.get("fed_outputs") or []:
        if o.get("available_at") and not _avail_ok(o.get("available_at"), cutoff):
            continue
        outs.append(o)
    for o in fe.get("nyfed_outputs") or []:            # D-118: NY Fed reference rates (realised; not odds)
        if o.get("available_at") and not _avail_ok(o.get("available_at"), cutoff):
            continue
        outs.append(o)
    for o in fe.get("extra_outputs") or []:            # r3: rvol20/ATR20, EX-99.1 facts, BLS prints (macro_extras)
        if o.get("available_at") and not _avail_ok(o.get("available_at"), cutoff):
            continue
        outs.append(o)
    for e in fe.get("extra_evidence") or []:
        if e.get("available_at") and not _avail_ok(e.get("available_at"), cutoff):
            continue
        ev.append(e)
    if any(str(o.get("output_id", "")).startswith("T:odds:polymarket:") for o in outs):
        cat["odds"] = ("Polymarket prediction-market implied probabilities for Fed/ECB meeting buckets (mid of best "
                       "bid/ask, normalised; D-120). NOT CME FedWatch or futures-implied; thin books flagged")
    if any(str(o.get("output_id", "")).startswith("T:positioning:cftc_tff:") for o in outs):
        cat["positioning"] = ("CFTC COT Traders in Financial Futures net positions, % of OI, 1w change, 52w z (public "
                              "domain; D-121). Descriptive only: COT signals rejected in D-051/D-058")
    if any(str(o.get("output_id", "")).startswith("T:nowcast:") for o in outs):
        cat["nowcast"] = ("Official model nowcasts: Atlanta Fed GDPNow, Cleveland Fed CPI/core CPI m/m (D-153). "
                          "Descriptive, not probabilities")
    if any(str(o.get("output_id", "")).startswith("T:insider:") for o in outs):
        cat["insider"] = ("SEC Form 4 open-market purchase breadth from the quarterly Insider Transactions "
                          "Data Sets (D-153). Descriptive counts, not probabilities")
    if any(str(o.get("output_id", "")).startswith("T:narrative:x:") for o in outs):
        cat["narrative"] = ("X public-read post counts per topic and story headlines (D-122). Attention only; never "
                            "odds or prices")
    if any(str(o.get("output_id", "")).startswith("T:sec:8k:ex99:") for o in outs):
        cat["filing"] = "SEC 8-K item 2.02 EX-99.1 press-release facts (sec_edgar, public)"
    if any(":est:srw" in str(o.get("output_id", "")) or ":yoy_stated" in str(o.get("output_id", "")) for o in outs):
        cat["filing"] += ("; model surprise vs the issuer's own prior filings (SRW / SRW-drift SUE, is_estimate; "
                          "no street consensus) and issuer-stated YoY")
    if any(str(o.get("output_id", "")).startswith("T:fed:implied:") for o in outs):
        cat["fed_policy_path"] = ("Front-end policy-path proxy from Fed Board H.15 (bills/CMT minus EFFR, simple forwards). "
                                  "Priced channel distinct from 10y duration; NOT probabilities")
    if any(str(o.get("output_id", "")).startswith("T:rates:nyfed:") for o in outs):
        cat["nyfed_rates"] = ("NY Fed reference rates (SOFR/EFFR/OBFR/TGCR/BGCR levels, percentiles, volume, FOMC target "
                              "range, SOFR averages; D-118). Realised rates, subject to the Terms of Use at newyorkfed.org; "
                              "spreads/changes are derived. NOT probabilities")
    if any(str(o.get("output_id", "")).startswith("T:fed:implied:nyfed_h15:") for o in outs):
        cat["fed_policy_path"] = cat.get("fed_policy_path", "") + ("; H.15 bills minus SOFR and forwards minus the "
                                                                   "target-range midpoint (T:fed:implied:nyfed_h15:*, proxy)")
    if any(str(o.get("output_id", "")).startswith("T:macro:bls:") for o in outs):
        cat["macro"] = "BLS latest prints, monthly change and revisions vs the previous stored vintage (bls, public domain)"
    if any(o.get("tool") == "market_price" for o in outs):
        cat["market_price"] = ("IEX HIST session close and multi-day close series (D-095). "
                               "Alpaca SIP is an in-memory flag on the latest session only")
    for e in fe.get("news") or []:
        if e.get("available_at") and not _avail_ok(e.get("available_at"), cutoff):
            continue
        ev.append(e)
    if any(str(e.get("evidence_id", "")).startswith("E:news:") for e in ev):
        cat["news"] = "GDELT article-list metadata and/or Alpaca/Benzinga id, URL, time and symbols (titles paraphrased, not stored)"
        n_g = sum(len((e.get("content") or {}).get("items") or []) for e in ev if ":gdelt:" in e["evidence_id"])
        n_b = sum(len((e.get("content") or {}).get("items") or []) for e in ev if "benzinga" in e["evidence_id"])
        if n_g:
            outs.append(_out("T:news:items:gdelt", "news", "GDELT metadata articles in the packet", n_g, "count", [], ["gdelt"], None))
        if n_b:
            outs.append(_out("T:news:items:benzinga", "news", "Benzinga metadata items in the packet", n_b, "count", [],
                             ["alpaca_benzinga_meta"], None))
    h = fe.get("holdings")
    if h and (h.get("positions") is not None):
        ev.append({"evidence_id": "E:portfolio:holdings", "kind": "portfolio", "sources": ["internal"], "available_at": None,
                   "content": {"portfolio_id": h.get("portfolio_id"), "source": h.get("source"), "cash": h.get("cash"),
                               "positions": h.get("positions") or [],
                               "note": "Paper account records. Live marks are not stored."}})
        poss = h.get("positions") or []
        outs.append(_out("T:portfolio:positions:count", "portfolio", "Open paper positions", len(poss), "count",
                         ["E:portfolio:holdings"], ["internal"], None))
        if h.get("cash") is not None:
            outs.append(_out("T:portfolio:cash", "portfolio", "Paper cash balance", h["cash"], "USD",
                             ["E:portfolio:holdings"], ["internal"], None))
        for p in poss:
            sym = p["symbol"]
            outs.append(_out(f"T:portfolio:qty:{sym}", "portfolio", f"{sym} paper quantity", p["qty"], "quantity",
                             ["E:portfolio:holdings"], ["internal"], None))
            if p.get("avg_cost") is not None:
                outs.append(_out(f"T:portfolio:avg_cost:{sym}", "portfolio", f"{sym} average entry", p["avg_cost"],
                                 "USD/share", ["E:portfolio:holdings"], ["internal"], None))
        cat["portfolio"] = "Alpaca paper ledger or paper positions (own-account records; not a market-data series)"
    return outs, ev, cat


def _avail_ok(available_at, cutoff) -> bool:
    if not available_at:
        return True
    from datetime import datetime
    try:
        a = datetime.fromisoformat(str(available_at).replace("Z", "+00:00"))
        c = datetime.fromisoformat(str(cutoff).replace("Z", "+00:00"))
    except ValueError:
        return False
    return a <= c


def cite_aliases(outputs: list[dict]) -> list[dict]:
    """Cite ids MAC can use: T:rates:ust:* from Treasury prints, T:fx:ecb:eurusd from the USD-per-EUR print."""
    extra = []
    for o in outputs:
        oid = o.get("output_id") or ""
        base_inputs = [oid] + list(o.get("inputs") or [])
        if oid.startswith("T:rates:obs:"):
            extra.append({**o, "output_id": "T:rates:ust:" + oid[len("T:rates:obs:"):], "inputs": base_inputs})
        elif oid.startswith("T:rates:chg:"):
            extra.append({**o, "output_id": "T:rates:ust:chg:" + oid[len("T:rates:chg:"):], "inputs": base_inputs})
        elif oid.startswith("T:rates:spread:"):
            extra.append({**o, "output_id": "T:rates:ust:spread:" + oid[len("T:rates:spread:"):], "inputs": base_inputs})
        elif oid.startswith("T:fx:obs:") or oid.startswith("T:fx:chg:"):
            parts = oid.split(":")
            cur = parts[3]
            name = "eurusd" if cur == "USD" else "eur" + cur.lower()
            if oid.startswith("T:fx:obs:"):
                extra.append({**o, "output_id": f"T:fx:ecb:{name}:{parts[4]}", "inputs": base_inputs})
            else:
                extra.append({**o, "output_id": f"T:fx:ecb:{name}:chg:{parts[4]}", "inputs": base_inputs})
    return extra


def macro_series(rates_obs, fx_obs, cutoff: str, n: int = SERIES_PREFERRED_DAYS) -> list[dict]:
    """Recent Treasury par yields and the ECB EURUSD path, point in time, from the morning snapshots."""
    from datetime import datetime
    cut = datetime.fromisoformat(cutoff)

    def pit(obs):
        rows = [o for o in obs if o.value is not None and datetime.fromisoformat(o.publication_time) <= cut]
        rows.sort(key=lambda o: o.observation_time)
        return rows[-n:]

    outs = []
    by = {}
    for o in rates_obs or []:
        by.setdefault(o.series_id, []).append(o)
    for tenor, word in MAC.TENOR_WORDS.items():
        tail = pit(by.get(TSY.series_id(tenor), []))
        if not tail:
            continue
        key = tenor.replace(" ", "")
        outs.append(_out(f"T:rates:ust:series:{key}", "rates", f"US Treasury par yield series, {word} tenor",
                         [{"session": o.observation_time[:10], "value": o.value / 100} for o in tail], "series", [],
                         ["us_treasury"], tail[-1].publication_time,
                         {"sessions": len(tail), "series": TSY.series_id(tenor)}))
    for cur in MAC.FX:
        tail = pit([o for o in (fx_obs or []) if o.series_id == f"FX:EUR{cur}"])
        if not tail:
            continue
        name = "eurusd" if cur == "USD" else "eur" + cur.lower()
        outs.append(_out(f"T:fx:ecb:{name}:series", "fx", f"ECB euro reference series, {cur} per EUR",
                         [{"session": o.observation_time[:10], "value": o.value} for o in tail], "series", [],
                         ["ecb_eurofxref"], tail[-1].publication_time,
                         {"sessions": len(tail), "series": f"FX:EUR{cur}"}))
    return outs


def build(base, inputs: dict) -> tuple[dict, dict]:
    """Returns (bundle, aux). aux carries parsed observations and screen results for the report and forecasts."""
    st = SnapshotStore(base)
    as_of, cutoff = inputs["as_of"], inputs["information_cutoff"]
    snaps = inputs["snapshots"]

    def entry(name):
        s = snaps.get(name)
        return st.get(s["snapshot_id"]) if s and s.get("snapshot_id") and s["status"] == "ok" else None

    te, ee = entry("treasury"), entry("ecb")
    rates_obs = TSY.parse(st.load_bytes(te), te["snapshot_id"], te["retrieved_at_utc"]) if te else []
    fx_obs = ECB.parse(st.load_bytes(ee), ee["snapshot_id"], ee["retrieved_at_utc"]) if ee else []
    r_out, r_null = MAC.rates_outputs(rates_obs, cutoff) if rates_obs else ([], [{"item": "rates", "reason": "Treasury snapshot unavailable"}])
    f_out, f_null = MAC.fx_outputs(fx_obs, cutoff) if fx_obs else ([], [{"item": "fx", "reason": "ECB snapshot unavailable"}])
    # Bundle profile (D-135): inputs pinned before D-111 have no "free_evidence" key (every run since 28 Oct writes
    # one, empty or not). Such a day is rebuilt with the v1 profile: no cite aliases / macro series and no
    # D-120..D-121 catalog entries, so its committed bundle and recorded host answers replay byte-identical.
    legacy_v1 = "free_evidence" not in inputs
    macro_extra = [] if legacy_v1 else cite_aliases(r_out + f_out) + macro_series(rates_obs, fx_obs, cutoff)
    companies = []
    for u in inputs["universe"]:
        e = entry(f"companyfacts:{u['cik']}")
        if e is None:
            companies.append({"cik": u["cik"], "name": u["name"], "id": f"CIK{u['cik']}", "metrics": {}, "nulls": [],
                              "excluded_reason": "companyfacts snapshot not available (fetch failed)"})
            continue
        cf = json.loads(st.load_bytes(e))
        companies.append(S.company_screen(cf, u["cik"], u["name"], as_of))
    ranking = S.rank(companies)
    s_out, s_ev = S.outputs(inputs["universe"], companies, ranking) if companies else ([], [])
    fe = inputs.get("free_evidence") or empty_free_evidence(as_of)
    free_outs, free_ev, cat = _apply_free(fe, cutoff)
    catalog = dict(TOOL_CATALOG)
    if legacy_v1:
        for k in POST_V1_CATALOG:
            catalog.pop(k, None)
    catalog.update(cat)
    present = {"prices": any(o["output_id"].startswith("T:price:validated:") for o in free_outs),
               "news": any(str(e.get("evidence_id", "")).startswith("E:news:") for e in free_ev),
               "portfolio": any(e.get("evidence_id") == "E:portfolio:holdings" for e in free_ev)}
    dq = [
        _out("T:dq:universe:size", "data_quality", "Companies in the screening universe", len(inputs["universe"]), "count", [], ["internal"], None),
        _out("T:dq:rank:ranked", "data_quality", "Companies ranked (enough screen metrics)", len(ranking["ranked"]), "count", [], ["internal"], None),
        _out("T:dq:rank:excluded", "data_quality", "Companies excluded from the ranking", len(ranking["excluded"]), "count", [], ["internal"], None),
        _out("T:dq:fetch:failures", "data_quality", "Input fetch failures in this run", len(inputs["fetch_failures"]), "count", [], ["internal"], None),
    ]
    if present["prices"]:
        dq.append(_out("T:dq:prices:symbols", "data_quality", "Symbols with an IEX validated close",
                       sum(1 for o in free_outs if o["output_id"].startswith("T:price:validated:iex:") and not o["output_id"].endswith(":rel_diff")),
                       "count", [], ["internal"], None))
    ev = list(s_ev) + free_ev
    gap_tags = {"prices": ("price", "iex"), "news": ("news", "benzinga", "gdelt"), "portfolio": ("holding",)}
    for k, txt in MISSING.items():
        if present[k]:
            continue
        content = {"missing": k, "explanation": txt}
        hits = [g for g in (fe.get("gaps") or []) if any(t in g.lower() for t in gap_tags[k])]
        if hits:
            content["gaps"] = hits
        ev.append({"evidence_id": f"E:missing:{k}", "kind": "missing_data", "sources": ["internal"], "available_at": None,
                   "content": content})
    sids = ["us_treasury", "ecb_eurofxref", "sec_edgar", "yahoo_chart", "fred", "stooq"]
    if present["prices"]:
        sids.append("iex_hist")
    if any(":gdelt:" in str(e.get("evidence_id", "")) for e in free_ev):
        sids.append("gdelt")
    if any("benzinga" in str(e.get("evidence_id", "")) for e in free_ev):
        sids.append("alpaca_benzinga_meta")
    if any(str(o.get("output_id", "")).startswith(("T:rates:fed_h15:", "T:fx:fed_h10:")) for o in free_outs):
        sids.append("fed_ddp")
    if any(str(o.get("output_id", "")).startswith(("T:rates:nyfed:", "T:fed:implied:nyfed_h15:")) for o in free_outs):
        sids.append("nyfed_markets")
    for pre, sid in (("T:odds:polymarket:", "polymarket"), ("T:positioning:cftc_tff:", "cftc_cot"),
                     ("T:narrative:x:", "x_public_read"),            # D-120..D-122
                     ("T:nowcast:gdpnow:", "frb_atlanta_gdpnow"), ("T:nowcast:cle:", "frb_cleveland_nowcast")):  # D-153
        if any(str(o.get("output_id", "")).startswith(pre) for o in macro_extra + free_outs):
            sids.append(sid)
    for sid in sids:
        c = C.view(sid, inputs["information_cutoff"])
        ev.append({"evidence_id": f"E:source_status:{sid}", "kind": "source_status", "sources": ["internal"], "available_at": None,
                   "content": {"source_id": sid, "name": c.name, "validated_outcome_source": C.outcome_source_ok(sid),
                               "storage": c.allowed_storage, "ai_use": c.allowed_ai_use, "terms_status": c.terms_status,
                               "notes": c.notes}})
    ev.append({"evidence_id": "E:missing:nulls", "kind": "missing_data", "sources": ["internal"], "available_at": None,
               "content": {"rates_fx_nulls": r_null + f_null}})
    bundle = {"kind": "precomputed", "ticker": "DAILY", "as_of": as_of, "tool_catalog": catalog,
              "tool_outputs": r_out + f_out + macro_extra + s_out + free_outs + dq, "evidence": ev}
    aux = {"rates_obs": rates_obs, "fx_obs": fx_obs, "companies": companies, "ranking": ranking, "nulls": r_null + f_null}
    return bundle, aux
