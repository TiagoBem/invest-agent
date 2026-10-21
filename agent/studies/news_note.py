"""GDELT -> news_verifier / geopolitical_analyst roles: standalone (NON-daily) end-to-end research note.

Everything here is METADATA, NOT READ CONTENT: titles, links, domains, countries and timestamps as listed by the
GDELT DOC 2.0 ArtList API. No article text is fetched, read or verified. Roles may only make claims about coverage
(what was listed, by whom, when), never about what an article says beyond its listed title.

Layout: <STUDIES_BASE>/data/snapshots (pinned GDELT responses), <STUDIES_BASE>/news/<run_id>/{bundle.json, queue/,
run/, note.md}. The daily routine never reads these paths."""
import json
from datetime import datetime, timezone
from pathlib import Path

from ..adapters import AdapterError, gdelt
from ..snapshots import SnapshotStore
from . import STUDIES_BASE

LABEL = "metadata, not read content"
QUERIES = {
    "ecb_rates": '"European Central Bank" (rates OR inflation)',
    "fed_rates": '"Federal Reserve" (rates OR inflation)',
    "energy_sanctions": "(sanctions OR tariffs) (oil OR gas OR LNG)",
}
TOOL_CATALOG = {"news": f"GDELT ArtList coverage counts per query ({LABEL}): articles listed, distinct domains, "
                        "distinct source countries"}
QUESTION = ("What does licence-cleared news METADATA (GDELT article lists: titles, domains, countries, timestamps; "
            "no article text read) show about coverage of central-bank rates and energy/sanctions themes in the last "
            "24 hours, and what can NOT be concluded from it?")


MAXRECORDS = 75


def _lisbon(ts: str) -> str:
    from zoneinfo import ZoneInfo
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Lisbon")).isoformat(timespec="minutes")


def _clean(t) -> str:
    """Titles are untrusted third-party strings: drop markup, collapse whitespace, cap length, neutralise table pipes."""
    import re
    t = re.sub(r"<[^>]*>?", "", t or "")
    return re.sub(r"\s+", " ", t).replace("|", "/").strip()[:140]


def fetch(base: Path = STUDIES_BASE, queries: dict = QUERIES, timespan: str = "1d", maxrecords: int = MAXRECORDS,
          fetcher=None, gate=None, backoff_s: float = 35.0, sleep=None) -> list[dict]:
    """One request per query, spaced by the GDELT RateGate; a 429 gets ONE retry after `backoff_s` (observed
    2026-10-20: ~10 s spacing still drew 429s, a 30 s pause cleared them). Failures are stored, not hidden."""
    import time as _t
    sleep = sleep or _t.sleep
    st, gate = SnapshotStore(base), gate or gdelt.RateGate()
    kw = {"fetcher": fetcher} if fetcher else {}
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out = []
    for qid, q in queries.items():
        gate.wait()
        key, u = f"gdelt_doc:{qid}:{timespan}:{day}", gdelt.artlist_url(q, timespan, maxrecords)
        e = st.fetch_and_store(key, u, "json", attempts=1, **kw)
        if e.get("http_status") == 429:
            sleep(backoff_s)
            e = st.fetch_and_store(key, u, "json", attempts=1, **kw)
        out.append(e)
    return out


def build_bundle(entries: list[dict], base: Path = STUDIES_BASE, queries: dict = QUERIES) -> dict:
    st = SnapshotStore(base)
    outputs, ev, failed = [], [], []
    for e in entries:
        qid = e["source_key"].split(":")[1]
        rows = None
        if e.get("status") == "ok" and e.get("path"):
            try:
                rows = gdelt.parse_artlist(st.load_bytes(e))
            except AdapterError as ex:
                failed.append({"query_id": qid, "reason": str(ex)[:160]})
        else:
            failed.append({"query_id": qid, "reason": f"fetch {e.get('status')} http {e.get('http_status')}"})
        if rows is None:
            continue
        item = gdelt.to_evidence(qid, queries[qid], rows, e["snapshot_id"], e["retrieved_at_utc"])
        item["kind"] = "news"                        # role specs accept kind 'news'; content label stays explicit
        item["content"]["label"] = f"{LABEL.upper()} — {gdelt.LABEL}"
        ev.append(item)
        cov = item["content"]["coverage"]
        for k, lab in (("articles", "Articles listed"), ("distinct_domains", "Distinct publishing domains"),
                       ("distinct_countries", "Distinct source countries")):
            outputs.append({"output_id": f"T:news:{qid}:{k}", "tool": "news", "label": f"{lab} for query {qid} ({LABEL})",
                            "value": cov[k], "unit": "count", "inputs": [e["snapshot_id"]], "sources": ["gdelt"],
                            "available_at": e["retrieved_at_utc"], "null_reason": None, "meta": {"query": queries[qid]}})
    ev.append({"evidence_id": "E:missing:article_text", "kind": "missing_data", "sources": ["internal"], "available_at": None,
               "content": {"missing": "article text", "explanation": "No article was fetched or read; only GDELT list "
                           "metadata. Corroboration of content, primary-source checks and sentiment are not possible."}})
    if failed:
        ev.append({"evidence_id": "E:missing:gdelt_queries", "kind": "missing_data", "sources": ["internal"],
                   "available_at": None, "content": {"failed_queries": failed}})
    cut = max((e["retrieved_at_utc"] for e in entries), default=None)
    return {"kind": "precomputed", "ticker": "NEWS-METADATA", "as_of": (cut or "")[:10], "tool_catalog": TOOL_CATALOG,
            "tool_outputs": outputs, "evidence": ev, "information_cutoff": cut, "label": LABEL}


