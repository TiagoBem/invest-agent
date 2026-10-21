"""Evidence packets: what an agent is allowed to see.

build_packet() assembles tool outputs (allowed tools for the role) and evidence
items from the analysis bundle, then applies two gates:
  1. Licence: every source an item depends on must permit AI use
     (contracts.require(source, "ai_use")). False -> excluded; None -> excluded
     unless the caller passes an explicit override reason for that source.
  2. Point in time: items whose available_at is after the information cutoff are
     excluded. assert_point_in_time() re-checks a finished packet and raises
     LeakageError (agent.core.pit) if anything later than the cutoff slipped in.
Exclusions are recorded in the packet (never silent)."""
import hashlib
import json
from datetime import datetime

from ..common.hashchain import canonical_json
from ..core import contracts as C
from ..core.pit import LeakageError
from .tools import ToolRegistry, sec_available_at


def _dt(s):
    return datetime.fromisoformat(s)


def evidence_items(bundle: dict) -> list[dict]:
    t = bundle["ticker"]
    co = bundle.get("company") or {}
    items = []
    k = co.get("latest_10k") or {}
    if k:
        items.append({"evidence_id": "E:filing:latest_10k", "kind": "filing_metadata", "sources": ["sec_edgar"],
                      "available_at": sec_available_at(k["filed"]),
                      "content": {"company": co.get("name"), "sic_description": co.get("sicDescription"),
                                  "fiscal_year_end_mmdd": co.get("fiscalYearEnd"), "form": "10-K",
                                  "accession": k.get("accession"), "filed": k.get("filed"), "report_date": k.get("report_date"),
                                  "url": k.get("url")}})
    fy = bundle["fiscal_year_ends"][-1]
    for c in ("revenue", "net_income", "operating_cash_flow", "capex", "sbc"):
        f = bundle["facts"].get(f"F:{t}:{c}:{fy}")
        if f:
            items.append({"evidence_id": f"E:fact:{f['fact_id']}", "kind": "sec_fact", "sources": ["sec_edgar"],
                          "available_at": sec_available_at(f["filed"]),
                          "content": {k_: f[k_] for k_ in ("fact_id", "label", "tag", "unit", "period_end", "accession", "filed",
                                                            "revised", "original_value", "value")}})
    a = bundle.get("assumptions") or {}
    if a:
        items.append({"evidence_id": f"E:assumption:{a['assumption_set_id']}", "kind": "assumption_set", "sources": ["internal"],
                      "available_at": None,
                      "content": {"assumption_set_id": a["assumption_set_id"], "status": a.get("status"),
                                  "years_stage1": a.get("years_stage1"), "years_fade": a.get("years_fade"),
                                  "scenarios": {n: {"rationale": s.get("rationale")} for n, s in a.get("scenarios", {}).items()},
                                  "note": "scenario growth/ERP inputs are attached as meta on T:dcf outputs"}})
    for q in bundle.get("quality_checks", []):
        if q["status"] != "pass":
            items.append({"evidence_id": f"E:quality:{q['check_id']}", "kind": "quality_finding", "sources": ["internal", "sec_edgar"],
                          "available_at": None, "content": {k_: q.get(k_) for k_ in ("check_id", "status", "detail", "message") if k_ in q}})
    miss = bundle.get("missing_facts") or []
    items.append({"evidence_id": "E:missing:facts", "kind": "missing_data", "sources": ["internal"], "available_at": None,
                  "content": {"count": len(miss), "examples": miss[:8]}})
    for n in bundle.get("nulls") or []:
        items.append({"evidence_id": f"E:null:{n['item']}", "kind": "missing_data", "sources": ["internal"], "available_at": None,
                      "content": n})
    return items


def build_packet(bundle: dict, role_spec: dict, question: str, cutoff: str, prior_outputs: list | None = None,
                 ai_use_overrides: dict | None = None, extra_evidence: list | None = None) -> dict:
    """extra_evidence: run-level items (e.g. the citable forecast gate E:gate:forecast, PIT-filtered memory E:memory:*);
    they pass the same licence and point-in-time gates as everything else."""
    from .context import evidence_for, tools_for
    ai_use_overrides = ai_use_overrides or {}
    reg = tools_for(bundle)
    cut = _dt(cutoff)
    if cut.tzinfo is None:
        raise ValueError("cutoff must carry a timezone")
    kept_t, kept_e, excluded, decisions = [], [], [], {}

    def gate(item_id, sources, available_at):
        for s in sources:
            if s not in decisions:
                try:
                    decisions[s] = C.require(s, "ai_use", ai_use_overrides.get(s), at=cutoff)
                except C.LicenceError as e:
                    decisions[s] = {"source_id": s, "decision": "refused", "reason": str(e)}
            if decisions[s]["decision"] == "refused":
                excluded.append({"id": item_id, "reason": "licence_ai_use", "source_id": s})
                return False
        if available_at and _dt(available_at) > cut:
            excluded.append({"id": item_id, "reason": "point_in_time", "available_at": available_at})
            return False
        return True

    for o in reg.for_tools(role_spec["allowed_tools"]):
        if gate(o.output_id, o.sources, o.available_at):
            kept_t.append(o.to_dict())
    for e in evidence_for(bundle) + list(extra_evidence or []):
        if e["kind"] in role_spec["evidence_kinds"] and gate(e["evidence_id"], e["sources"], e["available_at"]):
            kept_e.append(e)
    missing_required = [r for r in role_spec.get("required_evidence", [])
                        if not any(x["output_id"].startswith(r) for x in kept_t) and not any(x["evidence_id"].startswith(r) for x in kept_e)]
    pkt = {"schema": "evidence_packet/1", "role": role_spec["role"], "question": question, "ticker": bundle["ticker"],
           "as_of": bundle["as_of"], "information_cutoff": cutoff, "tool_outputs": kept_t, "evidence": kept_e,
           "prior_outputs": prior_outputs or [], "excluded": excluded, "licence_decisions": list(decisions.values()),
           "missing_required_evidence": missing_required}
    pkt["packet_sha256"] = hashlib.sha256(canonical_json(pkt)).hexdigest()
    return pkt


def assert_point_in_time(packet: dict):
    cut = _dt(packet["information_cutoff"])
    for x in packet["tool_outputs"] + packet["evidence"]:
        a = x.get("available_at")
        if a and _dt(a) > cut:
            raise LeakageError(f"{x.get('output_id') or x.get('evidence_id')} available {a} > cutoff {packet['information_cutoff']}")
    for po in packet.get("prior_outputs", []):
        if po.get("produced_for_cutoff") and po["produced_for_cutoff"] != packet["information_cutoff"]:
            raise LeakageError("prior agent output produced for a different cutoff")


def ids_in(packet: dict) -> tuple[set, set]:
    return ({x["output_id"] for x in packet["tool_outputs"]}, {x["evidence_id"] for x in packet["evidence"]})
