"""Multi-agent orchestration over a role DAG (default: the original sequential order), with recorded dependencies;
independent roles in one layer run in parallel threads.

Order: fundamental_analyst -> red_team -> risk_manager -> forecast_auditor -> coordinator.
Each agent sees a fresh point-in-time, licence-filtered packet plus the ACCEPTED
outputs of earlier agents. Outcomes per agent: ok | abstain (with reason) |
pending (host-session request written; resume by re-running with the same inputs,
which reproduces identical request ids)."""
import json
from pathlib import Path

from ..common.hashchain import canonical_json, sha256_hex
from ..common.timeutil import iso_lisbon, iso_utc, now_utc
from ..core import contracts as C
from . import specs as SP
from .claims import OUTPUT_SCHEMA
from .evidence import assert_point_in_time, build_packet
from .providers import ProviderError, ProviderPending, request_id
from .tools import ToolRegistry
from .validate import validate_output

FORECAST_FIELDS = ["question", "outcome_definition", "horizon", "evaluation_date", "baseline", "benchmark", "scoring_method",
                   "outcome_source_id"]


def forecast_gate(proposal: dict | None, bundle: dict) -> dict:
    """Deterministic: register only if every field is defined AND the outcome can be measured from a
    validated, storable source. Returns {decision, checks, reasons}."""
    checks, reasons = {}, []
    if not proposal:
        return {"decision": "abstain", "checks": {}, "reasons": ["no forecast proposed"]}
    for f in FORECAST_FIELDS:
        checks[f"{f}_defined"] = bool(proposal.get(f))
        if not proposal.get(f):
            reasons.append(f"{f} not defined")
    src = proposal.get("outcome_source_id")
    if src:
        validated = C.outcome_source_ok(src)
        checks["outcome_source_validated"] = validated
        if not validated:
            reasons.append(f"outcome source {src} is not validated / not licence-cleared for storage: the outcome could not be "
                           "measured reliably on the evaluation date")
    if proposal.get("scoring_method") in ("brier", "log_loss") and proposal.get("probability") is None:
        checks["probability_defined"] = False
        reasons.append("probability-scored forecast without a probability")
    return {"decision": "register" if not reasons else "abstain", "checks": checks, "reasons": reasons}


def _summary(o):
    return {k: o.get(k) for k in ("role", "status", "abstention_reason", "abstention_detail", "claims", "conflicts_surfaced",
                                  "forecast_decision", "produced_for_cutoff")}


def forecast_gates(proposal, bundle: dict) -> dict:
    """One proposal (dict/None) -> forecast_gate. A list of proposals (each with a unique 'key') -> per-item gates."""
    if not isinstance(proposal, list):
        return forecast_gate(proposal, bundle)
    keys = [p.get("key") for p in proposal]
    if None in keys or len(set(keys)) != len(keys):
        raise ValueError("each forecast proposal in a list needs a unique 'key'")
    items = [{"key": p["key"], **forecast_gate(p, bundle)} for p in proposal]
    return {"decision": "per_proposal", "items": items, "checks": {},
            "reasons": [f"{i['key']}: {i['decision']}" + (f" ({'; '.join(i['reasons'])})" if i["reasons"] else "") for i in items]}


PROPOSAL_DATA_KEYS = ("reference", "probability", "price_interval", "baseline_forecast", "method_detail", "outcome_spec",
                      "quantiles", "ensemble", "normal")
PROPOSAL_DEF_KEYS = ("key", "rule", "question", "outcome_definition", "horizon", "evaluation_date", "baseline", "benchmark",
                     "scoring_method", "outcome_source_id")


def ai_safe_proposal(p, overrides: dict | None = None, at: str | None = None):
    """Licence gate for the proposal attached to the auditor packet: data-derived fields from a source whose AI use is
    not cleared are withheld (definition fields stay, so the auditor can still review the design)."""
    if isinstance(p, list):
        return [ai_safe_proposal(x, overrides, at) for x in p]
    if not p or not any(k in p for k in PROPOSAL_DATA_KEYS):
        return p
    src = p.get("outcome_source_id")
    try:
        C.require(src, "ai_use", (overrides or {}).get(src), at=at)
        return p
    except C.LicenceError:
        keep = {k: p[k] for k in PROPOSAL_DEF_KEYS if k in p}
        keep["redacted"] = f"data-derived values withheld from agents: AI use of {src} is not cleared"
        return keep