def run(bundle: dict, run_root: Path, provider, cutoff: str | None = None) -> dict:
    from ..agents import orchestrator
    cutoff = cutoff or bundle["information_cutoff"]
    roles = ["news_verifier", "geopolitical_analyst"]
    return orchestrator.run(bundle, QUESTION, cutoff, provider, run_dir=Path(run_root) / "run", roles=roles,
                            deps={"news_verifier": [], "geopolitical_analyst": ["news_verifier"]}, parallel=False)


def render(res: dict, bundle: dict) -> str:
    L = [f"# News & geopolitical coverage note — {LABEL.upper()} ({bundle['as_of']})", "",
         "Standalone study run (not part of the daily routine). Source: GDELT DOC 2.0 ArtList, pinned snapshots in "
         "`studies/data/snapshots`. **Every item below is metadata, not read content**: titles/links/domains/countries "
         "as listed by GDELT; no article text was fetched, read or verified. Nothing here is a recommendation.", "",
         f"Information cutoff: {_lisbon(bundle['information_cutoff'])} (Lisbon) = {bundle['information_cutoff']} (UTC). "
         f"Run status: {res.get('status')}. Article counts are capped by the request size (maxrecords = {MAXRECORDS}): "
         "a count equal to the cap means 'at least', not a total.", "",
         "## Coverage counts (deterministic)", "", "| output | value |", "|---|---|"]
    for o in bundle["tool_outputs"]:
        L.append(f"| {o['label']} | {o['value']} |")
    for e in bundle["evidence"]:
        if e["kind"] == "news":
            c = e["content"]["coverage"]
            L += ["", f"### {e['evidence_id']} — query `{e['content']['query']}`",
                  f"First/last listed: {c['first_seen']} / {c['last_seen']}. Top domains: "
                  + ", ".join(f"{d} ({n})" for d, n in c["top_domains"]) + ". Top countries: "
                  + ", ".join(f"{d} ({n})" for d, n in c["top_countries"]) + ".",
                  "", "Listed titles (first 5, verbatim from GDELT metadata, not read):"]
            for it in e["content"]["items"][:5]:
                L.append(f"- {it['seendate'][:16]}Z · {it['domain']} · {_clean(it['title'])}")
    L += ["", "## Role outputs (validated; numbers only via tool-output references)", ""]
    for o in res.get("outputs", res.get("accepted", [])) or []:
        L.append(f"### {o.get('role')} — {o.get('status')}")
        for c in o.get("claims", []):
            L.append(f"- **{c['claim_id']}** ({c['claim_type']}, {c.get('confidence')}): {c['statement']} "
                     f"[refs: {', '.join(c.get('value_refs', []) + c.get('source_refs', []))}]")
        if o.get("abstention"):
            L.append(f"- abstained: {o['abstention']}")
        L.append("")
    L += ["## What cannot be concluded", "",
          "- Nothing about what the articles say beyond their listed titles; no sentiment, no event verification.",
          "- Coverage volume is not importance, and GDELT's crawl coverage is uneven by language and country.",
          "- No link from this metadata to prices, rates or forecasts has been tested."]
    return "\n".join(L) + "\n"


def latest_entries(day: str, base: Path = STUDIES_BASE, queries: dict = QUERIES, timespan: str = "1d") -> list[dict]:
    """Latest OK snapshot per query for `day`; falls back to the latest failed record so the gap is reported."""
    st = SnapshotStore(base)
    out = []
    for qid in queries:
        key = f"gdelt_doc:{qid}:{timespan}:{day}"
        e = st.latest_ok(key) or next((x for x in reversed(st.entries()) if x.get("source_key") == key), None)
        if e:
            out.append(e)
    return out


def answer(queue_dir: Path, request_id: str, raw: str, by: str) -> list[str]:
    """Validate a host answer against the queued packet; write the response only if valid (same format as the daily
    host_answer tool, which is not used here so the daily tool stays untouched)."""
    from ..agents import specs as SP
    from ..agents.validate import validate_output
    from ..common.timeutil import iso_lisbon, now_utc
    q = Path(queue_dir)
    r = json.loads((q / "requests" / f"{request_id}.json").read_text())
    out, errs = validate_output(raw, SP.load(r["role"]), r["packet"])
    if errs:
        return errs
    (q / "responses").mkdir(parents=True, exist_ok=True)
    (q / "responses" / f"{request_id}.json").write_text(json.dumps({"output": out, "provenance": {
        "provider": "grok-bot-host-session", "model": "unreported", "produced_by": by,
        "answered_from": "queued evidence packet only", "produced_at_lisbon": iso_lisbon(now_utc()),
        "request_id": request_id}}, indent=2, sort_keys=True))
    return []
