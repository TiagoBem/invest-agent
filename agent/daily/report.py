"""Daily intelligence report (Markdown). Every number is a rendered tool output with a [T#] reference or a
registry/forecast value with a reference; identifiers and counts of records are in code spans. Lint-checked."""
from ..agents import report as AR
from ..agents.claims import CLAIM_TYPES
from ..agents.context import tools_for
from ..analytics import macro as MAC, screen as S

TOP, BOTTOM = 10, 5


def render(inputs, bundle, aux, run, forecasts, evaluation, health_status, manifest_rel) -> tuple[str, dict]:
    st = AR.RefState()
    reg = tools_for(bundle)
    O = reg.outputs

    def cite(oid):
        t = O.get(oid)
        return f"{AR.fmt(t)} {st.tool(t)}" if t else "n/a"

    def find(prefix):
        return sorted(k for k in O if k.startswith(prefix))

    as_of, cutoff = inputs["as_of"], inputs["information_cutoff"]
    prices = [k for k in O if k.startswith("T:price:validated:iex:") and not k.endswith(":rel_diff")]
    news_ids = [e["evidence_id"] for e in bundle.get("evidence", []) if str(e.get("evidence_id", "")).startswith("E:news:")]
    held = any(e.get("evidence_id") == "E:portfolio:holdings" for e in bundle.get("evidence", []))
    L = [f"# Daily intelligence report: {as_of}", "",
         f"- Run `daily-{as_of}`; information cutoff `{cutoff}` (Europe/Lisbon); agents provider `{run['provider']}`; "
         f"health `{health_status}`; manifest `{manifest_rel}`.",
         "- **Not investment advice.** Research aid only; the owner makes every decision. No orders, no trading.", "",
         "## Actionability", ""]
    if prices:
        L += ["Validated IEX session closes are in this run (venue trades, not the official consolidated close). "
              "They are a reference for research, not a trading signal, a valuation, or an expected return. "
              "An in-memory SIP cross-check is flagged on each close when a paper account is configured.", ""]
    else:
        L += ["**No actionable price-based conclusion is possible today.** No validated, licence-cleared market price source is "
              "configured, so this report contains no valuation, expected return, timing, entry/exit or opportunity call. "
              "Everything below is a description of official data and of reported fundamentals.", ""]
    L += ["## Data status", "",
          "| Input | Source key | Snapshot | Status | Retrieved (UTC) |", "|---|---|---|---|---|"]
    for name, s in sorted(inputs["snapshots"].items(), key=lambda kv: (not kv[0].startswith(("treasury", "ecb", "frames")), kv[0])):
        if name.startswith("companyfacts:"):
            continue
        status = "pinned fallback" if s.get("pinned_fallback") else s["status"]
        L.append(f"| `{name}` | `{s['source_key']}` | `{s['snapshot_id']}` | `{status}` | `{s['retrieved_at_utc']}` |")
    cf = [s for n, s in inputs["snapshots"].items() if n.startswith("companyfacts:")]
    pf = [s for s in cf if s.get("pinned_fallback")]
    fresh = sum(1 for s in cf if s["status"] == "ok" and not s.get("pinned_fallback"))
    if inputs.get("sec_status") and inputs["sec_status"] != "configured":
        L += ["", f"- SEC status: `{inputs['sec_status']}`. No SEC request was made; SEC inputs are earlier pinned "
              "snapshots (retrieval times above), not today's data."]
    px_words = f"Prices: IEX closes for {cite('T:dq:prices:symbols')}." if prices else "Prices: **missing** (no validated source)."
    news_words = "News: metadata is in the packet." if news_ids else "News: **missing** (no licence-cleared source)."
    hold_words = (f"Holdings: paper book supplied; open positions {cite('T:portfolio:positions:count')}"
                  + (f"; cash {cite('T:portfolio:cash')}" if "T:portfolio:cash" in O else "") + ".") if held else "Holdings: **not supplied**."
    L += ["", f"- SEC companyfacts: `{fresh}` of `{len(cf)}` fetched today; `{len(pf)}` from pinned snapshots. "
          f"Universe size {cite('T:dq:universe:size')}; ranked {cite('T:dq:rank:ranked')}; excluded {cite('T:dq:rank:excluded')}; "
          f"fetch failures {cite('T:dq:fetch:failures')}.",
          f"- {px_words} {news_words} {hold_words}", ""]
    if prices:
        L.append("### Validated prices (IEX HIST)")
        L.append("")
        for oid in sorted(prices):
            sym, session = oid.split(":")[4], oid.split(":")[5]
            flag = (O[oid].meta.get("price_validation") or {}).get("status", "unchecked")
            rel = f"T:price:validated:iex:{sym}:rel_diff"
            extra = f" Absolute relative difference {cite(rel)}." if rel in O else ""
            line = f"- `{sym}` session `{session}`: {cite(oid)}; cross-check `{flag}`.{extra}"
            if flag == "fail":
                line += " **Price validation failed** (IEX versus in-memory SIP above `0.5%`)."
            L.append(line)
        series_ids = sorted(k for k in O if k.startswith("T:price:series:iex:"))
        if series_ids:
            L.append("Multi-day IEX series (venue closes, not a signal). Each line is the session count and the last close, not the path:")
            for oid in series_ids:
                L.append(f"- `{oid}`: {AR.cited(O[oid], st)}.")
        L.append("")
    if news_ids:
        L.append("- News evidence ids: " + ", ".join(f"`{i}`" for i in news_ids) + ". Titles from the Benzinga wire are not stored.")
        if "T:news:items:gdelt" in O:
            L.append(f"- GDELT metadata articles: {cite('T:news:items:gdelt')}.")
        if "T:news:items:benzinga" in O:
            L.append(f"- Benzinga metadata items: {cite('T:news:items:benzinga')}.")
        L.append("")
    for n in aux["nulls"]:
        L.append(f"- Not computed: `{n['item']}`: {n['reason']}")
    L += ["", "## Macro snapshot (official data)", "", "### US Treasury par yield curve", "",
          "| Tenor | Latest | Change, one week | Change, one month |", "|---|---|---|---|"]
    for tenor, word in MAC.TENOR_WORDS.items():
        t = tenor.replace(" ", "")
        ob = find(f"T:rates:obs:{t}:")
        if not ob:
            continue
        L.append(f"| {word} | {cite(ob[-1])} | {cite(f'T:rates:chg:{t}:1w')} | {cite(f'T:rates:chg:{t}:1m')} |")
    sp = find("T:rates:spread:")
    L += [""] + [f"- {AR.cited(O[k], st)}" for k in sp]
    fed_points = [k for k in find("T:rates:fed_h15:") if ":series:" not in k]
    fed_paths = [k for k in find("T:rates:fed_h15:") if ":series:" in k]
    if fed_points or fed_paths:
        L += ["", "### Fed selected interest rates", "",
              "Labels that contain a series number are cited. A path is the session count and the last print, not every print."]
        for k in fed_points:
            L.append(f"- {AR.cited(O[k], st)}")
        for k in fed_paths:
            L.append(f"- {AR.cited(O[k], st)}")
    odds = find("T:odds:polymarket:")
    if odds:
        L += ["", "### Policy-odds proxy", "",
              "Normalised prices from a public prediction market. Not a central-bank probability and not CME FedWatch."]
        for k in odds:
            L.append(f"- {AR.cited(O[k], st)}")
    positioning = find("T:positioning:cftc_tff:")
    if positioning:
        L += ["", "### Positioning", "",
              "CFTC Traders in Financial Futures. Descriptive context for the risk section. "
              "Earlier COT tests were not supported, so these rows are not a signal."]
        for k in positioning:
            L.append(f"- {AR.cited(O[k], st)}")
    L += ["", "### ECB euro reference rates", "", "| Currency | Latest | Change, one week | Change, one month |", "|---|---|---|---|"]
    for cur in MAC.FX:
        ob = find(f"T:fx:obs:{cur}:")
        if ob:
            L.append(f"| {cur} | {cite(ob[-1])} | {cite(f'T:fx:chg:{cur}:1w')} | {cite(f'T:fx:chg:{cur}:1m')} |")
    L += ["", "- Treasury rows carry no publication timestamp; availability is the following midnight New York (conservative). "
          "ECB rates are for information only (ECB).", ""]
    rk = aux["ranking"]
    L += ["## Fundamental screen and ranking (NOT a recommendation, NOT a valuation)", "",
          f"- Universe rule `{S.RULE_U}`: largest US-GAAP filers by calendar-year revenue in SEC XBRL frames "
          f"(`{inputs['frames_period']}`). Biases: size, survivorship (current filers only), frames not point-in-time, "
          "US-GAAP only, banks/insurers poorly served by industrial metrics.",
          f"- Ranking rule `{S.RULE_R}`: mean of direction-aware percentiles over the screen metrics; a company needs "
          f"`{S.MIN_METRICS}` or more metrics. It measures reported quality/growth only and says **nothing** about "
          "price, valuation or expected return.", "",
          "| Position | Company | Composite | FCF margin | Operating margin | ROIC (approx.) | Revenue growth, three-year |",
          "|---|---|---|---|---|---|---|"]
    ranked = sorted(rk["ranked"], key=lambda r: r["position"])
    show = ranked[:TOP] + ([None] if len(ranked) > TOP + BOTTOM else []) + (ranked[-BOTTOM:] if len(ranked) > TOP + BOTTOM else ranked[TOP:])
    by = {c["cik"]: c for c in aux["companies"]}
    for r in show:
        if r is None:
            L.append("| … | … | … | … | … | … | … |")
            continue
        c = r["cik"]
        L.append(f"| {cite(f'T:rank:{c}:position')} | {AR_name(by[c]['name'])} (`CIK{c}`, FY end `{by[c].get('fy_end')}`) | "
                 f"{cite(f'T:rank:{c}:composite')} | {cite(f'T:screen:{c}:fcf_margin')} | {cite(f'T:screen:{c}:operating_margin')} | "
                 f"{cite(f'T:screen:{c}:roic_approx')} | {cite(f'T:screen:{c}:revenue_cagr_3y')} |")
    L += ["", "Excluded from the ranking:", ""]
    L += [f"- {AR_name(x['name'])} (`CIK{x['cik']}`): `{x['reason']}`" for x in rk["excluded"]] or ["- None."]
    L += ["", "## Opportunities", "",
          "| Field | Status |", "|---|---|",
          "| Validated price | " + ("IEX closes are in this report" if prices else "**unknown**: no validated source") + " |",
          "| Valuation (multiples, DCF vs price) | **not computed** |",
          "| Expected return | **not estimated** |",
          "| Timing / technical signal | " + ("see the technical analyst section" if prices else "**not available** (technical analyst abstained)") + " |",
          "| News / catalysts | " + ("metadata in the packet" if news_ids else "**not available** (no licence-cleared news source)") + " |",
          "| Fit with holdings | " + ("paper book in the packet" if held else "**unknown**: holdings not supplied") + " |",
          "| Actionable | **no** |", "",
          "A high fundamental rank is a reason to research a company, not to buy it.", ""]
    md_agents, _ = AR.render(run, bundle, state=st, appendix=False, level=2)
    L += md_agents.splitlines() + [""]
    L += ["## Forecasts (deterministic, pre-registered, no skill claimed)", ""]
    for f in forecasts:
        p = f["proposal"]
        lab = st.ref("tool", f"forecast:{p['key']}", f"{p['rule']} forecast; registry record {f.get('record_id') or 'not registered'}; "
                     f"baseline {p['baseline']}; method {p['method_detail']}")
        if p["scoring_method"] == "brier":
            val = f"probability {p['probability']:.3f} {lab} vs baseline {p['baseline_forecast']['probability']:.3f} {lab}"
        else:
            lo, hi = p["price_interval"]
            blo, bhi = p["baseline_forecast"]["price_interval"]
            val = (f"interval {lo:.4f} {lab} to {hi:.4f} {lab} USD per EUR vs baseline {blo:.4f} {lab} to {bhi:.4f} {lab}")
        L.append(f"- `{p['key']}` (`{p['rule']}`): {p['question']} Forecast: {val}. Evaluation date `{p['evaluation_date']}`; "
                 f"scoring `{p['scoring_method']}`; outcome source `{p['outcome_source_id']}`. **{'registered' if f.get('record_id') else f['status']}**"
                 + (f" as `{f['record_id']}`." if f.get("record_id") else f": {f.get('reason')}."))
    L += ["- These exist to exercise the learning loop on outcomes that official sources measure reliably. They are not market views.", "",
          f"- Day packet: `debate/{as_of}/00_pacote.json` (calendar, IEX series, Treasury `T:rates:ust`, ECB `T:fx:ecb:eurusd`). "
          "A later resume of this date rewrites that file from the pinned inputs.", ""]
    L += ["## Learning loop status", ""]
    if evaluation:
        for a in evaluation:
            L.append(f"- `{a['forecast']}`: state `{a['state']}`, action `{a['action']}`"
                     + (f", outcome `{a.get('outcome_status')}`" if a.get("outcome_status") else "")
                     + (f", evaluation `{a['evaluation']}`" if a.get("evaluation") else "")
                     + (f" (`{a['reason']}`)" if a.get("reason") else ""))
    else:
        L.append("- No forecast/2 records in the registry yet.")
    L += ["- No forecast has matured yet unless listed as evaluated above; there is no track record and no claim of learning or skill.", ""]
    L += ["## Appendix A: references", ""] + [f"- {k} `{v['id']}`: {v['description']}" for k, v in st.refs.items()]
    L += ["", "## Appendix B: claim types", ""] + [f"- `{k}`: {v}" for k, v in CLAIM_TYPES.items()]
    return "\n".join(L) + "\n", st.refs


def AR_name(n):
    from ..agents.tools import _digit_free
    return _digit_free(n).replace("|", "/")