def gate_evidence(gate: dict) -> dict:
    """The deterministic forecast gate as a citable evidence item (system-generated, so source 'internal')."""
    return {"evidence_id": "E:gate:forecast", "kind": "forecast_gate", "sources": ["internal"], "available_at": None,
            "content": gate}


def layers(roles: list, deps: dict) -> list[list]:
    """Topological layers; roles in one layer are independent of each other and may run in parallel."""
    unknown = {d for r in roles for d in deps.get(r, [])} - set(roles)
    if unknown:
        raise ValueError(f"dependencies on unknown roles {unknown}")
    done, out = set(), []
    while len(done) < len(roles):
        layer = [r for r in roles if r not in done and set(deps.get(r, [])) <= done]
        if not layer:
            raise ValueError("dependency cycle")
        out.append(layer)
        done |= set(layer)
    return out


def _closure(role, deps):
    seen, stack = set(), list(deps.get(role, []))
    while stack:
        d = stack.pop()
        if d not in seen:
            seen.add(d)
            stack += deps.get(d, [])
    return seen


def run(bundle: dict, question: str, cutoff: str, provider, run_dir: Path | None = None,
        forecast_proposal: dict | None = None, ai_use_overrides: dict | None = None, max_retries: int = 1,
        roles: list | None = None, deps: dict | None = None, extra_evidence: list | None = None, parallel: bool = True) -> dict:
    """roles/deps: a DAG. Default = the five research roles, each depending on all earlier ones (sequential).
    A role sees only the accepted outputs of its (transitive) dependencies, so independent roles stay independent."""
    roles = list(roles or SP.ORDER)
    deps = deps if deps is not None else {r: roles[:i] for i, r in enumerate(roles)}
    gate = forecast_gates(forecast_proposal, bundle)
    extra = list(extra_evidence or []) + [gate_evidence(gate)]
    by_role, steps_by_role, pending = {}, {}, []
    plan = layers(roles, deps)
    for layer in plan:
        def job(role):
            prior = [_summary(by_role[r]) for r in roles if r in _closure(role, deps) and r in by_role]
            return _run_role(role, bundle, question, cutoff, provider, prior, ai_use_overrides, extra, forecast_proposal, gate,
                             max_retries)
        if parallel and len(layer) > 1:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=len(layer)) as ex:
                results = list(ex.map(job, layer))
        else:
            results = [job(r) for r in layer]
        for role, (out, step, rid) in zip(layer, results):
            steps_by_role[role] = step
            if rid:
                pending.append(rid)
            else:
                by_role[role] = out
        if pending:
            break
    accepted = [by_role[r] for r in roles if r in by_role]
    steps = [steps_by_role[r] for r in roles if r in steps_by_role]
    status = "awaiting_host_response" if pending else "complete"
    res = _finish(bundle, question, cutoff, provider, accepted, steps, gate, status, run_dir, pending[0] if pending else None,
                  extra={"pending_request_ids": pending, "dag": {"roles": roles, "deps": deps, "layers": plan,
                                                                 "parallel": parallel}})
    return res


