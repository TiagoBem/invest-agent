"""Stage 2: deterministic research context (bundle kind "precomputed") from pinned, licence-cleared inputs only.

Tools with NO validated source (market_price, news, portfolio) are present in the catalog with no outputs, and
explicit E:missing:* evidence says why; roles that require them abstain without an LLM call."""
import json

from ..adapters import ecb_fx as ECB, treasury as TSY
from ..analytics import macro as MAC, screen as S
from ..core import contracts as C
from ..snapshots import SnapshotStore

TOOL_CATALOG = {
    "rates": "US Treasury daily par yield curve: levels, spreads, changes (us_treasury, public domain)",
    "fx": "ECB euro reference rates: levels and changes (ecb_eurofxref)",
    "screen": "SEC XBRL fundamental screen metrics per company (sec_edgar)",
    "rank": "Fundamental ranking R/1 over the screen (derived)",
    "market_price": "Validated market prices: NO validated, licence-cleared source configured (no outputs)",
    "news": "Licence-cleared news/events: NO source configured (no outputs)",
    "portfolio": "Owner holdings: none supplied (no outputs)",
    "data_quality": "Run coverage and data-quality counts (internal)",
}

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
    dq = [
        _out("T:dq:universe:size", "data_quality", "Companies in the screening universe", len(inputs["universe"]), "count", [], ["internal"], None),
        _out("T:dq:rank:ranked", "data_quality", "Companies ranked (enough screen metrics)", len(ranking["ranked"]), "count", [], ["internal"], None),
        _out("T:dq:rank:excluded", "data_quality", "Companies excluded from the ranking", len(ranking["excluded"]), "count", [], ["internal"], None),
        _out("T:dq:fetch:failures", "data_quality", "Input fetch failures in this run", len(inputs["fetch_failures"]), "count", [], ["internal"], None),
    ]
    ev = list(s_ev)
    for k, txt in MISSING.items():
        ev.append({"evidence_id": f"E:missing:{k}", "kind": "missing_data", "sources": ["internal"], "available_at": None,
                   "content": {"missing": k, "explanation": txt}})
    for sid in ("us_treasury", "ecb_eurofxref", "sec_edgar", "yahoo_chart", "fred", "stooq"):
        c = C.view(sid, inputs["information_cutoff"])
        ev.append({"evidence_id": f"E:source_status:{sid}", "kind": "source_status", "sources": ["internal"], "available_at": None,
                   "content": {"source_id": sid, "name": c.name, "validated_outcome_source": C.outcome_source_ok(sid),
                               "storage": c.allowed_storage, "ai_use": c.allowed_ai_use, "terms_status": c.terms_status,
                               "notes": c.notes}})
    ev.append({"evidence_id": "E:missing:nulls", "kind": "missing_data", "sources": ["internal"], "available_at": None,
               "content": {"rates_fx_nulls": r_null + f_null}})
    bundle = {"kind": "precomputed", "ticker": "DAILY", "as_of": as_of, "tool_catalog": TOOL_CATALOG,
              "tool_outputs": r_out + f_out + s_out + dq, "evidence": ev}
    aux = {"rates_obs": rates_obs, "fx_obs": fx_obs, "companies": companies, "ranking": ranking, "nulls": r_null + f_null}
    return bundle, aux
