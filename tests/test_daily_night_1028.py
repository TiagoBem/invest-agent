"""28 Oct 2026 night: Polymarket odds proxy (D-120), CFTC TFF (D-121), X narrative drop (D-122), EX-99 v3 parse,
cover-page ticker fallback, H.15 staleness refetch. Offline only."""
import json, tempfile, unittest
from datetime import date
from pathlib import Path
from unittest import mock

from agent.adapters import cftc_tff as CT, polymarket as PM, x_narrative as XN
from agent.collectors import sec_8k as S
from agent.daily import free_evidence as FE

EVENT = {"events": [{"id": "1", "slug": "fed-dec", "title": "Fed Decision in December?", "endDate": "2026-12-10T04:59:00Z",
                     "closed": False, "volume": 1e6, "markets": [
    {"id": "a", "groupItemTitle": "25 bps decrease", "bestBid": "0.01", "bestAsk": "0.02", "liquidityNum": 9e4},
    {"id": "b", "groupItemTitle": "No change", "bestBid": "0.17", "bestAsk": "0.18", "liquidityNum": 9e4},
    {"id": "c", "groupItemTitle": "25 bps increase", "bestBid": "0.78", "bestAsk": "0.80", "liquidityNum": 9e4},
    {"id": "d", "groupItemTitle": "50+ bps increase", "bestBid": None, "bestAsk": "0.004", "liquidityNum": 100}]},
    {"id": "2", "slug": "ecb-oct", "title": "ECB Interest Rates: October 2026", "endDate": "2026-10-30T03:59:00Z",
     "closed": False, "markets": [{"id": "e", "groupItemTitle": "No change", "bestBid": "0.98", "bestAsk": "0.99"},
                                  {"id": "f", "groupItemTitle": "25 bps increase", "bestBid": "0.30", "bestAsk": "0.60"}]}]}


class Polymarket(unittest.TestCase):
    def test_parse_normalise_and_keys(self):
        with tempfile.TemporaryDirectory() as d:
            snap = PM.fetch(get=lambda url: json.dumps(EVENT).encode(), cache=Path(d))
            fed = next(m for m in snap["meetings"] if m["bank"] == "fed")
            self.assertEqual(fed["meeting"], "2026-12")
            ps = {b["bucket"]: b["p"] for b in fed["buckets"]}
            self.assertAlmostEqual(sum(p for p in ps.values() if p), 1.0, places=5)
            self.assertGreater(ps["hike25"], ps["hold"])
            ecb = next(m for m in snap["meetings"] if m["bank"] == "ecb")
            self.assertIsNone({b["bucket"]: b["p"] for b in ecb["buckets"]}["hike25"])   # spread 0.30 > MAX_SPREAD
            stored = json.loads(next(Path(d).glob("derived_*.json")).read_text())
            self.assertNotIn("events", stored)                      # derived only, no raw dump
            blk, outs, gaps = FE.policy_odds_market(snap["retrieved_at"], cache=Path(d))
            ids = [o["output_id"] for o in outs]
            self.assertIn("T:odds:polymarket:fed:2026-12:hike25", ids)
            self.assertIn("T:odds:polymarket:fed:2026-12:expected_change_bp", ids)
            o = next(o for o in outs if o["output_id"].endswith("fed:2026-12:hold"))
            self.assertTrue(o["meta"]["is_probability"])
            self.assertIn("NOT CME", o["meta"]["label_note"])

    def test_snapshot_after_cutoff_not_used(self):
        with tempfile.TemporaryDirectory() as d:
            PM.fetch(get=lambda url: json.dumps(EVENT).encode(), cache=Path(d))
            blk, outs, gaps = FE.policy_odds_market("2020-01-01T00:00:00+00:00", cache=Path(d))
            self.assertEqual(outs, [])
            self.assertTrue(any("no snapshot" in g for g in gaps))


class CftcTff(unittest.TestCase):
    def rows(self):
        out = []
        for i in range(30):
            d = date(2026, 3, 31).toordinal() + 7 * i
            out.append({"report_date_as_yyyy_mm_dd": date.fromordinal(d).isoformat() + "T00:00:00.000",
                        "cftc_contract_market_code": "043602", "open_interest_all": "1000",
                        "lev_money_positions_long": str(100 + i), "lev_money_positions_short": "300",
                        "asset_mgr_positions_long": "500", "asset_mgr_positions_short": "100",
                        "dealer_positions_long_all": "50", "dealer_positions_short_all": "60"})
        return out

    def test_release_lag_and_z(self):
        self.assertEqual(CT.release_utc(date(2026, 10, 20)), "2026-10-23T19:30:00+00:00")
        rows = self.rows()
        last = rows[-1]["report_date_as_yyyy_mm_dd"][:10]
        outs, blk, gaps = CT.outputs(rows, "2026-12-31T00:00:00+00:00")
        ids = {o["output_id"]: o for o in outs}
        self.assertIn(f"T:positioning:cftc_tff:ust_10y:lev_net:{last}", ids)
        self.assertIsNotNone(ids[f"T:positioning:cftc_tff:ust_10y:lev_net_z52w:{last}"]["value"])
        self.assertTrue(ids[f"T:positioning:cftc_tff:ust_10y:lev_net:{last}"]["meta"]["descriptive_only"])
        # a Tuesday report is not visible before its Friday release
        outs2, _, _ = CT.outputs(rows, f"{last}T23:00:00+00:00")
        self.assertFalse(any(o["output_id"].endswith(last) for o in outs2))


