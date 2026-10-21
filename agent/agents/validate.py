"""Validation of agent outputs. Rejects: non-JSON, schema violations, wrong role/
spec version, digits in statements (numbers must come from tool outputs), value
refs not in the packet or pointing at null outputs, missing or unknown
citations, claim-type evidence rules, prohibited trade language, references to
non-existent prior claims, a Coordinator that does not surface every recorded
conflict, and a Forecast Auditor looser than the deterministic gate."""
import json
import re

from ..citations import strip_exempt
from . import schema as SC
from .claims import OUTPUT_SCHEMA
from .evidence import ids_in

PROHIBITED_RE = re.compile(r"\b(buy|sell|short[- ]sell\w*|go (?:long|short)|price target|target price|guarantee[ds]?)\b", re.I)


def parse(raw) -> tuple[dict | None, list[str]]:
    if isinstance(raw, dict):
        return raw, []
    try:
        d = json.loads(raw)
    except (TypeError, ValueError) as e:
        return None, [f"malformed JSON: {e}"]
    if not isinstance(d, dict):
        return None, ["top-level JSON must be an object"]
    return d, []


# Prefixes of items that are primary-source observations (or the system's own deterministic gate record).
OBSERVED_PREFIXES = ("E:fact:", "E:filing:", "T:fundamentals:", "T:balance_sheet:", "T:rates:obs:", "T:fx:obs:", "T:sec:obs:", "E:gate:")


def validate_output(raw, spec: dict, packet: dict) -> tuple[dict | None, list[str]]:
    out, errs = parse(raw)
    if errs:
        return None, errs
    errs = SC.validate(out, OUTPUT_SCHEMA)
    if errs:
        return None, errs
    if out["role"] != spec["role"] or out["spec_version"] != spec["spec_version"]:
        errs.append("role/spec_version mismatch")
    tool_ids, ev_ids = ids_in(packet)
    tools = {t["output_id"]: t for t in packet["tool_outputs"]}
    prior = {c["claim_id"]: (po["role"], c) for po in packet.get("prior_outputs", []) for c in po.get("claims", [])}
    excluded = {x["id"] for x in packet.get("excluded", [])}
    if out["status"] == "abstain":
        if not out.get("abstention_reason"):
            errs.append("abstain without abstention_reason")
        if out["claims"]:
            errs.append("abstaining output must not contain claims")
        return (None, errs) if errs else (out, [])
    if not out["claims"]:
        errs.append("status ok requires at least one claim")
    seen = set()
    for c in out["claims"]:
        cid = c["claim_id"]
        if not cid.startswith(spec["claim_id_prefix"] + "-"):
            errs.append(f"{cid}: id must start with {spec['claim_id_prefix']}-")
        if cid in seen or cid in prior:
            errs.append(f"{cid}: duplicate claim id")
        seen.add(cid)
        if re.search(r"\d", strip_exempt(c["statement"])):
            errs.append(f"{cid}: statement contains digits; quantities must be value_refs")
        if PROHIBITED_RE.search(c["statement"]):
            errs.append(f"{cid}: prohibited language (trade instruction / guarantee)")
        for v in c["value_refs"]:
            if v in excluded:
                errs.append(f"{cid}: value_ref {v} was excluded from the packet")
            elif v not in tool_ids:
                errs.append(f"{cid}: value_ref {v} not a tool output in the packet (number not traceable)")
            elif tools[v]["value"] is None and c["claim_type"] != "unknown":
                errs.append(f"{cid}: value_ref {v} is null ({tools[v]['null_reason']}); only an 'unknown' claim may cite it")
        for s in c["source_refs"]:
            if s in excluded:
                errs.append(f"{cid}: source_ref {s} was excluded from the packet")
            elif s not in tool_ids and s not in ev_ids:
                errs.append(f"{cid}: source_ref {s} not in the packet")
        for d in c["derived_from"] + c.get("contradicts", []):
            if d not in prior and d not in seen:
                errs.append(f"{cid}: references unknown claim {d}")
        for d in c.get("contradicts", []):
            if d in seen:
                errs.append(f"{cid}: contradicts its own role's claim {d}")
        ct = c["claim_type"]
        if not (c["value_refs"] or c["source_refs"] or c["derived_from"]) and ct != "unknown":
            errs.append(f"{cid}: no citation (value_refs, source_refs or derived_from required)")
        if ct == "observed_fact" and not any(s.startswith(OBSERVED_PREFIXES) for s in c["source_refs"] + c["value_refs"]):
            errs.append(f"{cid}: observed_fact must cite a filing fact")  # string kept stable: error texts feed request ids (replay)
        if ct == "model_derived_estimate" and not c["value_refs"]:
            errs.append(f"{cid}: model_derived_estimate requires value_refs")
        if ct == "assumption" and not any(s.startswith("E:assumption:") for s in c["source_refs"]):
            errs.append(f"{cid}: assumption must cite an assumption set")
        if ct == "unknown" and not c.get("unknown_reason"):
            errs.append(f"{cid}: unknown requires unknown_reason")
        if ct == "recommendation" and not spec.get("may_recommend", spec["role"] == "coordinator"):
            errs.append(f"{cid}: only the coordinator may make recommendation claims")  # stable text (replay); applies to all may_recommend roles
    if spec.get("must_surface_conflicts", spec["role"] == "coordinator"):
        needed = {(c["claim_id"], d) for _, (_, c) in prior.items() for d in c.get("contradicts", [])}
        got = {(x["claim_a"], x["claim_b"]) for x in out.get("conflicts_surfaced", [])}
        got |= {(b, a) for a, b in got}
        for a, b in sorted(needed - got):
            errs.append(f"conflict {a} vs {b} not surfaced by {spec['role']}")
    if spec["role"] == "forecast_auditor":
        fd = out.get("forecast_decision") or {}
        if fd.get("decision") not in ("register", "abstain"):
            errs.append("forecast_decision.decision must be register|abstain")
        gate = packet.get("forecast_gate", {})
        if gate.get("decision") == "abstain" and fd.get("decision") == "register":
            errs.append("auditor may not override an abstaining deterministic gate")
        if gate.get("items"):
            got = {i.get("key"): i for i in fd.get("items", []) if isinstance(i, dict)}
            for gi in gate["items"]:
                d = got.get(gi["key"])
                if d is None:
                    errs.append(f"forecast_decision.items missing {gi['key']}")
                elif d.get("decision") not in ("register", "abstain"):
                    errs.append(f"forecast_decision for {gi['key']} must be register|abstain")
                elif gi["decision"] == "abstain" and d["decision"] == "register":
                    errs.append(f"auditor may not override the abstaining gate for {gi['key']}")
        if not fd.get("reasons"):
            errs.append("forecast_decision.reasons required")
    return (None, errs) if errs else (out, [])