def _run_role(role, bundle, question, cutoff, provider, prior, ai_use_overrides, extra, forecast_proposal, gate, max_retries):
    spec = SP.load(role)
    pkt = build_packet(bundle, spec, question, cutoff, prior, ai_use_overrides, extra)
    if role == "forecast_auditor":
        pkt["forecast_proposal"] = ai_safe_proposal(forecast_proposal, ai_use_overrides, cutoff)
        pkt["forecast_gate"] = gate
        pkt["packet_sha256"] = sha256_hex(canonical_json({k: v for k, v in pkt.items() if k != "packet_sha256"}))
    assert_point_in_time(pkt)
    step = {"role": role, "spec_version": spec["spec_version"], "prompt_version": spec["prompt_version"],
            "packet_sha256": pkt["packet_sha256"], "excluded": pkt["excluded"], "attempts": []}
    out = None
    if pkt["missing_required_evidence"]:
        out = {"role": role, "spec_version": spec["spec_version"], "status": "abstain", "claims": [],
               "abstention_reason": "required_evidence_missing",
               "abstention_detail": f"missing: {pkt['missing_required_evidence']} (system-applied, no LLM call)"}
    else:
        errors = []
        for attempt in range(max_retries + 1):
            req = {"role": role, "spec_version": spec["spec_version"], "prompt_version": spec["prompt_version"],
                   "prompt": spec["prompt"], "packet": pkt, "output_schema": OUTPUT_SCHEMA, "attempt": attempt,
                   "previous_errors": errors}
            rid = request_id(req)
            try:
                resp = provider.complete(req)
            except ProviderPending:
                step["attempts"].append({"request_id": rid, "result": "pending"})
                return None, step, rid
            except ProviderError as e:
                step["attempts"].append({"request_id": rid, "result": "provider_error", "error": str(e)})
                out = {"role": role, "spec_version": spec["spec_version"], "status": "abstain", "claims": [],
                       "abstention_reason": e.reason, "abstention_detail": str(e)}
                break
            cand, errs = validate_output(resp.get("output"), spec, pkt)
            step["attempts"].append({"request_id": rid, "result": "accepted" if cand else "rejected", "errors": errs,
                                     "provenance": resp.get("provenance")})
            if cand:
                out = cand
                out["provenance"] = resp.get("provenance")
                break
            errors = errs
        if out is None:
            out = {"role": role, "spec_version": spec["spec_version"], "status": "abstain", "claims": [],
                   "abstention_reason": "invalid_output_after_retry", "abstention_detail": "; ".join(errors[:5])}
    out["produced_for_cutoff"] = cutoff
    out["packet_sha256"] = pkt["packet_sha256"]
    return out, step, None


def dependency_graph(bundle: dict, outputs: list) -> dict:
    from .context import tools_for
    reg = tools_for(bundle)
    base = {}
    edges = []
    for o in outputs:
        ev = set()
        for c in o.get("claims", []):
            for v in c["value_refs"]:
                t = reg.outputs.get(v)
                ev |= {v} | set(t.inputs if t else []) | {f"source:{s}" for s in (t.sources if t else [])}
            for s in c["source_refs"]:
                ev.add(s)
                t = reg.outputs.get(s)
                if t:
                    ev |= set(t.inputs) | {f"source:{x}" for x in t.sources}
            for d in c["derived_from"]:
                edges.append({"from": d, "to": c["claim_id"], "type": "derived_from"})
            for d in c.get("contradicts", []):
                edges.append({"from": c["claim_id"], "to": d, "type": "contradicts"})
        base[o["role"]] = sorted(ev)
    roles = [o["role"] for o in outputs if base.get(o["role"])]
    overlap = []
    for i, a in enumerate(roles):
        for b in roles[i + 1:]:
            A, B = set(base[a]), set(base[b])
            overlap.append({"a": a, "b": b, "shared": len(A & B), "jaccard": round(len(A & B) / len(A | B), 3) if A | B else None})
    sources = sorted({x for v in base.values() for x in v if x.startswith("source:")})
    return {"evidence_base": base, "edges": edges, "pairwise_overlap": overlap, "distinct_data_sources": sources,
            "independence_note": ("All agents draw on the same packet sources; agreement between agents is NOT independent "
                                  "confirmation. Only differing evidence bases add information.")}


def _finish(bundle, question, cutoff, provider, outputs, steps, gate, status, run_dir, pending_request, extra=None):
    t = now_utc()
    res = {"schema": "research_run/1", "ticker": bundle["ticker"], "as_of": bundle["as_of"], "question": question,
           "information_cutoff": cutoff, "provider": provider.name, "status": status, "pending_request_id": pending_request,
           "outputs": outputs, "steps": steps, "forecast_gate": gate,
           "dependencies": dependency_graph(bundle, outputs) if status == "complete" else None,
           "conflicts": [{"claim": c["claim_id"], "role": o["role"], "contradicts": d}
                         for o in outputs for c in o.get("claims", []) for d in c.get("contradicts", [])],
           "abstentions": [{"role": o["role"], "reason": o.get("abstention_reason"), "detail": o.get("abstention_detail")}
                           for o in outputs if o["status"] == "abstain"],
           "finished_at_utc": iso_utc(t), "finished_at_lisbon": iso_lisbon(t)}
    res.update(extra or {})
    if run_dir:
        Path(run_dir).mkdir(parents=True, exist_ok=True)
        (Path(run_dir) / "run.json").write_text(json.dumps(res, indent=2, sort_keys=True))
    return res
