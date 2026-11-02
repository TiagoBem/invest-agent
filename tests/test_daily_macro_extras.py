"""r3 packet depth (28 Oct 2026 r2 dual abstain): macro vehicles, rvol/ATR, EX-99.1 facts, Fed/ECB policy, BLS prints,
learning_meta. No network."""
import json
import math
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from agent.collectors.sec_8k import fact_sentences, numeric_facts
from agent.daily import macro_extras as X
from agent.daily.bundle import _apply_free
from agent.daily.free_evidence import MACRO_VEHICLE_SYMBOLS, _fed_slug, collect_live, iex_series
from agent.debate.day_packet import build_day_packet
from tests.helpers import TempBase

CUT = "2026-10-28T12:00:00+00:00"
GDELT_BODY = json.dumps({"articles": [{"url": "https://a.example/x", "title": "t", "seendate": "20261027T120000Z",
                                       "domain": "a.example", "language": "English", "sourcecountry": "US"}]}).encode()


def _weekdays(n, end):
    d, out = date.fromisoformat(end), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return sorted(out)


def _bars(day):
    i = int(day.replace("-", "")) % 7
    return {s: {"close": 100.0 + i + k, "high": 101.0 + i + k, "low": 99.0 + i + k, "trades": 5}
            for k, s in enumerate(("SPY",) + MACRO_VEHICLE_SYMBOLS)}


SEC_ROW = {"adapter_version": "2", "collected_at_utc": "2026-10-28T11:00:00+00:00", "payload": {
    "accession": "0000906163-26-000099", "cik": 906163, "company": "NVR INC", "tickers": ["NVR"],
    "accepted_utc": "2026-10-22T16:07:27+00:00", "ex99_url": "https://www.sec.gov/x.htm", "ex99_sha256": "ab",
    "fiscal_period": "Q3", "headline": "NVR, INC. ANNOUNCES THIRD QUARTER RESULTS", "guidance_sentences": [],
    "fact_sentences": ["Consolidated revenues for the third quarter of 2026 totaled $2.40 billion."],
    "numeric_facts": [{"metric": "revenue", "value_usd": 2.4e9, "sentence_idx": 0, "match": "totaled $2.40 billion",
                       "scope": "headline"}]}}
CAL = {"earnings_8k": {"status": "ok", "events": [{"accession": "0000906163-26-000099", "tickers": ["NVR"]},
                                                  {"accession": "0000000000-26-000001", "tickers": ["ZZZ"]}]},
       "meetings": [{"source_id": "fomc_public_schedule", "summary": "FOMC policy decision", "start": "2026-10-28T18:00:00+00:00"},
                    {"source_id": "ecb_public_schedule", "summary": "ECB monetary policy decision", "start": "2026-10-29T13:15:00+00:00"}],
       "bls": {"status": "ok", "events": [{"summary": "Employment Cost Index", "start": "2026-10-30T12:30:00+00:00"},
                                          {"summary": "Consumer Expenditures", "start": "2026-10-29T14:00:00+00:00"}]}}


