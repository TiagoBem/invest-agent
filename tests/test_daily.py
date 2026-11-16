"""Daily intelligence pipeline on synthetic fixtures (no network)."""
import copy
import json
import random
import unittest
from datetime import date, timedelta

from agent.adapters import ecb_fx as ECB, treasury as TSY
from agent.agents import specs as SP
from agent.agents.providers import HostSessionProvider, NullProvider
from agent.analytics import macro as MAC, screen as S
from agent.citations import lint
from agent.common.fetch import FetchResult
from agent.daily import forecasts as FC, outcomes as OC, pipeline as P
from agent.registry import Registry
from agent.sources import sec_companyfacts_url
from tests import fixture_data as FD
from tests.helpers import TempBase

TODAY = date.today()
AS_OF = TODAY.isoformat()
CIKS = [101, 102, 103, 104, 105, 106]


def weekdays(n, end):
    d, out = end, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


DAYS = weekdays(70, TODAY - timedelta(days=3))


def treasury_csv():
    hdr = ["Date"] + TSY.TENORS
    rows = [",".join(f'"{h}"' if " " in h else h for h in hdr)]
    for i, d in enumerate(reversed(DAYS)):          # source is newest-first
        base = 4.0 + 0.01 * ((i * 7) % 11)
        vals = [f"{base + 0.05 * k:.2f}" for k in range(len(TSY.TENORS))]
        rows.append(d.strftime("%m/%d/%Y") + "," + ",".join(vals))
    return ("\n".join(rows) + "\n").encode()


def ecb_xml():
    cubes = []
    for i, d in enumerate(reversed(DAYS)):
        usd = 1.10 + 0.002 * ((i * 5) % 7)
        cubes.append(f'<Cube time="{d.isoformat()}"><Cube currency="USD" rate="{usd:.4f}"/><Cube currency="GBP" rate="0.8500"/>'
                     f'<Cube currency="JPY" rate="160.00"/><Cube currency="CHF" rate="0.9400"/></Cube>')
    return ('<?xml version="1.0" encoding="UTF-8"?><gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" '
            'xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube>' + "".join(cubes) + "</Cube></gesmes:Envelope>").encode()


def frames(tag):
    if tag != "Revenues":
        return {"tag": tag, "data": []}
    return {"data": [{"cik": c, "entityName": f"Company {chr(64 + i)} Inc", "val": 1e9 * (10 - i), "end": "2024-12-31",
                      "accn": f"0000000{c}-25-000001"} for i, c in enumerate(CIKS, 1)]}


def companyfacts(cik):
    cf = copy.deepcopy(FD.build_companyfacts())
    rnd = random.Random(cik)
    for tag, t in cf["facts"]["us-gaap"].items():
        f = 1 + rnd.uniform(-0.3, 0.3)
        for unit in t["units"].values():
            for r in unit:
                r["val"] = r["val"] * f
    cf["cik"] = cik
    return cf


class Fetch:
    def __init__(self, fail_cik=106):
        self.calls, self.fail = [], fail_cik

    def __call__(self, url, headers=None, **kw):
        self.calls.append(url)
        if "treasury.gov" in url:
            body = treasury_csv()
        elif "eurofxref" in url:
            body = ecb_xml()
        elif "/frames/" in url:
            body = json.dumps(frames(url.split("/us-gaap/")[1].split("/")[0])).encode()
        elif "companyfacts" in url:
            cik = int(url.split("CIK")[1].split(".")[0])
            if cik == self.fail:
                return FetchResult(url, "timeout", None, None, "timeout: simulated", 3, 1)
            body = json.dumps(companyfacts(cik)).encode()
        else:
            return FetchResult(url, "network_error", None, None, "not in fixture", 1, 1)
        return FetchResult(url, "ok", 200, body, None, 1, 1)


