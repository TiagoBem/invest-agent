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
    L = [f"# Daily intelligence report: {as_of}", "",
         f"- Run `daily-{as_of}`; information cutoff `{cutoff}` (Europe/Lisbon); agents provider `{run['provider']}`; "
         f"health `{health_status}`; manifest `{manifest_rel}`.",
         "- **Not investment advice.** Research aid only; the owner makes every decision. No orders, no trading.", "",
         "## Actionability", "",
         "**No actionable price-based conclusion is possible today.** No validated, licence-cleared market price source is "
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
    L += ["", f"- SEC companyfacts: `{fresh}` of `{len(cf)}` fetched today; `{len(pf)}` from pinned snapshots. "
          f"Universe size {cite('T:dq:universe:size')}; ranked {cite('T:dq:rank:ranked')}; excluded {cite('T:dq:rank:excluded')}; "
          f"fetch failures {cite('T:dq:fetch:failures')}.",
          "- Prices: **missing** (no validated source). News: **missing** (no licence-cleared source). Holdings: **not supplied**.", ""]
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
    L += [""] + [f"- {O[k].label}: {cite(k)}" for k in sp]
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
          "| Validated price | **unknown**: no validated source |", "| Valuation (multiples, DCF vs price) | **not computed** |",
          "| Expected return | **not estimated** |", "| Timing / technical signal | **not available** (technical analyst abstained) |",
          "| News / catalysts | **not available** (no licence-cleared news source) |",
          "| Fit with holdings | **unknown**: holdings not supplied |", "| Actionable | **no** |", "",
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
    L += ["- These exist to exercise the learning loop on outcomes that official sources measure reliably. They are not market views.", ""]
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
