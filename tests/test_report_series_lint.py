"""Report lint: horizon labels and a summarised IEX series. Offline."""
import unittest

from agent.adapters.cftc_tff import latest_visible, tool_rows as cot_rows
from agent.adapters.polymarket import select_events, tool_rows as odds_rows
from agent.agents.report import RefState, cited, fmt_series
from agent.agents.tools import ToolOutput
from agent.citations import cite_numbers, lint
from agent.debate.day_packet import build_day_packet
from agent.prices.iex_hist import forward_gap


class HorizonAndSeriesLint(unittest.TestCase):
    def test_horizon_tokens_are_exempt_and_h15_is_cited(self):
        refs = {"[T1]": {"id": "x", "description": "x"}}
        self.assertEqual(lint("windows 5d and 3m and 1w", refs), [])
        self.assertTrue(lint("NY Fed H.15 print", refs))
        cited_line = cite_numbers("NY Fed H.15 5d versus 3m print", "[T1]")
        self.assertEqual(lint(cited_line, refs), [])
        self.assertIn("15 [T1]", cited_line)
        self.assertIn("5d", cited_line)
        self.assertIn("3m", cited_line)

    def test_forward_tenor_pair_labels_are_exempt(self):
        # D-149: 2026-11-03 report failed on "simple forward 3m6m" / "6m12m" / "1y2y" inside Values blocks.
        refs = {"[T1]": {"id": "x", "description": "x"}}
        line = cite_numbers("H.15 simple forward 3m6m minus midpoint: 46.5; 6m12m: 59.5; 1y2y: 88.5; 1y-EFFR: -8.0", "[T1]")
        self.assertEqual(lint(line, refs), [], line)
        self.assertNotIn("3m6m [T1]", line)
        self.assertIn("46.5 [T1]", line)
        # a bare number glued to a letter is still not exempt
        self.assertTrue(lint("forward 3x6 print", refs))

    def test_series_summary_does_not_dump_the_path(self):
        rows = [{"session": f"2026-09-{d:02d}", "close": 400 + d} for d in range(1, 29)]
        text = fmt_series(rows)
        self.assertIn("28 points", text)
        self.assertIn("2026-09-01", text)
        self.assertIn("2026-09-28", text)
        self.assertIn("last 428", text)
        self.assertNotIn("401", text)
        self.assertNotIn("410", text)
        tool = ToolOutput("T:price:series:iex:SPY", "market_price", "NY Fed H.15 5d versus 3m",
                          rows, "series", [], ["iex_hist"], "2026-09-29T04:00:00+00:00")
        state = RefState()
        line = cited(tool, state)
        self.assertEqual(lint(line + "\n", state.refs), [], line)
        self.assertNotIn("401", line)
        self.assertIn("[T1]", line)

    def test_unpublished_newest_session_is_pending_not_error(self):
        # D-149: on 2026-11-03 at 07:34 Lisbon IEX had not uploaded 2026-11-02 yet; that is a lag, not a failure.
        from unittest import mock
        from agent.prices import iex_hist as IH
        with mock.patch.object(IH, "cached_days", return_value=["2026-10-29"]), \
             mock.patch.object(IH, "index", return_value={}), \
             mock.patch.object(IH, "available_days", return_value=["2026-10-29", "2026-10-30"]), \
             mock.patch.object(IH, "build_day", return_value=None):
            doc = IH.ensure_recent("2026-11-03", fetch=True)
        self.assertEqual(doc["built"], ["2026-10-30"])
        self.assertEqual(doc["errors"], [])
        self.assertEqual(len(doc["pending"]), 1)
        self.assertTrue(doc["pending"][0].startswith("2026-11-02"))
        with mock.patch.object(IH, "cached_days", return_value=["2026-10-28"]), \
             mock.patch.object(IH, "index", return_value={}), \
             mock.patch.object(IH, "available_days", return_value=["2026-10-28", "2026-10-30"]), \
             mock.patch.object(IH, "build_day", return_value=None):
            doc = IH.ensure_recent("2026-11-03", fetch=True)
        self.assertTrue(any(e.startswith("2026-10-29") for e in doc["errors"]))

    def test_forward_gap_stops_at_the_last_weekday_and_does_not_backfill(self):
        self.assertEqual(forward_gap("2026-11-02", ["2026-10-27"]), ["2026-10-28", "2026-10-29", "2026-10-30"])
        self.assertEqual(forward_gap("2026-11-02", []), [])
        self.assertEqual(forward_gap("2026-10-27", ["2026-10-27"]), [])


class PacketSources(unittest.TestCase):
    def test_polymarket_normalises_and_drops_a_wide_spread(self):
        payload = {"events": [{
            "title": "Fed Decision in December?",
            "endDate": "2026-12-10T00:00:00Z",
            "markets": [
                {"question": "Will the Fed decrease interest rates by 25 bps after the December 2026 meeting?",
                 "bestBid": 0.40, "bestAsk": 0.44, "liquidity": 12000},
                {"question": "Will the Fed decrease interest rates by 50+ bps after the December 2026 meeting?",
                 "bestBid": 0.01, "bestAsk": 0.20, "liquidity": 8000},
            ],
        }, {"title": "Some other market", "markets": []}]}
        chosen = select_events(payload, "fed")
        self.assertEqual(len(chosen), 1)
        self.assertEqual(chosen[0]["month"], "2026-12")
        buckets = {b["bucket"]: b for b in chosen[0]["buckets"]}
        self.assertIn("down_25", buckets)
        self.assertNotIn("down_50", buckets)
        self.assertAlmostEqual(buckets["down_25"]["weight"], 1.0)
        rows = odds_rows(chosen[0], "2026-11-02T08:00:00+00:00")
        self.assertTrue(all(r["meta"]["is_probability"] is False for r in rows))
        self.assertTrue(any(r["output_id"].endswith(":expected_change_bp") for r in rows))

    def test_cftc_row_is_hidden_until_the_release_and_lands_in_the_packet(self):
        rows = []
        for day, net in (("2026-10-20", 10), ("2026-10-27", 14)):
            rows.append({
                "cftc_contract_market_code": "043602",
                "market_and_exchange_names": "10-YEAR U.S. TREASURY NOTES - CHICAGO BOARD OF TRADE",
                "report_date_as_yyyy_mm_dd": day,
                "open_interest_all": "100",
                "lev_money_positions_long": str(50 + net),
                "lev_money_positions_short": "50",
            })
        early = latest_visible(rows, "2026-10-21T12:00:00+00:00")
        self.assertEqual(early, [])
        late = latest_visible(rows, "2026-11-02T08:00:00+00:00")
        self.assertEqual(len(late), 1)
        self.assertEqual(late[0]["lev_net"], 14)
        self.assertEqual(late[0]["change_1w"], 4)
        outputs = cot_rows(late)
        bundle = {"tool_outputs": outputs, "evidence": []}
        packet = build_day_packet({"as_of": "2026-11-02", "information_cutoff": "2026-11-02T08:00:00+00:00",
                                   "free_evidence": {}}, bundle)
        self.assertTrue(packet["evidence_keys"]["positioning"])
        self.assertEqual(packet["evidence_keys"]["policy_odds"], [])
        self.assertTrue(packet["positioning"][0]["meta"]["descriptive_only"])
        self.assertTrue(packet["positioning"][0]["output_id"].startswith("T:positioning:cftc_tff:"))