class Macro(unittest.TestCase):
    def test_hand_checked_spread_and_change(self):
        obs = TSY.parse(treasury_csv(), "S:t", "2026-01-01T00:00:00Z")
        cutoff = (TODAY.isoformat() + "T23:59:00+00:00")
        outs, _ = MAC.rates_outputs(obs, cutoff)
        by = {o["output_id"]: o for o in outs}
        d = DAYS[-1].isoformat()
        ten = [o for o in obs if o.series_id == "UST:PAR:10Yr" and o.observation_time[:10] == d][0].value
        two = [o for o in obs if o.series_id == "UST:PAR:2Yr" and o.observation_time[:10] == d][0].value
        self.assertAlmostEqual(by[f"T:rates:spread:10y2y:{d}"]["value"], (ten - two) / 100)
        self.assertAlmostEqual(by[f"T:rates:obs:10Yr:{d}"]["value"], ten / 100)
        prev = [o for o in obs if o.series_id == "UST:PAR:10Yr" and o.observation_time[:10] <= (DAYS[-1] - timedelta(days=7)).isoformat()][-1]
        self.assertAlmostEqual(by["T:rates:chg:10Yr:1w"]["value"], (ten - prev.value) / 100)
        for o in outs:          # labels digit-free apart from ISO dates
            self.assertEqual(lint(o["label"].replace(d, ""), {}), [])

    def test_point_in_time(self):
        obs = TSY.parse(treasury_csv(), "S:t", "2026-01-01T00:00:00Z")
        early = DAYS[-10].isoformat() + "T12:00:00-04:00"
        outs, _ = MAC.rates_outputs(obs, early)
        self.assertTrue(all(o["output_id"].split(":")[-1] < DAYS[-10].isoformat() for o in outs if ":obs:" in o["output_id"]))


class Rank(unittest.TestCase):
    def test_hand_checked_percentiles(self):
        def co(cik, v):
            return {"cik": cik, "name": str(cik), "metrics": {k: {"value": v if h else -v} for k, h, _ in S.SCREEN}}
        r = S.rank([co(1, 1.0), co(2, 2.0), co(3, 3.0), {"cik": 4, "name": "x", "metrics": {}}])
        self.assertEqual([x["cik"] for x in r["ranked"]], [3, 2, 1])
        self.assertAlmostEqual(r["ranked"][0]["composite"], 1.0)
        self.assertAlmostEqual(r["ranked"][1]["composite"], 0.5)
        self.assertEqual(r["excluded"][0]["cik"], 4)


class Outcomes(unittest.TestCase):
    def test_resolver(self):
        obs = ECB.parse(ecb_xml(), "S:e", "2026-01-01T00:00:00Z")
        last = DAYS[-1].isoformat()
        fc = {"evaluation_date": DAYS[-5].isoformat(), "outcome_spec": {"type": "level", "series": "FX:EURUSD", "source_id": "ecb_eurofxref"}}
        fn = OC.resolver({"ecb_eurofxref": obs}, TODAY.isoformat() + "T23:00:00+00:00")
        o = fn(fc)
        self.assertEqual(o["status"], "observed")
        self.assertEqual(o["observation"]["date"], DAYS[-5].isoformat())
        fc2 = dict(fc, evaluation_date=(DAYS[-1] + timedelta(days=1)).isoformat())
        self.assertEqual(fn(fc2)["status"], "missing")
        fc3 = {"evaluation_date": DAYS[-5].isoformat(), "outcome_spec": {"type": "binary_above", "series": "FX:EURUSD", "threshold": 99,
                                                                     "source_id": "ecb_eurofxref"}}
        self.assertEqual(fn(fc3)["value"], 0)
        self.assertEqual(fn({"evaluation_date": last})["status"], "missing")


