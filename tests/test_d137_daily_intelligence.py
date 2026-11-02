"""D-137: daily intelligence hardening (X drop assembly and staleness, GDELT stale cache, packet source coverage)."""
import json
import tempfile
import unittest
from pathlib import Path

from agent.adapters import x_narrative as XN
from agent.daily.free_evidence import latest_gdelt_cache, save_gdelt_cache
from tests.test_daily_free_evidence import GDELT_BODY

COUNTS = {"data": [{"start": f"2026-10-{d:02d}T00:00:00.000Z", "end": f"2026-10-{d + 1:02d}T00:00:00.000Z",
                    "tweet_count": 100 * d} for d in range(23, 30)]}
NEWS = {"data": [{"id": "9", "name": "Story", "url": "https://x.com/i/trending/9", "updated_at": "2026-10-29T08:00:00Z",
                  "summary": "AI text", "hook": "AI hook", "disclaimer": "may be wrong", "category": "News"}]}


class XDropAssembly(unittest.TestCase):
    def test_assemble_keeps_counts_and_story_ids_only(self):
        drop = XN.assemble_drop({"ecb": COUNTS, "fed": COUNTS["data"]}, [("ECB rate decision", NEWS)],
                                "2026-10-30T08:55:00Z")
        self.assertEqual(XN.validate_drop(drop), [])
        self.assertEqual(drop["topics"]["ecb"]["query"], XN.TOPICS["ecb"])
        self.assertEqual(len(drop["topics"]["fed"]["counts"]), 7)
        text = json.dumps(drop)
        for banned in ("AI text", "AI hook", "may be wrong"):
            self.assertNotIn(banned, text)
        self.assertEqual(drop["news"][0]["id"], "9")

    def test_unknown_topic_is_refused(self):
        with self.assertRaises(ValueError):
            XN.assemble_drop({"crypto": COUNTS}, [], "2026-10-30T08:55:00Z")

    def test_stale_drop_is_used_and_labelled(self):
        drop = XN.assemble_drop({"ecb": COUNTS}, [], "2026-10-30T08:55:00Z")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "2026-10-30").mkdir()
            (Path(d) / "2026-10-30" / "drop_20261030T085500Z.json").write_text(json.dumps(drop))
            same, _ = XN.latest_drop("2026-11-02", "2026-11-02T09:30:00Z", root=Path(d))
            self.assertIsNone(same)
            got, _ = XN.latest_drop("2026-11-02", "2026-11-02T09:30:00Z", root=Path(d), lookback_days=3)
            self.assertEqual(got["_stale_days"], 3)
            outs, blk = XN.outputs(got, "2026-11-02T09:30:00Z")
            self.assertEqual(blk["stale_days"], 3)
            self.assertTrue(all(o["meta"]["is_probability"] is False for o in outs))
            self.assertIsNone(XN.latest_drop("2026-11-03", "2026-11-03T09:30:00Z", root=Path(d), lookback_days=3)[0])
            st = XN.drop_status("2026-11-02", "2026-11-02T09:30:00Z", root=Path(d))
            self.assertEqual(st["status"], "degraded")

    def test_drop_after_cutoff_is_never_used(self):
        drop = XN.assemble_drop({"ecb": COUNTS}, [], "2026-11-02T10:00:00Z")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "2026-11-02").mkdir()
            (Path(d) / "2026-11-02" / "drop_20261102T100000Z.json").write_text(json.dumps(drop))
            self.assertIsNone(XN.latest_drop("2026-11-02", "2026-11-02T09:30:00Z", root=Path(d), lookback_days=3)[0])


