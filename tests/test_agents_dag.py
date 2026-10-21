"""DAG / parallel orchestration, citable forecast gate, and point-in-time memory in packets."""
import copy
import unittest
from datetime import datetime, timezone
from pathlib import Path

from agent.agents import orchestrator as O, specs as SP
from agent.agents.evidence import build_packet
from agent.agents.providers import HostSessionProvider
from agent.learning.log import LearningLog
from agent.learning.memory import as_evidence, recall, remember
from tests.agent_helpers import PROPOSAL, ScriptedProvider, good_outputs
from tests.helpers import TempBase, build_fixture_bundle
from tests.test_agents import CUT, Q

DEPS = {"fundamental_analyst": [], "risk_manager": [], "red_team": ["fundamental_analyst"],
        "forecast_auditor": ["risk_manager"], "coordinator": ["fundamental_analyst", "red_team", "risk_manager", "forecast_auditor"]}


class Capture(ScriptedProvider):
    def complete(self, req):
        self.priors = getattr(self, "priors", {})
        self.priors[req["role"]] = [p["role"] for p in req["packet"]["prior_outputs"]]
        return super().complete(req)


class Dag(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TempBase()
        cls.d = Path(cls.tmp.__enter__())
        cls.bundle = build_fixture_bundle(cls.d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.__exit__(None, None, None)

    def test_layers_and_cycles(self):
        self.assertEqual(O.layers(SP.ORDER, DEPS), [["fundamental_analyst", "risk_manager"], ["red_team", "forecast_auditor"], ["coordinator"]])
        with self.assertRaises(ValueError):
            O.layers(["a", "b"], {"a": ["b"], "b": ["a"]})
        with self.assertRaises(ValueError):
            O.layers(["a"], {"a": ["zzz"]})

    def test_parallel_equals_sequential_and_independence(self):
        p1, p2 = Capture(good_outputs()), Capture(good_outputs())
        r_par = O.run(self.bundle, Q, CUT, p1, forecast_proposal=PROPOSAL, deps=DEPS, parallel=True)
        r_seq = O.run(self.bundle, Q, CUT, p2, forecast_proposal=PROPOSAL, deps=DEPS, parallel=False)
        strip = lambda r: [{k: v for k, v in o.items() if k != "provenance"} for o in r["outputs"]]
        self.assertEqual(strip(r_par), strip(r_seq))
        self.assertEqual(r_par["status"], "complete")
        self.assertEqual(p1.priors["risk_manager"], [])                 # independent: sees no other agent
        self.assertEqual(p1.priors["red_team"], ["fundamental_analyst"])
        self.assertEqual(p1.priors["forecast_auditor"], ["risk_manager"])
        self.assertEqual(r_par["dag"]["layers"][0], ["fundamental_analyst", "risk_manager"])

    def test_host_session_queues_a_whole_layer(self):
        q = self.d / "queue"
        r = O.run(self.bundle, Q, CUT, HostSessionProvider(q), forecast_proposal=PROPOSAL, deps=DEPS)
        self.assertEqual(r["status"], "awaiting_host_response")
        self.assertEqual(len(r["pending_request_ids"]), 2)
        self.assertEqual(len(list((q / "requests").glob("*.json"))), 2)

    def test_gate_is_citable_by_auditor(self):
        outs = good_outputs()
        outs["forecast_auditor"]["claims"] = [{"claim_id": "AUD-1", "claim_type": "observed_fact",
                                               "statement": "The deterministic gate abstained because the outcome source is not validated.",
                                               "value_refs": [], "source_refs": ["E:gate:forecast"], "derived_from": [], "confidence": "high"}]
        r = O.run(self.bundle, Q, CUT, ScriptedProvider(outs), forecast_proposal=PROPOSAL)
        aud = [o for o in r["outputs"] if o["role"] == "forecast_auditor"][0]
        self.assertEqual(aud["status"], "ok")
        self.assertEqual(aud["claims"][0]["source_refs"], ["E:gate:forecast"])
        # a role without the forecast_gate evidence kind cannot cite it
        pkt = build_packet(self.bundle, SP.load("fundamental_analyst"), Q, CUT, extra_evidence=[O.gate_evidence({"decision": "abstain"})])
        self.assertNotIn("E:gate:forecast", [e["evidence_id"] for e in pkt["evidence"]])

    def test_memory_is_point_in_time_in_packets(self):
        log = LearningLog(self.d / "mem.jsonl", clock=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc))
        remember(log, "TST", "past_abstention", "earlier forecast abstained: outcome source unvalidated", ["FCA:TST:v1"],
                 available_at="2025-01-01T00:00:00+00:00")
        remember(log, "TST", "past_evaluation", "evaluation recorded after the cutoff", ["EVAL:x"],
                 available_at="2099-01-01T00:00:00+00:00")
        got = recall(log, CUT, "TST")
        self.assertEqual([m["memory_id"] for m in got], ["MEM-00001"])
        future = as_evidence(log.entries("memory"))                       # bypass recall on purpose
        pkt = build_packet(self.bundle, SP.load("forecast_auditor"), Q, CUT, extra_evidence=future)
        ids = [e["evidence_id"] for e in pkt["evidence"]]
        self.assertIn("E:memory:MEM-00001", ids)
        self.assertNotIn("E:memory:MEM-00002", ids)
        self.assertIn({"id": "E:memory:MEM-00002", "reason": "point_in_time", "available_at": "2099-01-01T00:00:00+00:00"},
                      pkt["excluded"])
        self.assertIn("PAST RECORD", pkt["evidence"][ids.index("E:memory:MEM-00001")]["content"]["label"])


if __name__ == "__main__":
    unittest.main()