class Daily(unittest.TestCase):
    def setUp(self):
        import os
        from unittest import mock
        self._env = mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"})
        self._env.start()

    def tearDown(self):
        self._env.stop()

    def test_sec_unconfigured_uses_pinned_snapshots(self):
        import os
        from datetime import date as _d
        with TempBase() as base:
            f = Fetch(fail_cik=None)
            prev = (TODAY - timedelta(days=1)).isoformat()
            code, _ = P.run_daily(base, prev, NullProvider(), n_universe=6, fetcher=f)
            self.assertEqual(code, 0)
            os.environ["SEC_CONTACT_EMAIL"] = ""
            f2 = Fetch(fail_cik=None)
            code, m = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=f2)
            self.assertEqual(code, 0, m)
            self.assertFalse(any("sec.gov" in u for u in f2.calls))            # fail closed: no SEC request at all
            inp = json.loads((base / "daily" / AS_OF / "inputs.json").read_text())
            self.assertTrue(inp["sec_status"].startswith("blocked_config"))
            self.assertEqual(len(inp["universe"]), 6)                           # universe from pinned frames
            self.assertTrue(all(fb["reason"].startswith("blocked_config") for fb in inp["pinned_fallbacks"]))
            self.assertEqual(inp["network"]["requests"], 2)                     # Treasury + ECB only

    def test_null_provider_full_run_and_idempotent_rerun(self):
        with TempBase() as base:
            f = Fetch()
            code, m = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=f, parallel=True)
            self.assertEqual(code, 0, m)
            rd = base / "daily" / AS_OF
            md = (rd / "report.md").read_text()
            self.assertEqual(lint(md, json.loads((rd / "refs.json").read_text())), [])
            self.assertIn("No actionable price-based conclusion", md)
            run = json.loads((rd / "agents" / "run.json").read_text())
            st = {o["role"]: (o["status"], o.get("abstention_reason")) for o in run["outputs"]}
            for r in ("technical_analyst", "geopolitical_analyst", "news_verifier", "portfolio_analyst"):
                self.assertEqual(st[r], ("abstain", "required_evidence_missing"))
            self.assertEqual(st["macro_analyst"], ("abstain", "provider_unavailable"))
            self.assertEqual(run["dag"]["layers"][0][0], "macro_analyst")
            reg = Registry(base / "registry/registry.jsonl")
            fcs = [e for e in reg.entries() if e["record_type"] == "forecast"]
            self.assertEqual(len(fcs), 2)
            self.assertTrue(all(e["forecast_schema"] == "forecast/2" for e in fcs))
            h = json.loads((rd / "health.json").read_text())
            self.assertEqual(h["status"], "degraded")                     # one companyfacts fetch failed
            self.assertTrue(any("CIK0000000106" in x for x in h["checks"]["fetch_failures"]))
            self.assertIn("CIK106", md)
            n_calls, n_entries = len(f.calls), len(reg.entries())
            code2, m2 = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=f)
            self.assertEqual(code2, 0)
            self.assertEqual(len(f.calls), n_calls)                       # pinned inputs reused, no refetch
            self.assertEqual(len(reg.entries()), n_entries)               # no duplicate forecasts or analysis
            self.assertTrue(reg.verify().ok)

    def test_host_session_queue_resume(self):
        with TempBase() as base:
            q = base / "queue"
            prov = HostSessionProvider(q)
            f = Fetch(fail_cik=None)
            seen = []
            for _ in range(6):
                code, m = P.run_daily(base, AS_OF, prov, queue_dir=q, n_universe=6, fetcher=f)
                if code == 0:
                    break
                self.assertEqual(code, 10)
                self.assertTrue((base / "daily" / AS_OF / "report.md").exists(),
                                "D-161: awaiting host answers must still write report.md")
                for rid in m["stages"][-1]["pending"]:
                    req = json.loads((q / "requests" / f"{rid}.json").read_text())
                    seen.append(req["role"])
                    out = {"role": req["role"], "spec_version": req["spec_version"], "status": "abstain", "claims": [],
                           "abstention_reason": "insufficient_evidence", "abstention_detail": "test"}
                    if req["role"] == "forecast_auditor":
                        out["forecast_decision"] = {"decision": "abstain", "reasons": ["test"],
                                                    "items": [{"key": i["key"], "decision": "register", "reasons": ["ok"]}
                                                              for i in req["packet"]["forecast_gate"]["items"]]}
                    (q / "responses" / f"{rid}.json").write_text(json.dumps({"output": out, "provenance": {"note": "test"}}))
            self.assertEqual(code, 0)
            self.assertEqual(seen[:2], ["macro_analyst", "quant_analyst"])
            self.assertNotIn("technical_analyst", seen)                   # system abstention, no LLM call
            self.assertEqual(seen[-1], "executive_synthesis")
            reg = Registry(base / "registry/registry.jsonl")
            self.assertEqual(len([e for e in reg.entries() if e["record_type"] == "forecast"]), 2)

    def test_proposals_pass_gate(self):
        obs = TSY.parse(treasury_csv(), "S:t", "2026-01-01T00:00:00Z")
        fx = ECB.parse(ecb_xml(), "S:e", "2026-01-01T00:00:00Z")
        cut = TODAY.isoformat() + "T12:00:00+00:00"
        props, skipped = FC.proposals({"rates_obs": obs, "fx_obs": fx}, AS_OF, cut)
        self.assertEqual(len(props), 2, skipped)
        from agent.agents.orchestrator import forecast_gates
        g = forecast_gates(props, {})
        self.assertEqual([i["decision"] for i in g["items"]], ["register", "register"])
        self.assertTrue(0 < props[0]["probability"] < 1)
        lo, hi = props[1]["price_interval"]
        self.assertLess(lo, props[1]["reference"]["value"])
        self.assertGreater(hi, props[1]["reference"]["value"])