class Vehicles(unittest.TestCase):
    def test_constant_names_the_mac_gap_symbols(self):
        self.assertEqual(set(MACRO_VEHICLE_SYMBOLS), {"TLT", "IEF", "FXE", "UUP"})

    def test_collect_live_always_adds_macro_vehicles_with_series_and_rvol(self):
        sessions = _weekdays(60, "2026-10-27")

        def fetcher(url, headers=None, **kw):
            return type("R", (), {"status": "ok", "body": GDELT_BODY})()

        with TempBase() as base, mock.patch("agent.daily.free_evidence._try_alpaca_creds", side_effect=RuntimeError):
            fe = collect_live(base, "2026-10-28", fetcher, CUT, iex_days=lambda: sessions, iex_load=_bars,
                              holdings={"portfolio_id": "P", "source": "broker_ledger", "cash": 1.0,
                                        "positions": [{"symbol": "SPY", "qty": 1.0, "avg_cost": 1.0}]},
                              fed_loader=lambda c: ([], []), store_rows={"sec_edgar": [], "fed_press_rss": [], "ecb_press_rss": []},
                              gdelt_sleep=lambda s: None)
        syms = {r["symbol"] for r in fe["price_series"]}
        self.assertTrue(set(MACRO_VEHICLE_SYMBOLS) <= syms)
        self.assertTrue(all(len(r["closes"]) == 60 for r in fe["price_series"]))
        keys = {o["output_id"] for o in fe["extra_outputs"]}
        for s in MACRO_VEHICLE_SYMBOLS:
            self.assertIn(f"T:price:rvol20:iex:{s}", keys)
            self.assertIn(f"T:price:atr20:iex:{s}", keys)
        v = fe["vehicles"]
        self.assertEqual(v["session"]["phase"], "pre_market")       # 12:00 UTC = 08:00 New York (EDT until 1 Nov)
        self.assertEqual(v["next_event"]["source_id"], "fomc_public_schedule")
        self.assertEqual(v["minutes_to_next_event"], 360)
        self.assertIn("fed: policy odds unavailable (licence)", fe["gaps"])
        outs, ev, _cat = _apply_free(fe, CUT)
        pkt = build_day_packet({"as_of": "2026-10-28", "free_evidence": fe}, {"tool_outputs": outs, "evidence": ev})
        self.assertIn("T:price:series:iex:TLT", pkt["evidence_keys"]["price_series"])
        self.assertIn("T:price:rvol20:iex:UUP", pkt["evidence_keys"]["vehicle_stats"])
        self.assertTrue(pkt["learning_meta"]["label"].startswith("learning_meta (NOT evidence"))

    def test_realised_stats_math(self):
        rows = [{"session": f"d{i}", "close": 100 * math.exp(0.01 * (i % 2)), "high": 102.0, "low": 98.0} for i in range(21)]
        st = X.realised_stats(rows)
        self.assertAlmostEqual(st["rvol_daily"], 0.01 * math.sqrt(20 / 19) * 1.0, places=4)
        self.assertGreater(st["atr"], 3.9)
        self.assertIsNone(X.realised_stats(rows[:20]))

    def test_series_rows_keep_high_low(self):
        by = iex_series(["TLT"], ["2026-10-27"], lambda d: {"TLT": {"close": 1.0, "high": 2.0, "low": 0.5}})
        self.assertEqual(by["TLT"][0]["high"], 2.0)


class Ex99(unittest.TestCase):
    def test_ex99_block_packages_numeric_facts_and_gaps_missing(self):
        ev, outs, gaps = X.ex99_block(CAL, [SEC_ROW], CUT)
        self.assertEqual(ev[0]["evidence_id"], "E:sec:8k:ex99:0000906163-26-000099")
        self.assertEqual(ev[0]["sources"], ["sec_edgar"])
        rev = next(o for o in outs if o["output_id"].endswith(":revenue"))
        self.assertEqual(rev["value"], 2.4e9)
        self.assertTrue(any("0000000000-26-000001" in g for g in gaps))

    def test_parser_reads_revenue_and_eps(self):
        text = ("Chemed Reports Third-Quarter 2026 Results\nRevenue increased 10.6% to $690.9 million\n"
                "GAAP Diluted Earnings-per-Share (EPS) of $5.45, an increase of 22.2%\n"
                "Roto-Rooter segment revenue of $233.5 million")
        f = {x["metric"]: x for x in numeric_facts(fact_sentences(text))}
        self.assertEqual(f["revenue"]["value_usd"], 690.9e6)
        self.assertEqual(f["diluted_eps"]["value_usd"], 5.45)
        self.assertEqual(numeric_facts(["Subscription revenue of $125.5 million"])[0]["scope"], "sub_line")
        self.assertEqual(numeric_facts(["GAAP diluted loss per share of $(0.14) for the quarter"])[0]["value_usd"], -0.14)


class FedEcb(unittest.TestCase):
    def test_before_release_is_pending_and_odds_are_a_gap(self):
        fed_rows = [{"payload": {"title": "Federal Reserve issues FOMC statement", "link": "https://x/m", "published": "2026-09-16T18:00:00+00:00"}},
                    {"payload": {"title": "Board approves application", "link": "https://x/a", "published": "2026-10-16T15:00:00+00:00"}}]
        blk, _ = X.fed_policy_block(CAL, fed_rows, [{"output_id": "T:rates:fed_h15:RIFSPFF:2026-10-26", "value": 3.88}], CUT,
                                    fetcher=lambda *a, **k: self.fail("no fetch before release"))
        self.assertEqual(blk["statement_hook"]["status"], "pending_release")
        self.assertTrue(blk["statement_hook"]["statement_url"].endswith("monetary20261028a.htm"))
        self.assertEqual([i["title"] for i in blk["latest_fomc_press"]], ["Federal Reserve issues FOMC statement"])
        self.assertEqual(blk["effr_level_key"], "T:rates:fed_h15:RIFSPFF:2026-10-26")
        self.assertIsNone(blk["policy_odds"])
        self.assertIn(X.FED_ODDS_GAP, blk["gaps"])

    def test_after_release_fetches_statement(self):
        body = b"<p>The Committee decided to maintain the target range for the federal funds rate at 3-3/4 to 4 percent.</p>"
        got = type("R", (), {"status": "ok", "body": body, "sha256": "h"})()
        blk, _ = X.fed_policy_block(CAL, [], [], "2026-10-28T18:05:00+00:00", fetcher=lambda u, **k: got)
        self.assertEqual(blk["statement_hook"]["status"], "fetched")
        self.assertIn("target range", blk["statement_hook"]["statement"]["sentences"][0])

    def test_ecb_block(self):
        rows = [{"payload": {"title": "Monetary policy decisions", "link": "https://e/1", "published": "2026-09-10T12:15:00+00:00"}}]
        b = X.ecb_policy_block(CAL, rows, CUT)
        self.assertEqual(b["latest_policy_press"][0]["link"], "https://e/1")
        self.assertEqual(b["next_meeting"]["start"], "2026-10-29T13:15:00+00:00")


