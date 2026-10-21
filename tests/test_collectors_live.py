"""LIVE tests for agent.collectors: one real fetch per adapter. Opt-in only (INVEST_AGENT_LIVE_TESTS=1) so the default
suite stays offline and never adds traffic during unattended runs. SEC/BLS need SEC_CONTACT_EMAIL (box env file)."""
import os
import tempfile
import unittest
from pathlib import Path

from agent.collectors import policy as P
from agent.collectors.base import RobotsRefused
from agent.collectors.registry import ADAPTERS
from agent.collectors.store import VintageStore

LIVE = os.environ.get("INVEST_AGENT_LIVE_TESTS") == "1"


@unittest.skipUnless(LIVE, "live network tests are opt-in (INVEST_AGENT_LIVE_TESTS=1)")
class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from agent.common import settings
        settings.load(("SEC_CONTACT_EMAIL",))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = VintageStore(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_adapter(self, name, **kw):
        s = ADAPTERS[name](store=self.store).run(**kw)
        print(f"\nLIVE {name}: new={s['new']} seen={s['records_seen']} rejected={s['rejected']} "
              f"requests={s['requests_sent']} robots={[r['result'] for r in s['robots']]}")
        self.assertGreater(s["records_seen"], 0)
        self.assertEqual(s["rejected"], 0, s["rejected_detail"])
        return s

    def test_sec_8k_item_202(self):
        self.run_adapter("sec_8k_earnings", ciks=[320193], since="2026-01-01", limit_per_cik=1)
        p = self.store.records("sec_edgar")[-1]["payload"]
        self.assertTrue(p["accepted_utc"].endswith("+00:00") and p["ex99_url"])

    def test_ecb(self):
        self.run_adapter("ecb_press_rss")

    def test_fed(self):
        self.run_adapter("fed_press_rss")

    def test_boe(self):
        self.run_adapter("boe_news_rss")

    def test_bls_calendar(self):
        self.run_adapter("bls_release_calendar")

    def test_eurostat_calendar(self):
        try:
            self.run_adapter("eurostat_release_calendar")
        except RobotsRefused as e:            # ec.europa.eu robots.txt unavailable -> fail closed (expected behaviour)
            print(f"\nLIVE eurostat_release_calendar: REFUSED by robots gate: {e}")
            self.skipTest(f"robots gate refused (fail-closed): {e}")

    def test_ir_rss_refused(self):
        with self.assertRaises(P.PolicyRefused):
            ADAPTERS["ir_rss"](store=self.store).run(feeds=["https://investors.paycom.com/rss/pressrelease.aspx"])
