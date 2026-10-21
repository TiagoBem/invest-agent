"""M1 agent layer: specs, providers, validation, leakage, abstention, conflicts, report."""
import copy
import json
import unittest
from pathlib import Path

from agent.agents import orchestrator as O, specs as SP
from agent.agents.evidence import assert_point_in_time, build_packet
from agent.agents.providers import (HostSessionProvider, NullProvider, OpenAICompatibleProvider, ProviderDisabled,
                                    ReplayProvider, request_id)
from agent.agents.report import check, render
from agent.agents.schema import validate as sv
from agent.agents.validate import validate_output
from agent.core.pit import LeakageError
from agent.registry import Registry, RegistryError
from tests.agent_helpers import PROPOSAL, ScriptedProvider, good_outputs
from tests.helpers import TempBase, build_fixture_bundle

CUT = "2025-06-01T23:59:59+01:00"
Q = "What do the filings say about TST's economics and valuation?"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TempBase()
        d = cls.tmp.__enter__()
        cls.bundle = build_fixture_bundle(d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.__exit__(None, None, None)

    def pkt(self, role="fundamental_analyst", **kw):
        return build_packet(self.bundle, SP.load(role), Q, CUT, **kw)


class Specs(Base):
    def test_all_specs_complete(self):
        s = SP.load_all()
        self.assertEqual(list(s), SP.ALL)
        self.assertEqual(len({v["claim_id_prefix"] for v in s.values()}), len(s))
        self.assertEqual(len({x["claim_id_prefix"] for x in s.values()}), len(SP.ALL))

    def test_schema_validator(self):
        self.assertEqual(sv({"a": 1}, {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer"}}}), [])
        self.assertTrue(sv({"a": True}, {"type": "object", "properties": {"a": {"type": "integer"}}}))
        self.assertTrue(sv({"b": 1}, {"type": "object", "additionalProperties": False, "properties": {}}))


class Packets(Base):
    def test_licence_gate_excludes_yahoo_by_default(self):
        p = self.pkt("red_team")
        ids = {t["output_id"] for t in p["tool_outputs"]}
        self.assertFalse(any(i.startswith("T:market_price") for i in ids))
        self.assertTrue(any(x["reason"] == "licence_ai_use" and x["source_id"] == "yahoo_chart" for x in p["excluded"]))
        p2 = self.pkt("red_team", ai_use_overrides={"yahoo_chart": "test override"})
        self.assertTrue(any(t["output_id"].startswith("T:market_price") for t in p2["tool_outputs"]))

    def test_fred_never_reaches_an_agent_even_with_override(self):
        b = copy.deepcopy(self.bundle)
        b["valuation"]["inputs"]["risk_free"].update(series="DGS10", source_id=None)
        p = build_packet(b, SP.load("risk_manager"), Q, CUT, ai_use_overrides={"fred": "please"})
        self.assertFalse(any(t["output_id"].startswith("T:risk_free") for t in p["tool_outputs"]))
        self.assertIn("T:risk_free", p["missing_required_evidence"])

    def test_point_in_time_filter_and_leakage_guard(self):
        early = "2025-02-15T12:00:00+00:00"   # 10-K filed 2025-02-15 -> available next midnight NY
        p = build_packet(self.bundle, SP.load("fundamental_analyst"), Q, early)
        self.assertFalse(p["tool_outputs"] and any(t["output_id"].startswith("T:fundamentals:revenue:") for t in p["tool_outputs"]))
        self.assertTrue(any(x["reason"] == "point_in_time" for x in p["excluded"]))
        self.assertIn("T:fundamentals:revenue:", p["missing_required_evidence"])
        good = self.pkt()
        assert_point_in_time(good)
        bad = copy.deepcopy(good)
        bad["tool_outputs"].append({"output_id": "T:future", "available_at": "2030-01-01T00:00:00+00:00"})
        with self.assertRaises(LeakageError):
            assert_point_in_time(bad)


class Validation(Base):
    def setUp(self):
        self.spec = SP.load("fundamental_analyst")
        self.p = self.pkt()
        self.ok = good_outputs()["fundamental_analyst"]

    def bad(self, mutate):
        o = copy.deepcopy(self.ok)
        mutate(o)
        out, errs = validate_output(o, self.spec, self.p)
        self.assertIsNone(out)
        self.assertTrue(errs)
        return errs

    def test_accepts_good(self):
        out, errs = validate_output(json.dumps(self.ok), self.spec, self.p)
        self.assertEqual(errs, [])

    def test_rejections(self):
        self.assertTrue(validate_output("{not json", self.spec, self.p)[1][0].startswith("malformed JSON"))
        self.assertIn("digits", " ".join(self.bad(lambda o: o["claims"][0].update(statement="Revenue was one hundred and 133.1 units."))))
        self.assertIn("not traceable", " ".join(self.bad(lambda o: o["claims"][0].update(value_refs=["T:made_up"]))))
        self.assertIn("no citation", " ".join(self.bad(lambda o: o["claims"][1].update(value_refs=[], derived_from=[]))))
        self.assertIn("not in the packet", " ".join(self.bad(lambda o: o["claims"][0].update(source_refs=["E:nope"]))))
        self.assertIn("null", " ".join(self.bad(lambda o: o["claims"][1].update(value_refs=["T:fundamentals:revenue_cagr_5y:2024-12-31"]))))
        self.assertIn("prohibited", " ".join(self.bad(lambda o: o["claims"][1].update(statement="Investors should buy this company now."))))
        self.assertIn("only the coordinator", " ".join(self.bad(lambda o: o["claims"][1].update(claim_type="recommendation"))))
        self.assertIn("unknown claim", " ".join(self.bad(lambda o: o["claims"][1].update(derived_from=["XYZ-9"]))))
        self.assertTrue(self.bad(lambda o: o.update(extra_field=1)))
        self.assertTrue(self.bad(lambda o: o["claims"][0].update(claim_type="opinion")))

    def test_excluded_item_cannot_be_cited(self):
        spec = SP.load("red_team")
        p = self.pkt("red_team")
        o = {"role": "red_team", "spec_version": SP.load("red_team")["spec_version"], "status": "ok", "claims": [
            {"claim_id": "RED-1", "claim_type": "model_derived_estimate", "statement": "The market implies high growth.",
             "value_refs": ["T:market_price:reverse_dcf_g1"], "source_refs": [], "derived_from": [], "confidence": "low"}]}
        self.assertIn("excluded", " ".join(validate_output(o, spec, p)[1]))


class Orchestration(Base):
    def test_end_to_end_with_conflict_surfaced_and_forecast_abstained(self):
        prov = ScriptedProvider(good_outputs())
        r = O.run(self.bundle, Q, CUT, prov, forecast_proposal=PROPOSAL)
        self.assertEqual(r["status"], "complete")
        self.assertEqual([o["status"] for o in r["outputs"]], ["ok"] * 5)
        self.assertEqual(r["conflicts"], [{"claim": "RED-1", "role": "red_team", "contradicts": "FAN-2"}])
        self.assertEqual(r["forecast_gate"]["decision"], "abstain")
        self.assertTrue(any("not validated" in x for x in r["forecast_gate"]["reasons"]))
        dep = r["dependencies"]
        self.assertIn({"from": "FAN-1", "to": "FAN-2", "type": "derived_from"}, dep["edges"])
        self.assertIn("source:sec_edgar", dep["distinct_data_sources"])
        md, refs = render(r, self.bundle)
        self.assertEqual(check(md, refs), [])
        self.assertIn("Contradicts", md)
        self.assertIn("RED-1", md.split("## Conflicts")[1])

    def test_coordinator_hiding_conflict_is_rejected_then_abstains(self):
        outs = good_outputs()
        outs["coordinator"]["conflicts_surfaced"] = []
        prov = ScriptedProvider(outs)
        r = O.run(self.bundle, Q, CUT, prov, forecast_proposal=PROPOSAL)
        co = r["outputs"][-1]
        self.assertEqual((co["status"], co["abstention_reason"]), ("abstain", "invalid_output_after_retry"))
        self.assertIn("not surfaced", co["abstention_detail"])
        self.assertEqual([c for c in prov.calls if c[0] == "coordinator"][1][1], 1)   # one retry with errors
        self.assertTrue([c for c in prov.calls if c[0] == "coordinator"][1][2])
        md, refs = render(r, self.bundle)
        self.assertIn("RED-1", md.split("## Conflicts")[1])        # still visible in the report

    def test_auditor_cannot_override_gate(self):
        outs = good_outputs()
        outs["forecast_auditor"]["forecast_decision"] = {"decision": "register", "reasons": ["looks fine"]}
        r = O.run(self.bundle, Q, CUT, ScriptedProvider(outs), forecast_proposal=PROPOSAL)
        self.assertEqual(r["outputs"][3]["abstention_reason"], "invalid_output_after_retry")

    def test_null_provider_and_timeout_abstain(self):
        r = O.run(self.bundle, Q, CUT, NullProvider())
        self.assertTrue(all(o["status"] == "abstain" for o in r["outputs"]))
        self.assertEqual({o["abstention_reason"] for o in r["outputs"]}, {"provider_unavailable"})
        md, refs = render(r, self.bundle)
        self.assertEqual(check(md, refs), [])
        r2 = O.run(self.bundle, Q, CUT, ScriptedProvider(good_outputs(), timeout_roles={"red_team"}), forecast_proposal=PROPOSAL)
        self.assertEqual(r2["outputs"][1]["abstention_reason"], "provider_timeout")
        # downstream claims may not reference the abstained agent's claims -> coordinator output rejected
        self.assertEqual(r2["outputs"][4]["status"], "abstain")

    def test_missing_required_evidence_abstains_without_llm_call(self):
        b = copy.deepcopy(self.bundle)
        b["valuation"]["scenarios"] = {}
        prov = ScriptedProvider(good_outputs())
        r = O.run(b, Q, CUT, prov, forecast_proposal=PROPOSAL)
        rt = r["outputs"][1]
        self.assertEqual(rt["abstention_reason"], "required_evidence_missing")
        self.assertNotIn("red_team", [c[0] for c in prov.calls])

    def test_abstention_rather_than_invention(self):
        """An agent asked about price-based valuation with Yahoo excluded must not invent a number:
        a claim citing a non-existent price output is rejected; an honest 'unknown' claim is accepted."""
        spec = SP.load("red_team")
        p = self.pkt("red_team")
        invented = {"role": "red_team", "spec_version": SP.load("red_team")["spec_version"], "status": "ok", "claims": [
            {"claim_id": "RED-1", "claim_type": "model_derived_estimate", "statement": "The shares trade at a premium to the base case.",
             "value_refs": ["T:market_price:last:2025-02-14"], "source_refs": [], "derived_from": [], "confidence": "high"}]}
        self.assertIsNone(validate_output(invented, spec, p)[0])
        honest = copy.deepcopy(invented)
        honest["claims"][0].update(claim_type="unknown", value_refs=["T:dcf:base:per_share"], confidence="low",
                                   statement="Whether the shares trade above or below the base case is not determinable here.",
                                   unknown_reason="price evidence excluded: Yahoo AI-use terms not verified")
        self.assertEqual(validate_output(honest, spec, p)[1], [])


class Providers(Base):
    def test_host_session_queue_and_replay(self):
        with TempBase() as d:
            hp = HostSessionProvider(Path(d) / "q")
            r = O.run(self.bundle, Q, CUT, hp, forecast_proposal=PROPOSAL)
            self.assertEqual(r["status"], "awaiting_host_response")
            rid = r["pending_request_id"]
            req = json.loads((Path(d) / "q" / "requests" / f"{rid}.json").read_text())
            self.assertEqual(req["role"], "fundamental_analyst")
            self.assertEqual(request_id(req), rid)
            # answer every role in turn, as the host session would
            outs = good_outputs()
            for _ in range(5):
                r = O.run(self.bundle, Q, CUT, hp, forecast_proposal=PROPOSAL)
                if r["status"] == "complete":
                    break
                role = json.loads((Path(d) / "q" / "requests" / f"{r['pending_request_id']}.json").read_text())["role"]
                (Path(d) / "q" / "responses" / f"{r['pending_request_id']}.json").write_text(json.dumps(
                    {"output": outs[role], "provenance": {"produced_by": "test"}}))
            r = O.run(self.bundle, Q, CUT, hp, forecast_proposal=PROPOSAL)
            self.assertEqual(r["status"], "complete")
            self.assertEqual(r["outputs"][0]["provenance"]["model"], "unreported")
            # the same responses replay offline and give identical outputs
            rr = O.run(self.bundle, Q, CUT, ReplayProvider(Path(d) / "q" / "responses"), forecast_proposal=PROPOSAL)
            strip = lambda run: [{k: v for k, v in o.items() if k != "provenance"} for o in run["outputs"]]
            self.assertEqual(strip(rr), strip(r))

    def test_host_timeout(self):
        with TempBase() as d:
            r = O.run(self.bundle, Q, CUT, HostSessionProvider(Path(d), wait_seconds=0.05, poll=0.01))
            self.assertEqual(r["outputs"][0]["abstention_reason"], "provider_timeout")

    def test_openai_compatible_disabled(self):
        for cfg in ({}, {"enabled": True, "api_key_env": "NO_SUCH_KEY_VAR_X"},
                    {"enabled": False, "api_key_env": "PATH", "spend_cap_usd": 1}):
            with self.assertRaises(ProviderDisabled):
                OpenAICompatibleProvider(cfg)


class Registry_(unittest.TestCase):
    def test_forecast_abstention_record(self):
        with TempBase() as d:
            r = Registry(Path(d) / "r.jsonl")
            with self.assertRaises(RegistryError):
                r.register_forecast_abstention("FCA:TST", {"asset": "TST"})
            body = {"asset": "TST", "question": "q", "information_cutoff": CUT, "gate": {}, "reasons": ["x"],
                    "research_run_sha256": "0" * 64, "code_git_commit": "abc"}
            e1 = r.register_forecast_abstention("FCA:TST", dict(body))
            e2 = r.register_forecast_abstention("FCA:TST", dict(body))
            self.assertEqual(e2["supersedes"], e1["record_id"])
            self.assertTrue(r.verify().ok)


if __name__ == "__main__":
    unittest.main()
