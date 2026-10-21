"""Claim types and the shared claim / agent-output JSON schema.

Each claim: claim_id (unique within the run, prefixed by role), claim_type,
statement (prose WITHOUT digits; quantities only via value_refs), value_refs
(tool output ids), source_refs (evidence ids), derived_from (other claim ids),
contradicts (claim ids from earlier agents), confidence."""

CLAIM_TYPES = {
    "observed_fact": "Directly reported by a primary source (e.g. a 10-K fact). Needs source_refs to fact/observation evidence.",
    "source_reported_estimate": "An estimate published by a source (e.g. management guidance). Needs source_refs.",
    "model_derived_estimate": "Output of a deterministic model run by our tools (e.g. DCF). Needs value_refs to tool outputs.",
    "assumption": "A chosen input, not a fact (e.g. equity risk premium). Needs source_refs to an assumption evidence item.",
    "interpretation": "Analyst reasoning over evidence. Needs source_refs or derived_from; never presented as fact.",
    "recommendation": "Research-process recommendation only (Coordinator). Never a trade instruction; the owner decides.",
    "unknown": "Explicitly not known / not determinable from the evidence. Needs unknown_reason.",
}
CONFIDENCE = ["low", "medium", "high"]
ABSTENTION_REASONS = ["provider_unavailable", "provider_timeout", "insufficient_evidence", "required_evidence_missing",
                      "licence_excluded_evidence", "out_of_scope", "invalid_output_after_retry"]

CLAIM_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["claim_id", "claim_type", "statement", "value_refs", "source_refs", "derived_from", "confidence"],
    "properties": {
        "claim_id": {"type": "string", "minLength": 3},
        "claim_type": {"enum": list(CLAIM_TYPES)},
        "statement": {"type": "string", "minLength": 10},
        "value_refs": {"type": "array", "items": {"type": "string"}},
        "source_refs": {"type": "array", "items": {"type": "string"}},
        "derived_from": {"type": "array", "items": {"type": "string"}},
        "contradicts": {"type": "array", "items": {"type": "string"}},
        "confidence": {"enum": CONFIDENCE},
        "unknown_reason": {"type": "string"},
    },
}

OUTPUT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["role", "spec_version", "status", "claims"],
    "properties": {
        "role": {"type": "string"},
        "spec_version": {"type": "string"},
        "status": {"enum": ["ok", "abstain"]},
        "abstention_reason": {"enum": ABSTENTION_REASONS},
        "abstention_detail": {"type": "string"},
        "claims": {"type": "array", "items": CLAIM_SCHEMA},
        "conflicts_surfaced": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["claim_a", "claim_b", "resolution"],
            "properties": {"claim_a": {"type": "string"}, "claim_b": {"type": "string"},
                           "resolution": {"enum": ["unresolved", "a_supported", "b_supported", "both_partially"]},
                           "note": {"type": "string"}}}},
        "forecast_decision": {"type": "object"},
    },
}