if __name__ == "__main__":
    unittest.main()


class ContractHistory(unittest.TestCase):
    def test_view_restores_terms_before_change(self):
        from agent.core import contracts as C
        old = C.view("ecb_eurofxref", "2026-10-20T15:46:21+01:00")
        new = C.view("ecb_eurofxref", "2026-10-21T08:30:00+01:00")
        self.assertIsNone(old.allowed_ai_use)
        self.assertEqual(old.terms_status, "partially_read")
        self.assertIs(new.allowed_ai_use, True)
        with self.assertRaises(C.LicenceError):
            C.require("ecb_eurofxref", "ai_use", at="2026-10-20T15:46:21+01:00")
        self.assertEqual(C.require("ecb_eurofxref", "ai_use", at="2026-10-21T08:30:00+01:00")["decision"], "allowed")
        for sid in ("ecb_eurofxref",):
            td = C.get(sid).terms_detail
            for k in ("licence", "attribution", "origin", "publication_date", "observation_date", "revisions_vintages",
                      "permitted_use", "storage_policy"):
                self.assertIn(k, td, (sid, k))


class ProposalLicence(unittest.TestCase):
    def test_ecb_values_withheld_from_auditor_packet(self):
        from agent.agents.orchestrator import ai_safe_proposal
        fx = ECB.parse(ecb_xml(), "S:e", "2026-01-01T00:00:00Z")
        obs = TSY.parse(treasury_csv(), "S:t", "2026-01-01T00:00:00Z")
        props, _ = FC.proposals({"rates_obs": obs, "fx_obs": fx}, AS_OF, TODAY.isoformat() + "T12:00:00+00:00")
        before = "2026-10-20T15:00:00+01:00"                      # before the ECB AI-use decision (D-028)
        safe = ai_safe_proposal(props, at=before)
        self.assertIn("probability", safe[0])                      # Treasury: AI use cleared
        self.assertNotIn("price_interval", safe[1])                # ECB then: AI use not addressed -> withheld
        self.assertNotIn("reference", safe[1])
        self.assertIn("redacted", safe[1])
        self.assertEqual(safe[1]["scoring_method"], "interval_coverage")
        after = ai_safe_proposal(props, at="2026-10-21T08:30:00+01:00")
        self.assertIn("price_interval", after[1])                  # ECB after D-028: reuse policy read, AI use allowed
        self.assertIn("price_interval", ai_safe_proposal(props)[1])
        legacy = {"question": "q", "outcome_source_id": "yahoo_chart"}  # definition-only proposal unchanged (replay)
        self.assertIs(ai_safe_proposal(legacy), legacy)


class Manifest(unittest.TestCase):
    def setUp(self):
        import os
        from unittest import mock
        self._env = mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"})
        self._env.start()

    def tearDown(self):
        self._env.stop()

    def test_manifest_resources_invocations_and_lock(self):
        import fcntl
        with TempBase() as base:
            code, m = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=Fetch(), invocation_label="t1")
            code2, m2 = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=Fetch(), invocation_label="t2")
            self.assertEqual((code, code2), (0, 0))
            mf = json.loads((base / "daily" / AS_OF / "manifest.json").read_text())
            self.assertEqual([i["label"] for i in mf["invocations"]], ["t1", "t2"])
            inv = mf["invocations"][0]
            for k in ("wall_s", "cpu_s", "peak_rss_mb", "llm", "network", "stages"):
                self.assertIn(k, inv)
            self.assertTrue(all("wall_s" in s and "cpu_s" in s for s in inv["stages"]))
            self.assertEqual(inv["network"]["requests"], 2 + 2 + 6)              # treasury, ecb, frames x2, companyfacts x6
            self.assertEqual(mf["invocations"][1]["network"]["requests"], 0)    # pinned inputs reused
            self.assertEqual(inv["llm"]["system_abstentions"], 4)
            self.assertIn("token usage is NOT measurable", mf["resource_note"])
            self.assertTrue(any(s["source_id"] == "sec_edgar" for s in mf["sources"]))
            with open(base / "daily" / AS_OF / ".lock", "w") as lk:            # concurrent run refused
                fcntl.flock(lk, fcntl.LOCK_EX)
                code3, _ = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=Fetch())
            self.assertEqual(code3, 11)


