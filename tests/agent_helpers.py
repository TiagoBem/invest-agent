"""Scripted provider for agent tests: deterministic, packet-aware responses."""
import json

from agent.agents import specs as SP
from agent.agents.providers import LLMProvider, ProviderTimeout

V = lambda role: SP.load(role)["spec_version"]

PROPOSAL = {"question": "Will TST total return over twelve months exceed the benchmark?",
            "outcome_definition": "TST total return minus benchmark total return over the horizon, from a validated price source",
            "horizon": "12m", "evaluation_date": "2026-06-01", "baseline": "zero excess return (random walk)",
            "benchmark": "broad US equity index total return", "scoring_method": "directional_accuracy",
            "outcome_source_id": "yahoo_chart"}


def good_outputs(pkt_by_role=None):
    return {
        "fundamental_analyst": {"role": "fundamental_analyst", "spec_version": V("fundamental_analyst"), "status": "ok", "claims": [
            {"claim_id": "FAN-1", "claim_type": "observed_fact", "statement": "Revenue for the latest fiscal year as reported in the 10-K.",
             "value_refs": ["T:fundamentals:revenue:2024-12-31"], "source_refs": ["E:filing:latest_10k"], "derived_from": [], "confidence": "high"},
            {"claim_id": "FAN-2", "claim_type": "interpretation", "statement": "Revenue has grown steadily, which suggests durable demand.",
             "value_refs": ["T:fundamentals:revenue_cagr_3y:2024-12-31"], "source_refs": [], "derived_from": ["FAN-1"], "confidence": "medium"}]},
        "red_team": {"role": "red_team", "spec_version": V("red_team"), "status": "ok", "claims": [
            {"claim_id": "RED-1", "claim_type": "interpretation", "statement": "Steady growth over a short window is weak evidence of durability; the five-year history is unavailable.",
             "value_refs": [], "source_refs": ["E:missing:facts"], "derived_from": [], "contradicts": ["FAN-2"], "confidence": "medium"}]},
        "risk_manager": {"role": "risk_manager", "spec_version": V("risk_manager"), "status": "ok", "claims": [
            {"claim_id": "RSK-1", "claim_type": "model_derived_estimate", "statement": "Base-case value per share moves materially with the discount rate.",
             "value_refs": ["T:dcf_sensitivity:base:minus1pp", "T:dcf:base:per_share", "T:dcf_sensitivity:base:plus1pp"],
             "source_refs": [], "derived_from": [], "confidence": "high"}]},
        "forecast_auditor": {"role": "forecast_auditor", "spec_version": V("forecast_auditor"), "status": "ok", "claims": [
            {"claim_id": "AUD-1", "claim_type": "interpretation", "statement": "The outcome cannot be measured from a validated price source, so no forecast should be registered.",
             "value_refs": [], "source_refs": [], "derived_from": ["RSK-1"], "confidence": "high"}],
            "forecast_decision": {"decision": "abstain", "reasons": ["outcome source unvalidated"]}},
        "coordinator": {"role": "coordinator", "spec_version": V("coordinator"), "status": "ok", "claims": [
            {"claim_id": "COO-1", "claim_type": "recommendation", "statement": "Treat the growth durability question as open; obtain a longer history before drawing conclusions.",
             "value_refs": [], "source_refs": [], "derived_from": ["FAN-2", "RED-1"], "confidence": "medium"}],
            "conflicts_surfaced": [{"claim_a": "RED-1", "claim_b": "FAN-2", "resolution": "unresolved"}]},
    }


class ScriptedProvider(LLMProvider):
    name = "scripted-test"

    def __init__(self, outputs: dict, raw: dict | None = None, timeout_roles=(), as_string=False):
        self.outputs, self.raw, self.timeout_roles, self.as_string = outputs, raw or {}, set(timeout_roles), as_string
        self.calls = []

    def complete(self, req):
        self.calls.append((req["role"], req["attempt"], req.get("previous_errors")))
        if req["role"] in self.timeout_roles:
            raise ProviderTimeout("simulated timeout")
        if req["role"] in self.raw:
            r = self.raw[req["role"]]
            return {"output": r(req["attempt"]) if callable(r) else r, "provenance": {"provider": self.name, "model": "none"}}
        o = self.outputs[req["role"]]
        return {"output": json.dumps(o) if self.as_string else o, "provenance": {"provider": self.name, "model": "none"}}