class Bls(unittest.TestCase):
    def test_prints_and_revisions(self):
        def body(v):
            return json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [
                {"seriesID": "CES0000000001", "data": [{"year": "2026", "period": "M09", "value": str(v), "footnotes": [{"code": "P"}]},
                                                       {"year": "2026", "period": "M08", "value": "159000", "footnotes": [{}]}]},
                {"seriesID": "CUSR0000SA0", "data": [{"year": "2026", "period": "M09", "value": "330.0", "footnotes": []},
                                                     {"year": "2026", "period": "M08", "value": "329.0", "footnotes": []},
                                                     {"year": "2025", "period": "M09", "value": "320.0", "footnotes": []}]}]}}).encode()
        with tempfile.TemporaryDirectory() as d:
            blk, outs, gaps = X.load_bls("2026-10-27", CUT, fetch=lambda y: (body(159100), "v2"), vintage_dir=Path(d),
                                         studies_seed=None)
            self.assertTrue(any("no earlier stored vintage" in g for g in gaps))
            self.assertTrue((Path(d) / "2026-10-27.json").exists() and (Path(d) / "2026-10-27.meta.json").exists())
            blk, outs, gaps = X.load_bls("2026-10-28", CUT, fetch=lambda y: (body(159150), "v2"), vintage_dir=Path(d))
        o = {x["output_id"]: x for x in outs}
        self.assertEqual(o["T:macro:bls:CES0000000001:2026-09"]["meta"]["mom_change"], 150.0)
        self.assertEqual(o["T:macro:bls:rev:CES0000000001:2026-09"]["value"], 50.0)
        self.assertAlmostEqual(o["T:macro:bls:CUSR0000SA0:2026-09"]["meta"]["yoy_pct"], 3.125, places=3)
        self.assertEqual(blk["revision_baseline_vintage"], "2026-10-27")


class FedSlug(unittest.TestCase):
    def test_h10_ids_unique(self):
        names = ["RXI$US_N.B.EU", "RXI$US_N.B.UK", "RXI_N.B.JA", "RXI_N.B.CA", "RIFSPFF_N.B"]
        slugs = [_fed_slug(n) for n in names]
        self.assertEqual(len(set(slugs)), len(slugs))
        self.assertEqual(_fed_slug("RIFSPFF_N.B"), "RIFSPFF")


class StatementBodyTests(unittest.TestCase):
    def test_body_anchor_initials_and_facts(self):
        from agent.daily.macro_extras import statement_text_sentences, statement_facts
        html = (b"<div>Main Menu About the Fed. Inflation nav text.</div><p>The Federal Open Market Committee approved the "
                b"following statement for release by a 10 - 2 vote:</p><p>The Committee decided to maintain the target range "
                b"for the federal funds rate at 3-3/4 to 4 percent, in support of the mandate. Inflation remains elevated.</p>"
                b"<p>Voting against the monetary policy action were Lisa D. Cook and Beth M. Hammack, who preferred to raise "
                b"the target range for the federal funds rate by 1/4 percentage point at this meeting.</p>"
                b"<p>For media inquiries, please email.</p>")
        s = statement_text_sentences(html)
        self.assertTrue(s[0].startswith("The Committee decided to maintain"))
        self.assertEqual(len(s), 3)
        f = statement_facts(s)
        self.assertEqual((f["decision"], f["target_range_text"], f["dissent_direction"]), ("hold", "3-3/4 to 4 percent", "hawkish"))


if __name__ == "__main__":
    unittest.main()