class GdeltStaleCache(unittest.TestCase):
    def test_previous_day_cache_is_found_with_its_age(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            save_gdelt_cache(base, "2026-10-30", "u", GDELT_BODY, "2026-10-30T09:10:00+00:00")
            self.assertIsNone(latest_gdelt_cache(base, "2026-11-02", "2026-11-02T09:30:00+00:00"))
            got = latest_gdelt_cache(base, "2026-11-02", "2026-11-02T09:30:00+00:00", lookback_days=3)
            self.assertEqual(got["stale_days"], 3)
            self.assertEqual(got["cache_day"], "2026-10-30")
            self.assertIsNone(latest_gdelt_cache(base, "2026-11-03", "2026-11-03T09:30:00+00:00", lookback_days=3))



class BeaCalendar(unittest.TestCase):
    """D-139: BEA release calendar collector, packet section, and upcoming-event selection."""

    ICS = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nX-WR-TIMEZONE:America/New_York\r\n"
           "BEGIN:VEVENT\r\nSUMMARY:GDP (Advance Estimate)\\, 3rd Quarter 2026\r\nDTSTART;VALUE=DATE-TIME:20261029T123000Z\r\n"
           "UID:a1\r\nEND:VEVENT\r\n"
           "BEGIN:VEVENT\r\nSUMMARY:Outdoor Recreation\r\nDTSTART;VALUE=DATE-TIME:20261118T150000Z\r\nUID:a2\r\nEND:VEVENT\r\n"
           "BEGIN:VEVENT\r\nSUMMARY:Personal Income and Outlays\\, October 2026\r\nDTSTART;VALUE=DATE-TIME:20261126T133000Z\r\n"
           "UID:a3\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")

    def test_parse_and_policy(self):
        from agent.collectors.ics import parse_events, to_time
        from agent.collectors.policy import POLICIES
        from agent.collectors.registry import ADAPTERS
        evs = parse_events(self.ICS)
        self.assertEqual(len(evs), 3)
        self.assertEqual(to_time(evs[0].get("DTSTART")), ("2026-10-29T12:30:00+00:00", "datetime_utc"))
        self.assertIn("bea_release_calendar", ADAPTERS)
        pol = POLICIES["bea_release_calendar"] if isinstance(POLICIES, dict) else \
            next(p for p in POLICIES if p.source_id == "bea_release_calendar")
        self.assertEqual(pol.status, "permitted")
        self.assertEqual(pol.allowed_hosts, ("www.bea.gov",))

    def test_packet_section_and_upcoming_major(self):
        from agent.daily.macro_extras import upcoming_events
        from agent.debate.day_packet import calendar_block
        rows = [{"record_key": u, "payload": {"uid": u, "summary": s, "start": t}} for u, s, t in (
            ("a1", "GDP (Advance Estimate), 3rd Quarter 2026", "2026-10-29T12:30:00+00:00"),
            ("a2", "Outdoor Recreation", "2026-11-18T15:00:00+00:00"),
            ("a3", "Personal Income and Outlays, October 2026", "2026-11-20T13:30:00+00:00"))]
        cal = calendar_block("2026-11-02", {"bea_release_calendar": rows})
        self.assertEqual(cal["bea"]["status"], "ok")
        self.assertEqual(len(cal["bea"]["events"]), 3)
        self.assertEqual(cal["bea_ics"]["status"], "see calendar.bea")
        up = [e["event"] for e in upcoming_events(cal, "2026-11-02T09:00:00+00:00", horizon_days=30)]
        self.assertIn("BEA Personal Income and Outlays, October 2026", up)
        self.assertNotIn("BEA Outdoor Recreation", up)
        self.assertEqual(calendar_block("2026-11-02", {})["bea_ics"]["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()


class FanInMatchesTheLiveDacLayout(unittest.TestCase):
    """D-138: the fan-in reads the per-thesis files the live DAC writes, derives the drops manifest, reports coverage."""
    DAY = Path(__file__).resolve().parents[1] / "debate" / "2026-11-02"

    def setUp(self):
        if not (self.DAY / "90_veredicto.json").exists():
            self.skipTest("DAC day folder 2026-11-02 not in this tree")
        import shutil
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "2026-11-02"
        shutil.copytree(self.DAY, self.root,
                        ignore=shutil.ignore_patterns("status.json", "DEGRADED_REASON.txt", "READY_TO_CLOSE"))

    def tearDown(self):
        import shutil
        shutil.rmtree(getattr(self, "tmp", ""), ignore_errors=True)

    def test_live_day_is_complete_and_reports_coverage(self):
        from agent.debate.fan_in import assess
        res = assess(self.root)
        self.assertEqual(res["status"], "COMPLETE", res["reasons"])
        cov = res["coverage"]
        self.assertIn("polymarket", cov["per_thesis"]["MAC"]["cited"])
        self.assertIn("cftc_tff", cov["per_thesis"]["QNT"]["uncited_available"])
        self.assertNotIn("x_narrative", cov["available"])        # explicit gap on 2 Nov, not "available"

    def test_missing_adv_critique_of_one_thesis_degrades(self):
        from agent.debate.fan_in import assess
        for p in self.root.glob("20_critica_ADV_QNT*.json"):
            p.unlink()
        res = assess(self.root)
        self.assertEqual(res["status"], "DEGRADED")
        self.assertTrue(any("ADV critique of QNT" in r for r in res["reasons"]), res["reasons"])

    def test_derived_drops_mark_a_silent_missing_block(self):
        from agent.debate.coverage import derive_drops
        pk = json.loads((self.root / "00_pacote.json").read_text())
        drops = {d["id"]: d["status"] for d in derive_drops(pk)}
        self.assertEqual(drops["x_narrative"], "explicit_gap")
        self.assertEqual(drops["polymarket"], "ok")
        pk["gaps"] = [g for g in pk["gaps"] if not g.startswith("x_narrative:")]
        self.assertEqual({d["id"]: d["status"] for d in derive_drops(pk)}["x_narrative"], "missing")

    def test_close_appends_the_veredicto_fingerprint_once(self):
        from agent.debate.fan_in import close_day
        (self.root / "ledger.jsonl").unlink(missing_ok=True)
        first = close_day(self.root)
        self.assertEqual(first["session_log"]["status"], "appended")
        again = close_day(self.root)
        self.assertEqual(again["session_log"]["status"], "noop")
        ver = self.root / "90_veredicto.json"
        doc = json.loads(ver.read_text())
        doc["note_changed_after_close"] = True
        ver.write_text(json.dumps(doc))
        self.assertEqual(close_day(self.root)["session_log"]["status"], "conflict")
        self.assertEqual(len((self.root / "ledger.jsonl").read_text().splitlines()), 1)

    def test_orders_intent_without_protocol_means_002(self):
        from agent.debate.contracts import SchemaError, validate_orders_intent
        doc = json.loads((self.root / "orders_intent.json").read_text())
        doc.pop("protocol", None)
        validate_orders_intent(doc)
        doc["protocol"] = "ALPACA-PAPER-001"
        with self.assertRaises(SchemaError):
            validate_orders_intent(doc)
