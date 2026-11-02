"""D-141: lived hist-sim packet v2 (extra PIT channels), host prompt v2, lived fan-in, resume safety."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from historical_sim import advanced  # noqa: E402
from historical_sim.clock import as_of_dt  # noqa: E402
from historical_sim.corpus import Corpus, Point  # noqa: E402
from historical_sim.pit_context import OUT_OF_SCOPE, build_context  # noqa: E402
from agent.core.pit import LeakageError  # noqa: E402

UTC = timezone.utc


def _days(a: date, b: date):
    d = a
    while d <= b:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def _daily(name, a, b, f, lag_hours=4):
    """Daily series; obs day D published D+1 at lag_hours UTC (Treasury-like)."""
    out = []
    for i, d in enumerate(_days(a, b)):
        pub = datetime(d.year, d.month, d.day, tzinfo=UTC) + timedelta(days=1, hours=lag_hours)
        out.append(Point(pub, d.isoformat(), f(i), f"EXT:{name}"))
    return out


def corpus(target_change=date(2005, 8, 9), with_2y=True, with_30y=False, cot=True):
    a, b = date(2004, 1, 1), date(2005, 12, 30)
    ust = _daily("ust10", a, b, lambda i: 4.0 + 0.001 * (i % 17))
    ust = [Point(p.pub, p.obs, p.value, "UST:PAR:10Yr") for p in ust]
    ext = {"ust3m": _daily("ust3m", a, b, lambda i: 3.0)}
    if with_2y:
        ext["ust2y"] = _daily("ust2y", a, b, lambda i: 3.8)
    if with_30y:
        ext["ust30y"] = _daily("ust30y", a, b, lambda i: 4.5)
    ext["usdjpy"] = _daily("usdjpy", a, b, lambda i: 110 + 0.01 * i, lag_hours=-10)
    eff = _daily("effr", a, b, lambda i: 3.4, lag_hours=13)
    lo = []
    for p in eff:
        v = 3.5 if p.obs >= target_change.isoformat() else 3.25
        lo.append(Point(p.pub, p.obs, v, "EXT:fed_target_lo"))
    ext["effr"], ext["fed_target_lo"], ext["fed_target_hi"] = eff, lo, list(lo)
    if cot:
        rows = []
        d = date(2004, 1, 6)  # Tuesdays; released Friday 20:30 UTC
        k = 0
        while d <= b:
            fri = d + timedelta(days=3)
            rows.append(Point(datetime(fri.year, fri.month, fri.day, 20, 30, tzinfo=UTC), d.isoformat(), 1.0 + (k % 5), "x"))
            d += timedelta(days=7)
            k += 1
        ext["cot_ust_10y_lev_pct_oi"] = rows
    fx = _daily("fx", a, b, lambda i: 1.2, lag_hours=-10)
    return Corpus(ust=ust, fx=[Point(p.pub, p.obs, p.value, "FX:EURUSD") for p in fx], ext=ext)


def ctx(c, d, prev=None):
    as_of = as_of_dt(d)
    from historical_sim.corpus import visible_points
    return build_context(c, as_of, ust10=visible_points(c.ust, c._ust_pubs, as_of),
                         fx_eur=visible_points(c.fx, c._fx_pubs, as_of), cpi=[], mkt=[],
                         prev_as_of=as_of_dt(prev) if prev else None)


class VisibleExt(unittest.TestCase):
    def test_gate_excludes_future_points(self):
        c = corpus()
        as_of = as_of_dt(date(2005, 9, 1))
        pts = c.visible_ext("ust2y", as_of)
        self.assertTrue(pts and all(p.pub <= as_of for p in pts))
        self.assertEqual(pts[-1].obs, "2005-08-31")
        self.assertEqual(c.visible_ext("not_a_channel", as_of), [])

    def test_tampered_order_raises(self):
        c = corpus()
        as_of = as_of_dt(date(2005, 9, 1))
        i = len(c.visible_ext("ust2y", as_of)) - 1
        # The pub index says visible; the point itself says published later -> the gate refuses it.
        c.ext["ust2y"][i] = Point(as_of + timedelta(days=30), "2005-08-31", 9.9, "EXT:ust2y")
        with self.assertRaises(LeakageError):
            c.visible_ext("ust2y", as_of)


class Context(unittest.TestCase):
    def test_absent_without_ext(self):
        c = Corpus()
        r = build_context(c, as_of_dt(date(2005, 9, 1)), ust10=[], cpi=[], mkt=[], fx_eur=[])
        for k in ("curve", "fx_cross", "policy_effr", "cftc_tff", "gdelt"):
            self.assertEqual(r["coverage"][k], "ABSENT")
        for k in OUT_OF_SCOPE:
            self.assertEqual(r["coverage"][k], "OUT")
        self.assertIn("gdelt:ABSENT", r["gaps"])
        self.assertNotIn("polymarket:OUT", r["gaps"])
        self.assertEqual(r["evidence_ids"], [])

    def test_curve_in_and_missing_30y_is_not_partial(self):
        r = ctx(corpus(with_30y=False), date(2005, 9, 1))
        self.assertEqual(r["coverage"]["curve"], "IN")
        cv = r["context"]["curve"]
        self.assertEqual(cv["obs"], "2005-08-31")
        self.assertIsNone(cv["ust30y"])
        self.assertAlmostEqual(cv["s3m10y_bp"], round(100 * (cv["ust10y"] - 3.0), 1))
        self.assertIn(cv["id"], r["evidence_ids"])

    def test_missing_2y_is_partial(self):
        r = ctx(corpus(with_2y=False), date(2005, 9, 1))
        self.assertEqual(r["coverage"]["curve"], "PARTIAL")
        self.assertIn("curve:PARTIAL", r["gaps"])

    def test_stale_after_series_ends(self):
        r = ctx(corpus(), date(2006, 2, 1))
        self.assertEqual(r["coverage"]["curve"], "STALE")
        self.assertEqual(r["coverage"]["policy_effr"], "STALE")

    def test_target_change_event_only_when_visible(self):
        c = corpus(target_change=date(2005, 8, 9))
        # Decision dated 9 Aug is published 10 Aug 13:00 UTC -> visible at the 10 Aug 21:00 as-of, not on 9 Aug.
        on9 = ctx(c, date(2005, 8, 9), prev=date(2005, 8, 8))
        on10 = ctx(c, date(2005, 8, 10), prev=date(2005, 8, 9))
        on11 = ctx(c, date(2005, 8, 11), prev=date(2005, 8, 10))
        kinds = lambda r: [e["id"] for e in r["events_today"]]
        self.assertNotIn("evt:fomc_target_change:2005-08-09", kinds(on9))
        self.assertIn("evt:fomc_target_change:2005-08-09", kinds(on10))
        self.assertNotIn("evt:fomc_target_change:2005-08-09", kinds(on11))
        self.assertEqual(on9["context"]["policy"]["target_lo"], 3.25)
        self.assertEqual(on10["context"]["policy"]["target_lo"], 3.5)
        self.assertEqual(on10["context"]["policy"]["last_change"]["bp"], 25.0)

    def test_cot_visible_friday_not_thursday(self):
        c = corpus()
        thu = ctx(c, date(2005, 9, 8))
        fri = ctx(c, date(2005, 9, 9), prev=date(2005, 9, 8))
        self.assertEqual(thu["context"]["positioning"]["report_date"], "2005-08-30")
        self.assertEqual(fri["context"]["positioning"]["report_date"], "2005-09-06")
        self.assertIn("evt:cot_release:2005-09-06", [e["id"] for e in fri["events_today"]])
        self.assertTrue(fri["context"]["positioning"]["descriptive_only"])


class Packet(unittest.TestCase):
    def test_build_packet_v2_fields(self):
        c = corpus()
        st = advanced.fresh_state()
        pk = advanced.build_packet(c, as_of_dt(date(2005, 9, 1)), st, prev_as_of=as_of_dt(date(2005, 8, 31)))
        self.assertEqual(pk["packet_version"], 2)
        self.assertNotIn("gdelt_not_loaded_locally", pk["gaps"])
        self.assertIn("gdelt:ABSENT", pk["gaps"])
        self.assertIn("no_daily_equity_before_iex", pk["gaps"])
        self.assertIn("context", pk)
        self.assertTrue(set(pk["evidence_ids"]) >= {pk["context"]["curve"]["id"]})
        json.dumps(pk)  # serialisable


ROLES_OK = {"QNT": {"p": 0.52, "why": "curve"}, "MAC": {"p": 0.5, "why": "policy"},
            "ADV": {"fresh_context": True, "objection": "thin",
                    "lenses": {k: {"material": False, "note": "n"} for k in ("correct", "current", "source_real")}},
            "JUI": {"scoreable": True}, "RSK": {"veto": False}, "EXE": {"chooses_size": False}}


class FakeProvider:
    def __init__(self, out):
        self.out, self.req = out, None

    def complete(self, req):
        self.req = req
        return {"output": self.out, "provenance": {"provider": "fake"}}


class HostDebate(unittest.TestCase):
    def _pk_draft(self):
        c = corpus()
        st = advanced.fresh_state()
        pk = advanced.build_packet(c, as_of_dt(date(2005, 9, 1)), st)
        draft = advanced.rule_debate(pk, {}, {})
        return pk, draft

    def _targets(self, draft, ev):
        return {s: {"m0_after": 0.55, "weight": 0.01, "evidence": ev} for s in draft["targets"]}

    def test_prompt_v2_and_valid_roles(self):
        pk, draft = self._pk_draft()
        self.assertTrue(draft["targets"])
        fp = FakeProvider({"targets": self._targets(draft, [pk["evidence_ids"][0]]), "roles": ROLES_OK, "lesson": "l"})
        res = advanced._host_debate(pk, draft, fp)
        self.assertEqual(fp.req["prompt_version"], "dac-m0-daily-2")
        self.assertIn("D-126", fp.req["prompt"])
        self.assertEqual(res["roles_status"], "ok")
        self.assertEqual(res["evidence_unknown"], [])
        self.assertEqual(advanced.fan_in(res["brain"], True, res["roles_status"], [])["status"], "COMPLETE")

    def test_bad_roles_keep_targets_and_degrade(self):
        pk, draft = self._pk_draft()
        bad = dict(ROLES_OK, ADV={"fresh_context": False, "objection": "x", "lenses": {}})
        res = advanced._host_debate(pk, draft, FakeProvider({"targets": self._targets(draft, []), "roles": bad, "lesson": "l"}))
        self.assertIsNotNone(res)
        self.assertEqual(res["brain"], "host")
        self.assertTrue(res["roles_status"].startswith("roles_schema_failed"))
        s = next(iter(draft["targets"]))
        self.assertEqual(res["targets"][s]["m0_after"], 0.55)
        fi = advanced.fan_in(res["brain"], True, res["roles_status"], [])
        self.assertEqual(fi["status"], "DEGRADED")

    def test_v1_shaped_answer_is_accepted_but_degraded(self):
        pk, draft = self._pk_draft()
        res = advanced._host_debate(pk, draft, FakeProvider({"targets": self._targets(draft, []), "lesson": "l"}))
        self.assertEqual(res["roles_status"], "roles_missing")
        self.assertEqual(advanced.fan_in("host", True, res["roles_status"], [])["reasons"], ["roles_missing"])

    def test_unknown_evidence_degrades(self):
        pk, draft = self._pk_draft()
        res = advanced._host_debate(pk, draft, FakeProvider(
            {"targets": self._targets(draft, ["ctx:invented:2009-01-01"]), "roles": ROLES_OK, "lesson": "l"}))
        self.assertEqual(res["evidence_unknown"], ["ctx:invented:2009-01-01"])
        fi = advanced.fan_in("host", True, "ok", res["evidence_unknown"])
        self.assertEqual(fi["status"], "DEGRADED")

    def test_fan_in_cases(self):
        self.assertEqual(advanced.fan_in("rule_dac_v1", False, None, [])["status"], "RULE_ONLY")
        self.assertEqual(advanced.fan_in("rule_dac_v1", True, None, [], has_targets=False)["status"], "NO_TARGETS")
        self.assertEqual(advanced.fan_in("rule_dac_v1", True, None, [])["reasons"], ["host_unavailable_rule_brain"])

    def test_standing_rules_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = advanced.write_standing_rules(Path(td))
            text = p.read_text()
            for r in ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE"):
                self.assertIn(f"- {r}:", text)
            self.assertIn("polymarket", text)
            mtime = p.stat().st_mtime_ns
            advanced.write_standing_rules(Path(td))
            self.assertEqual(p.stat().st_mtime_ns, mtime)  # unchanged text is not rewritten


class ResumeForwardOnly(unittest.TestCase):
    """A resume writes v2 fields for NEW days only and leaves every earlier line byte-identical."""

    def test_resume_keeps_prefix_and_adds_v2(self):
        c = corpus()
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "lived"
            q = out / "host_queue"
            saved_out, saved_load, saved_start = advanced.OUT, advanced.load_corpus, advanced.ADV_START
            advanced.load_corpus = lambda: c
            stop = threading.Event()

            def responder():
                while not stop.is_set():
                    reqs = sorted((q / "requests").glob("*.json")) if (q / "requests").exists() else []
                    for r in reqs:
                        resp = q / "responses" / r.name
                        if resp.exists():
                            continue
                        try:
                            req = json.loads(r.read_text())
                        except ValueError:  # request still being written by the runner; next poll
                            continue
                        tg = {s: {"m0_after": 0.51, "weight": 0.0, "evidence": req["packet"]["evidence_ids"][:1]}
                              for s in req["rule_draft"]["targets"]}
                        tmp = q / "responses" / f".{r.name}.tmp"
                        tmp.write_text(json.dumps({"output": {"targets": tg, "roles": ROLES_OK, "lesson": "ok"}}))
                        os.replace(tmp, resp)
                    time.sleep(0.05)
            try:
                # Phase 1: a rule-only "past" up to 2005-08-31 with a short history start.
                advanced.ADV_START = date(2005, 8, 1)
                advanced.run(date(2005, 8, 31), out_dir=out)
                lessons_before = (out / "lessons.jsonl").read_bytes()
                decisions_before = (out / "decisions.jsonl").read_bytes()
                t = threading.Thread(target=responder, daemon=True)
                t.start()
                advanced.run(date(2005, 9, 7), max_days=3, host_queue=str(q), host_wait=60, out_dir=out)
            finally:
                stop.set()
                advanced.OUT, advanced.load_corpus = saved_out, saved_load
                advanced.ADV_START = saved_start
            after = (out / "lessons.jsonl").read_bytes()
            self.assertTrue(after.startswith(lessons_before))
            self.assertTrue((out / "decisions.jsonl").read_bytes().startswith(decisions_before))
            new = [json.loads(l) for l in after[len(lessons_before):].decode().splitlines() if l.strip()]
            days = [r for r in new if r.get("record_type") == "day"]
            self.assertEqual([r["day"] for r in days], ["2005-09-01", "2005-09-02", "2005-09-05"])
            for r in days:
                self.assertEqual(r["packet_version"], 2)
                self.assertEqual(r["prompt_version"], "dac-m0-daily-2")
                self.assertIn(r["fan_in"]["status"], ("COMPLETE", "NO_TARGETS"))
            st = json.loads((out / "state.json").read_text())
            self.assertEqual(st["last_day"], "2005-09-05")
            self.assertTrue((q / "STANDING_RULES.md").exists())


class HostHelpers(unittest.TestCase):
    def test_peek_skips_stale_and_checkpointed(self):
        from historical_sim import host_peek
        with tempfile.TemporaryDirectory() as td:
            q = Path(td)
            (q / "requests").mkdir()
            (q / "responses").mkdir()
            for rid, pv, day in (("a", "dac-m0-daily-1", "2005-09-01"), ("b", "dac-m0-daily-2", "2005-08-31"),
                                 ("c", "dac-m0-daily-2", "2005-09-01")):
                (q / "requests" / f"{rid}.json").write_text(json.dumps({"prompt_version": pv, "packet": {"day": day}}))
                time.sleep(0.01)
            live, stale = host_peek.pending(q, "2005-08-31", "dac-m0-daily-2")
            self.assertEqual([p.name for p, _ in live], ["c.json"])
            self.assertEqual(stale, 2)

    def test_answer_check(self):
        from historical_sim import host_answer
        req = {"prompt_version": "dac-m0-daily-2", "rule_draft": {"targets": {"ust10y": {}}},
               "packet": {"evidence_ids": ["ctx:curve:2005-08-31"]}}
        ok = host_answer.check({"targets": {"ust10y": {"m0_after": 0.5, "weight": 0.0,
                                                        "evidence": ["ctx:curve:2005-08-31"]}},
                                "roles": ROLES_OK, "lesson": "x"}, req)
        self.assertIn("roles", ok)
        with self.assertRaises(AssertionError):
            host_answer.check({"targets": {"ust10y": {"m0_after": 0.5, "weight": 0.0, "evidence": ["ctx:x"]}},
                               "lesson": "x"}, req)
        with self.assertRaises(AssertionError):
            host_answer.check({"targets": {"ust10y": {"m0_after": 0.5, "weight": 0.0}}, "lesson": "x"}, req,
                              require_roles=True)


class PreparePit(unittest.TestCase):
    def test_parsers_with_fake_get(self):
        from historical_sim import prepare_pit
        treasury_csv = ("Date,1 Mo,3 Mo,2 Yr,10 Yr,30 Yr\n09/01/2005,3.3,3.5,3.9,4.1,\n").encode()
        effr = json.dumps({"refRates": [{"effectiveDate": "2005-09-02", "type": "EFFR", "percentRate": 3.5,
                                         "targetRateFrom": 3.5, "revisionIndicator": ""}]}).encode()
        cot = json.dumps([{"report_date_as_yyyy_mm_dd": "2006-06-13T00:00:00.000", "cftc_contract_market_code": "043602",
                           "open_interest_all": "1000", "lev_money_positions_long": "300",
                           "lev_money_positions_short": "100", "asset_mgr_positions_long": "50",
                           "asset_mgr_positions_short": "150"}]).encode()
        ecb = (b'<?xml version="1.0"?><gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" '
               b'xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube><Cube time="2005-09-01">'
               b'<Cube currency="USD" rate="1.25"/><Cube currency="JPY" rate="137.5"/><Cube currency="GBP" rate="0.68"/>'
               b'<Cube currency="CHF" rate="1.55"/></Cube></Cube></gesmes:Envelope>')

        def get(url, timeout=0):
            if "treasury" in url:
                return treasury_csv if "2005" in url else b""
            if "newyorkfed" in url:
                return effr if "2005" in url else json.dumps({"refRates": []}).encode()
            if "cftc" in url:
                return cot
            return ecb
        with tempfile.TemporaryDirectory() as td:
            rep = prepare_pit.build(Path(td), get=get)
            doc = json.loads((Path(td) / "agg" / "pit_ext.json").read_text())
        s = doc["series"]
        self.assertEqual(s["ust2y"][0]["pub"], "2005-09-02T04:00:00Z")   # next day 00:00 New York
        self.assertNotIn("ust30y", s)                                     # blank cell -> absent, not zero
        self.assertEqual(s["effr"][0]["pub"], "2005-09-06T13:30:00Z")     # Labor Day skipped: Tue 09:30 New York
        self.assertEqual(s["cot_ust_10y_lev_pct_oi"][0]["value"], 20.0)
        self.assertEqual(s["cot_ust_10y_lev_pct_oi"][0]["pub"], "2006-06-16T19:30:00Z")  # Friday 15:30 EDT
        self.assertAlmostEqual(s["usdjpy"][0]["value"], 110.0)
        self.assertAlmostEqual(s["gbpusd"][0]["value"], round(1.25 / 0.68, 6))
        self.assertTrue(all(v.get("ok") for v in rep["report"].values() if isinstance(v, dict)))

    def test_calendar_is_conservative(self):
        from historical_sim.us_calendar import cot_release, nyfed_rate_pub
        self.assertEqual(cot_release(date(2006, 6, 13)), "2006-06-16T19:30:00Z")
        self.assertEqual(cot_release(date(2026, 11, 24)), "2026-11-30T20:30:00Z")   # Thanksgiving -> Monday
        self.assertEqual(cot_release(date(2026, 6, 16)), "2026-06-22T19:30:00Z")    # Juneteenth Friday -> Monday
        self.assertEqual(cot_release(date(2019, 1, 22)), "2019-02-15T20:30:00Z")    # 2018-19 catch-up table
        self.assertEqual(cot_release(date(2025, 10, 28)), "2025-12-05T20:30:00Z")   # 2025 catch-up table
        self.assertEqual(cot_release(date(2013, 10, 8)), "2013-11-15T20:30:00Z")    # 2013 conservative placement
        self.assertEqual(nyfed_rate_pub("2008-10-10"), "2008-10-14T13:30:00Z")      # Columbus Day skipped
        self.assertEqual(nyfed_rate_pub("2005-09-02"), "2005-09-06T13:30:00Z")

    def test_refuses_other_hosts(self):
        from historical_sim import prepare_pit
        with self.assertRaises(RuntimeError):
            prepare_pit._get("https://fred.stlouisfed.org/x")


class Expertise(unittest.TestCase):
    def test_inject_carries_packet_v2_section(self):
        from historical_sim.inject_role_expertise import PACKET_V2, packet_v2_section
        for r in ("QNT", "MAC", "ADV", "JUI", "RSK", "EXE"):
            self.assertIn("Packet v2 (D-141", packet_v2_section(r))
            self.assertIn(PACKET_V2[r], packet_v2_section(r))

    def test_dreaming_reads_hist_lessons_read_only(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import dac_dreaming
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "lessons.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in (
                {"record_type": "day", "day": "2005-09-01", "fan_in": {"status": "DEGRADED", "reasons": ["roles_missing"]},
                 "gaps": ["gdelt:ABSENT"], "settled": []},
                {"record_type": "consolidated", "lesson": "cal line"})) + "\n")
            before = p.read_bytes()
            lines = dac_dreaming.hist_sim_section(p)
            self.assertEqual(p.read_bytes(), before)
        text = "\n".join(lines)
        self.assertIn("roles_missing", text)
        self.assertIn("gdelt:ABSENT", text)
        self.assertIn("cal line", text)


if __name__ == "__main__":
    unittest.main()