class XNarrative(unittest.TestCase):
    def test_drop_ingest_never_odds(self):
        drop = {"schema": "x_narrative_drop/1", "retrieved_at_utc": "2026-10-29T08:30:00Z",
                "topics": {"ecb": {"query": "ECB", "counts": [
                    {"start": f"2026-10-{d:02d}T00:00:00.000Z", "end": f"2026-10-{d + 1:02d}T00:00:00.000Z",
                     "tweet_count": 100 * d} for d in range(22, 29)] + [
                    {"start": "2026-10-29T00:00:00.000Z", "end": "2026-10-29T08:30:00.000Z", "tweet_count": 50}]}},
                "news": [{"id": "1", "name": "Story", "url": "https://x.com/i/trending/1", "updated_at": "2026-10-29T08:00:00Z"}]}
        self.assertEqual(XN.validate_drop(drop), [])
        bad = dict(drop, news=[{"id": "1", "url": "u", "summary": "x"}])
        self.assertTrue(XN.validate_drop(bad))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "2026-10-29").mkdir()
            (Path(d) / "2026-10-29" / "drop_20261029T083000Z.json").write_text(json.dumps(drop))
            got, _ = XN.latest_drop("2026-10-29", "2026-10-29T09:30:00+00:00", root=Path(d))
            self.assertIsNotNone(got)
            self.assertIsNone(XN.latest_drop("2026-10-29", "2026-10-29T08:00:00+00:00", root=Path(d))[0])
        outs, blk = XN.outputs(drop, "2026-10-29T09:30:00+00:00")
        self.assertTrue(all(o["meta"]["is_probability"] is False for o in outs))
        self.assertIn("T:narrative:x:ecb:posts_1d:2026-10-28", [o["output_id"] for o in outs])
        self.assertNotIn("summary", json.dumps(blk))


class Ex99V3(unittest.TestCase):
    def test_headline_and_gaap_preferred(self):
        fs = ["First quarter subscription revenue of $125.5 million, up 29% year-over-year",
              "Total revenue was $161.3 million, a 16% year-over-year increase.",
              "Non-GAAP diluted net income per share was $0.44, compared to $0.24.",
              "GAAP net loss per share was $(0.02), compared to a GAAP net loss per share of $(0.18)."]
        nf = {f["metric"]: f for f in S.numeric_facts(fs)}
        self.assertEqual(nf["revenue"]["value_usd"], 161.3e6)
        self.assertEqual(nf["revenue"]["scope"], "headline")
        self.assertEqual(nf["diluted_eps"]["value_usd"], -0.02)
        self.assertFalse(nf["diluted_eps"]["adjusted"])

    def test_summary_table_total(self):
        text = "Third quarter results\nTotal revenues (in millions)\n$\n50,647\nPremium and service revenues (in millions)\n$\n45,105"
        fs = ["For the third quarter of 2026, premium and service revenues increased 0.5% to $45.1 billion."]
        fs2, nf = S.merge_table_revenue(fs, S.numeric_facts(fs), text)
        rev = next(f for f in nf if f["metric"] == "revenue")
        self.assertEqual(rev["value_usd"], 50647e6)
        self.assertEqual(fs2[rev["sentence_idx"]], "Total revenues (in millions) $ 50,647")


class TickerAndFed(unittest.TestCase):
    def test_cover_page_symbol(self):
        html = '<ix:nonNumeric name="dei:TradingSymbol" contextRef="c-1">XOM</ix:nonNumeric>'
        self.assertEqual(FE.cover_page_symbol(html), "XOM")

    def test_cover_page_too_old_skipped(self):
        sub = {"filings": {"recent": {"form": ["10-Q"], "filingDate": ["2025-07-01"], "accessionNumber": ["0-0-1"],
                                      "primaryDocument": ["x.htm"]}}}
        calls = []

        def f(url, attempts=1):
            calls.append(url)
            return mock.Mock(status="ok", body=json.dumps(sub).encode())
        self.assertEqual(FE.cover_page_tickers([1618921], f, today=date(2026, 10, 28)), {})
        self.assertEqual(len(calls), 1)

    def test_stale_zip_triggers_fetch(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "H15_2000-01-01.zip").write_bytes(b"x")
            (Path(d) / "H10_2000-01-01.zip").write_bytes(b"x")
            with mock.patch("agent.adapters.fed_ddp.fetch", side_effect=RuntimeError("offline")) as m, \
                    mock.patch("agent.adapters.fed_ddp.parse", return_value={}):
                FE.load_fed("2026-10-29T08:00:00+00:00", fetch=True, cache=Path(d))
                self.assertEqual(m.call_count, 2)


if __name__ == "__main__":
    unittest.main()