class HostAnswerScript(unittest.TestCase):
    def setUp(self):
        import os
        from unittest import mock
        self._env = mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"})
        self._env.start()

    def tearDown(self):
        self._env.stop()

    def test_list_answer_abstain_and_refuse_invalid(self):
        import importlib.util, io, contextlib
        from pathlib import Path
        from agent.agents import providers as PR
        spec = importlib.util.spec_from_file_location("host_answer", Path(__file__).resolve().parents[1] / "scripts" / "host_answer.py")
        HA = importlib.util.module_from_spec(spec); spec.loader.exec_module(HA)
        with TempBase() as base:
            q = base / "daily" / "queue"
            prov = PR.from_config({"provider": "host_session", "queue_dir": str(q), "wait_seconds": 0})
            code, m = P.run_daily(base, AS_OF, prov, queue_dir=str(q), n_universe=6, fetcher=Fetch())
            self.assertEqual(code, 10)
            pend = HA.pending(base, AS_OF)
            self.assertEqual({p["role"] for p in pend}, {"macro_analyst", "quant_analyst"})
            bad = base / "bad.json"
            bad.write_text(json.dumps({"status": "ok", "claims": [{"claim_id": "MAC-1", "claim_type": "observed_fact",
                "statement": "The ten-year yield is 5 percent today.", "value_refs": [], "source_refs": [],
                "derived_from": [], "confidence": "high"}]}))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = HA.main(["--base-dir", str(base), "answer", pend[0]["request_id"], str(bad), "--by", "test"])
                self.assertEqual(rc, 1)                                      # digits without value_ref refused
                for p in pend:
                    self.assertEqual(HA.main(["--base-dir", str(base), "abstain", p["request_id"], "--reason",
                                              "insufficient_evidence", "--detail", "test abstention", "--by", "unit test"]), 0)
            code, m = P.run_daily(base, AS_OF, prov, queue_dir=str(q), n_universe=6, fetcher=Fetch())
            inv = m["invocations"][-1]
            self.assertEqual(inv["llm"]["answered_by"].get("unit test"), 2)


class FailureRecorded(unittest.TestCase):
    def test_exception_recorded_exit_2(self):
        from unittest import mock
        with TempBase() as base, mock.patch.object(P, "_run", side_effect=RuntimeError("boom")):
            code, m = P.run_daily(base, AS_OF, NullProvider())
            self.assertEqual(code, 2)
            mf = json.loads((base / "daily" / AS_OF / "manifest.json").read_text())
            self.assertEqual(mf["invocations"][-1]["exit_code"], 2)
            self.assertEqual(mf["invocations"][-1]["errors"][0], "RuntimeError: boom")

    def test_exception_preserves_partial_manifest_and_writes_report(self):
        from unittest import mock

        def boom(*_a, progress=None, **_k):
            if progress is not None:
                progress.update({
                    "information_cutoff": "2026-11-10T07:42:51+00:00",
                    "dac_packet": "debate/2026-11-10/00_pacote.json",
                    "free_evidence": {"prices": 55, "news": 2, "gaps": ["example gap"]},
                    "stages": [{"stage": "bundle", "status": "ok", "wall_s": 1}],
                })
            raise ValueError("tool insider not in catalog")

        with TempBase() as base, mock.patch.object(P, "_run", side_effect=boom):
            code, m = P.run_daily(base, AS_OF, NullProvider())
            self.assertEqual(code, 2)
            self.assertEqual(m["information_cutoff"], "2026-11-10T07:42:51+00:00")
            self.assertEqual(m["dac_packet"], "debate/2026-11-10/00_pacote.json")
            self.assertEqual(m["free_evidence"]["prices"], 55)
            self.assertEqual(m["status"], "failed")
            text = (base / "daily" / AS_OF / "report.md").read_text(encoding="utf-8")
            self.assertIn("2026-11-10T07:42:51+00:00", text)
            self.assertIn("prices: 55", text)
            self.assertIn("tool insider not in catalog", text)
