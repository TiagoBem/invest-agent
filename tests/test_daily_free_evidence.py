"""D-111 daily evidence: IEX closes, news metadata, paper holdings, DAC calendar. No network."""
import json
import os
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from agent.agents import specs as SP
from agent.agents.evidence import build_packet
from agent.agents.providers import NullProvider
from agent.broker.ledger import BrokerLedger
from agent.broker.market_data import AlpacaData
from agent.broker.news import evidence_item, metadata_only
from agent.citations import lint
from agent.core import contracts as C
from agent.daily import bundle as B
from agent.daily import pipeline as P
from agent.common.fetch import FetchResult
from agent.daily.bundle import cite_aliases, macro_series
from agent.daily.free_evidence import (REL_DIFF_MAX, SERIES_MIN_DAYS, SERIES_PREFERRED_DAYS, benzinga_rows,
                                       choose_session, collect_live, cross_check, equity_symbols, fed_rows,
                                       gdelt_evidence, holdings_from_ledger, iex_series, parse_ticker_map,
                                       positions_from_api, price_records, series_symbols, session_available_at)
from agent.debate.day_packet import calendar_block, calendar_refresh_commands, read_source, write_day_packet
from tests.helpers import TempBase
from tests.test_daily import AS_OF, Fetch

ROOT = Path(__file__).resolve().parents[1]
CUT = "2026-10-28T12:00:00+00:00"
HEADLINE = "ZZTITLETOKEN-not-stored"
SIP = 51.2467  # distinctive sentinel: short values like 51.25 collide with live cached numbers (e.g. Polymarket liquidity)


def _now_iso():
    from agent.common.timeutil import iso_lisbon, now_utc
    return iso_lisbon(now_utc())


def _session_before(now_iso: str) -> str:
    days = [(date.today() - timedelta(days=n)).isoformat() for n in range(1, 8)]
    return choose_session(sorted(days), date.today().isoformat(), now_iso)


GDELT_BODY = json.dumps({"articles": [
    {"url": "https://a.example/x", "title": "Central bank holds rates", "seendate": "20261027T120000Z",
     "domain": "a.example", "language": "English", "sourcecountry": "United States"},
    {"url": "https://b.example/y", "title": "ECB watches inflation", "seendate": "20261027T110000Z",
     "domain": "b.example", "language": "English", "sourcecountry": "Germany"},
]}).encode()


class CrossCheck(unittest.TestCase):
    def test_threshold_and_sip_close_not_stored(self):
        self.assertEqual(cross_check(100.0, None)["status"], "unchecked")
        ok = cross_check(100.0, 100.4)
        self.assertEqual(ok["status"], "pass")
        self.assertLess(ok["rel_diff"], REL_DIFF_MAX)
        bad = cross_check(50.0, SIP)
        self.assertEqual(bad["status"], "fail")
        self.assertGreater(bad["rel_diff"], REL_DIFF_MAX)
        self.assertNotIn("sip_close", bad)
        rows = price_records("2026-10-27", {"QQQ": {"close": 50.0, "trades": 4}, "SPY": {"close": 100.0, "trades": 9}},
                             {"QQQ": SIP, "SPY": 100.2}, CUT)
        blob = json.dumps(rows)
        self.assertNotIn(str(SIP), blob)
        self.assertNotIn("100.2", blob)
        by = {r["symbol"]: r for r in rows}
        self.assertEqual(by["QQQ"]["price_validation"]["status"], "fail")
        self.assertEqual(by["SPY"]["price_validation"]["status"], "pass")
        self.assertEqual(C.require("iex_hist", "ai_use", at=CUT)["decision"], "allowed")

    def test_future_session_is_dropped(self):
        self.assertEqual(price_records("2026-10-28", {"SPY": {"close": 1.0}}, None, "2026-10-28T01:00:00+00:00"), [])


class NewsAndHoldings(unittest.TestCase):
    def test_benzinga_drops_title_and_requests_no_body(self):
        seen = []

        def transport(method, url, headers, body):
            seen.append(url)
            return 200, {"news": [{"id": 7, "headline": HEADLINE, "summary": "BODYTOKEN", "content": "FULL",
                                   "url": "https://example.test/n", "created_at": "2026-10-27T15:00:00Z",
                                   "symbols": ["SPY"]}]}

        raw = AlpacaData({"key_id": "k", "secret": "s", "base_url": "https://paper-api.alpaca.markets/v2"},
                         transport=transport).news(["SPY"])
        self.assertIn("include_content=false", seen[0])
        self.assertIn("v1beta1/news", seen[0])
        rows = benzinga_rows(raw, CUT)
        ev = evidence_item(rows)
        blob = json.dumps(ev)
        self.assertNotIn(HEADLINE, blob)
        self.assertNotIn("BODYTOKEN", blob)
        self.assertNotIn("FULL", blob)
        self.assertEqual(ev["evidence_id"], "E:news:benzinga:batch")
        self.assertEqual(ev["content"]["items"][0]["symbols"], ["SPY"])
        self.assertTrue(ev["evidence_id"].startswith("E:news:"))
        self.assertEqual(metadata_only([{"id": "", "headline": HEADLINE}]) , [])

    def test_positions_drop_marks_and_ledger_replay(self):
        rows = positions_from_api([{"symbol": "SPY", "qty": "2", "avg_entry_price": "90",
                                    "current_price": "777.77", "market_value": "1555.54", "lastday_price": "770"}])
        self.assertNotIn("777.77", json.dumps(rows))
        self.assertEqual(rows, [{"symbol": "SPY", "qty": 2.0, "avg_cost": 90.0}])
        self.assertEqual(equity_symbols({"positions": [{"symbol": "ETH/USD"}, {"symbol": "spy"}, {"symbol": "BRK.B"}]}), ["BRK.B", "SPY"])
        with TempBase() as base:
            led = BrokerLedger(base / "studies/paper/broker_ALPACA-PAPER-001.jsonl")
            led.append({"record_type": "open", "account_id_sha256": "aa", "start_cash": 100000, "rules": {},
                        "benchmark": "SPY", "protocol": "p"})
            led.append({"record_type": "intent", "cid": "c", "trading_date": "2026-10-27", "symbol": "SPY", "side": "buy",
                        "qty": 2, "limit_price": 10, "ref_price": 10, "ref_source": "unit", "tif": "day"})
            led.append({"record_type": "fill", "cid": "c", "broker_order_id": "o", "symbol": "SPY", "side": "buy",
                        "qty": 2, "price": 10, "modelled_cost_usd": 0})
            h = holdings_from_ledger(led.path)
            self.assertEqual(h["positions"][0]["symbol"], "SPY")
            self.assertEqual(h["positions"][0]["qty"], 2)
            self.assertAlmostEqual(h["cash"], 99980)

    def test_gdelt_evidence_is_news_kind(self):
        ev = gdelt_evidence(GDELT_BODY, "2026-10-27T13:00:00+00:00", CUT)
        self.assertEqual(ev["kind"], "news")
        self.assertTrue(ev["evidence_id"].startswith("E:news:gdelt:"))
        self.assertIn("METADATA ONLY", ev["content"]["label"])
        self.assertEqual(gdelt_evidence(GDELT_BODY, "2026-10-27T13:00:00+00:00", "2026-10-26T00:00:00+00:00"), None)


class Calendar(unittest.TestCase):
    def test_static_meetings_and_vintage_rows(self):
        records = {
            "bls_release_calendar": [{"record_key": "u1", "payload": {"uid": "u1", "summary": "Employment situation",
                                                                     "start": "2026-11-06T12:30:00+00:00"}}],
            "sec_edgar": [{"record_key": "a1", "payload": {"form": "8-K", "items": "2.02", "company": "Example",
                                                           "tickers": ["EX"], "accepted_utc": "2026-10-27T20:30:00+00:00",
                                                           "accession": "0000000000-26-000001"}}],
            "fed_press_rss": [{"record_key": "g", "payload": {"title": "FOMC statement", "link": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm",
                                                              "published": "2026-10-28T18:00:00+00:00", "guid": "g"}}],
            "ecb_press_rss": [{"record_key": "e", "payload": {"title": "Monetary policy decisions", "link": "https://www.ecb.europa.eu/press/pr/date/2026/html/example.en.html",
                                                              "published": "2026-10-29T13:15:00+00:00", "guid": "e"}}],
        }
        cal = calendar_block("2026-10-28", records)
        self.assertEqual(cal["bls"]["status"], "ok")
        self.assertEqual(cal["bls"]["events"][0]["summary"], "Employment situation")
        self.assertEqual(cal["earnings_8k"]["events"][0]["tickers"], ["EX"])
        self.assertEqual(cal["fed_press"]["status"], "ok")
        self.assertEqual(cal["ecb_press"]["status"], "ok")
        self.assertEqual(cal["eurostat"]["status"], "unavailable")
        self.assertEqual(cal["bea_ics"]["status"], "unavailable")
        self.assertEqual([m["source_id"] for m in cal["meetings"]], ["fomc_public_schedule", "ecb_public_schedule"])
        with TempBase() as base:
            d = base / "collections" / "bls_release_calendar"
            d.mkdir(parents=True)
            (d / "records.jsonl").write_text(json.dumps(records["bls_release_calendar"][0]) + "\n")
            self.assertEqual(read_source([base / "collections"], "bls_release_calendar")[0]["record_key"], "u1")
            self.assertIsNone(read_source([base / "collections"], "fed_press_rss"))


class BundleRoles(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"})
        self._env.start()

    def tearDown(self):
        self._env.stop()

    def _fe(self):
        now = _now_iso()
        session = _session_before(now)
        self.assertIsNotNone(session)
        prices = price_records(session, {"SPY": {"close": 100.0, "trades": 9}, "QQQ": {"close": 50.0, "trades": 4}},
                               {"SPY": 100.2, "QQQ": SIP}, now)
        news = [gdelt_evidence(GDELT_BODY, "2026-10-27T13:00:00+00:00", now)]
        bz = evidence_item(benzinga_rows([{"id": 7, "headline": HEADLINE, "summary": "BODYTOKEN",
                                           "url": "https://example.test/n", "created_at": "2026-10-27T15:00:00Z",
                                           "symbols": ["SPY", "QQQ"]}], now))
        self.assertIsNotNone(bz)
        news.append(bz)
        holdings = {"portfolio_id": "ALPACA-PAPER-001", "source": "broker_ledger", "cash": 1000.0,
                    "positions": [{"symbol": "SPY", "qty": 2.0, "avg_cost": 90.0}, {"symbol": "QQQ", "qty": 1.0, "avg_cost": 40.0}]}
        cal = calendar_block(date.today().isoformat(), {})
        closes = {}
        for p in prices:
            end = date.fromisoformat(p["session"])
            days, d = [], end
            while len(days) < SERIES_PREFERRED_DAYS:
                if d.weekday() < 5:
                    days.append(d.isoformat())
                d -= timedelta(days=1)
            closes[p["symbol"]] = [{"session": s, "close": p["close"], "trades": p["trades"],
                                    "available_at": session_available_at(s)} for s in sorted(days)]
        series = [{"symbol": s, "closes": rows} for s, rows in sorted(closes.items())]
        return {"schema": "free_evidence/1", "prices": prices, "price_series": series, "news": news,
                "holdings": holdings, "fed_outputs": [], "calendar": cal, "gaps": []}

    def test_roles_no_longer_missing_required_evidence(self):
        fe = self._fe()
        blob = json.dumps(fe)
        self.assertNotIn(str(SIP), blob)
        self.assertNotIn(HEADLINE, blob)
        with TempBase() as base:
            inputs = {"as_of": date.today().isoformat(), "information_cutoff": _now_iso(), "snapshots": {},
                      "universe": [], "fetch_failures": [], "free_evidence": fe}
            bundle, _aux = B.build(base, inputs)
            ids = {o["output_id"] for o in bundle["tool_outputs"]}
            ev = {e["evidence_id"] for e in bundle["evidence"]}
            self.assertTrue(any(i.startswith("T:price:validated:iex:") and not i.endswith(":rel_diff") for i in ids))
            self.assertTrue(any(i.startswith("E:news:") for i in ev))
            self.assertIn("E:portfolio:holdings", ev)
            self.assertNotIn("E:missing:prices", ev)
            self.assertNotIn("E:missing:news", ev)
            self.assertNotIn("E:missing:portfolio", ev)
            qqq = next(o for o in bundle["tool_outputs"] if o["output_id"].endswith(":QQQ:" + fe["prices"][0]["session"]) or
                       (":QQQ:" in o["output_id"] and o["output_id"].startswith("T:price:validated:iex:QQQ:") and not o["output_id"].endswith("rel_diff")))
            self.assertEqual(qqq["meta"]["price_validation"]["status"], "fail")
            self.assertNotIn(str(SIP), json.dumps(bundle))
            for role in ("technical_analyst", "geopolitical_analyst", "news_verifier", "portfolio_analyst"):
                pkt = build_packet(bundle, SP.load(role), "q", inputs["information_cutoff"])
                self.assertEqual(pkt["missing_required_evidence"], [], role)
            code, m = P.run_daily(base, AS_OF, NullProvider(), n_universe=6, fetcher=Fetch(fail_cik=None),
                                  parallel=False, free_evidence=fe)
            self.assertEqual(code, 0, m.get("errors"))
            run = json.loads((base / "daily" / AS_OF / "agents" / "run.json").read_text())
            st = {o["role"]: o.get("abstention_reason") for o in run["outputs"]}
            for role in ("technical_analyst", "geopolitical_analyst", "news_verifier", "portfolio_analyst"):
                self.assertNotEqual(st[role], "required_evidence_missing", role)
                self.assertEqual(st[role], "provider_unavailable", role)
            md = (base / "daily" / AS_OF / "report.md").read_text()
            self.assertEqual(lint(md, json.loads((base / "daily" / AS_OF / "refs.json").read_text())), [])
            self.assertNotIn("No actionable price-based conclusion", md)
            self.assertIn("Price validation failed", md)
            self.assertNotIn(HEADLINE, md)
            self.assertNotIn(str(SIP), md)
            pkt = json.loads((base / "debate" / AS_OF / "00_pacote.json").read_text())
            self.assertIn("fomc_public_schedule", {x["source_id"] for x in pkt["calendar"]["meetings"]})
            self.assertTrue(pkt["evidence_keys"]["prices"])
            self.assertTrue(pkt["evidence_keys"]["news"])
            self.assertEqual(pkt["evidence_keys"]["holdings"], ["E:portfolio:holdings"])
            self.assertTrue(any(k == "T:price:series:iex:SPY" for k in pkt["evidence_keys"]["price_series"]))
            self.assertTrue(any(k == "T:price:series:iex:QQQ" for k in pkt["evidence_keys"]["price_series"]))
            spy_series = next(r for r in pkt["price_series"] if r["output_id"] == "T:price:series:iex:SPY")
            self.assertGreaterEqual(len(spy_series["value"]), SERIES_MIN_DAYS)
            self.assertEqual(len(spy_series["value"]), SERIES_PREFERRED_DAYS)
            self.assertTrue(any(k.startswith("T:rates:ust:") for k in pkt["evidence_keys"]["rates"]))
            self.assertTrue(any(k.startswith("T:fx:ecb:eurusd") for k in pkt["evidence_keys"]["fx"]))
            self.assertTrue(pkt["calendar"]["meetings"])
            self.assertNotIn(str(SIP), json.dumps(pkt))
            self.assertNotIn(HEADLINE, json.dumps(pkt))
            self.assertIn("T:price:series:iex:SPY", md)
            self.assertNotIn(str(SIP), md)

    def test_without_fixtures_the_four_roles_still_abstain(self):
        with TempBase() as base:
            inputs = {"as_of": "2026-10-28", "information_cutoff": CUT, "snapshots": {}, "universe": [], "fetch_failures": []}
            bundle, _aux = B.build(base, inputs)
            ev = {e["evidence_id"] for e in bundle["evidence"]}
            self.assertIn("E:missing:prices", ev)
            self.assertIn("E:missing:news", ev)
            self.assertIn("E:missing:portfolio", ev)
            for role in ("technical_analyst", "geopolitical_analyst", "news_verifier", "portfolio_analyst"):
                pkt = build_packet(bundle, SP.load(role), "q", CUT)
                self.assertTrue(pkt["missing_required_evidence"], role)


class LiveAssembly(unittest.TestCase):
    def test_collect_live_keeps_sip_and_titles_in_memory_only(self):
        now = _now_iso()
        session = _session_before(now)

        def fetcher(url, headers=None, **kw):
            self.assertIn("gdeltproject.org", url)
            return type("R", (), {"status": "ok", "body": GDELT_BODY})()

        with TempBase() as base, mock.patch("agent.daily.free_evidence._live_positions",
                                            return_value={"portfolio_id": "ALPACA-PAPER-001", "source": "alpaca_paper_positions",
                                                          "cash": 10.0, "positions": positions_from_api([
                                                              {"symbol": "SPY", "qty": "1", "avg_entry_price": "90",
                                                               "current_price": "777.77"}])}), \
                mock.patch("agent.daily.free_evidence._sip_closes", return_value={"SPY": SIP}), \
                mock.patch("agent.daily.free_evidence._benzinga_items", return_value=[
                    {"id": 7, "headline": HEADLINE, "summary": "BODYTOKEN", "url": "https://example.test/n",
                     "created_at": "2026-10-27T15:00:00Z", "symbols": ["SPY"]}]):
            fe = collect_live(base, date.today().isoformat(), fetcher, now,
                              iex_days=lambda: [session], iex_load=lambda d: {"SPY": {"close": 50.0, "trades": 3}},
                              holdings={"portfolio_id": "ALPACA-PAPER-001", "source": "broker_ledger", "cash": 1.0,
                                        "positions": [{"symbol": "SPY", "qty": 1.0, "avg_cost": 1.0}]},
                              creds={"key_id": "k", "secret": "s", "base_url": "https://paper-api.alpaca.markets/v2"})
        blob = json.dumps(fe)
        self.assertNotIn(str(SIP), blob)
        self.assertNotIn(HEADLINE, blob)
        self.assertNotIn("777.77", blob)
        self.assertEqual(fe["prices"][0]["price_validation"]["status"], "fail")
        self.assertTrue(any(e["evidence_id"].startswith("E:news:") for e in fe["news"]))
        self.assertFalse(any("bars" in json.dumps(p) for p in fe["prices"]))


class SourceHygiene(unittest.TestCase):
    def test_new_modules_do_not_name_blocked_vendors_or_write_alpaca_series(self):
        banned = ("yahoo", "stooq", "polygon", "finnhub", "tiingo", "twelvedata", "financialmodelingprep", "eodhd")
        for rel in ("agent/daily/free_evidence.py", "agent/debate/day_packet.py", "agent/broker/news.py"):
            text = (ROOT / rel).read_text().lower()
            for name in banned:
                self.assertNotIn(name, text, rel)
        src = (ROOT / "agent/broker/market_data.py").read_text() + (ROOT / "agent/broker/news.py").read_text()
        for bad in ("open(", "write_text", "write_bytes", "json.dump(", "to_csv", "sqlite"):
            self.assertNotIn(bad, src)
        # the day packet writer stores the flag, not a series
        with TempBase() as base:
            inputs = {"as_of": "2026-10-28", "information_cutoff": CUT, "free_evidence": {
                "prices": [], "news": [], "holdings": None, "calendar": calendar_block("2026-10-28", {}), "gaps": ["prices: no IEX bar"]}}
            bundle = {"tool_outputs": [], "evidence": []}
            path = write_day_packet(base, inputs, bundle, "abc")
            body = json.loads(path.read_text())
            self.assertIn("meetings", body["calendar"])
            self.assertEqual(body["gaps"], ["prices: no IEX bar"])
            self.assertEqual(body["evidence_keys"]["price_series"], [])
            self.assertEqual(body["evidence_keys"]["rates"], [])
            self.assertEqual(body["evidence_keys"]["fx"], [])


def _weekdays(n, end):
    d, out = date.fromisoformat(end), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return sorted(out)


class SeriesAndMacro(unittest.TestCase):
    def test_series_is_iex_only_and_covers_universe_tickers(self):
        sessions = _weekdays(SERIES_PREFERRED_DAYS, "2026-10-27")
        symbols = series_symbols({"positions": [{"symbol": "SPY"}, {"symbol": "ETH/USD"}]},
                                 [{"cik": 320193, "ticker": "AAPL"}, {"cik": 1, "name": "No ticker"}])
        self.assertEqual(symbols, ["AAPL", "SPY"])
        by = iex_series(symbols, sessions, lambda d: {"SPY": {"close": 10.0, "trades": 2}, "AAPL": {"close": 4.0, "trades": 2}})
        self.assertEqual(len(by["SPY"]), SERIES_PREFERRED_DAYS)
        self.assertGreaterEqual(len(by["AAPL"]), SERIES_MIN_DAYS)
        self.assertNotIn("sip", json.dumps(by).lower())
        mapped = parse_ticker_map(json.dumps({"0": {"cik_str": 320193, "ticker": "AAPL", "title": "SECRETNAME"}}).encode())
        self.assertEqual(mapped, {320193: "AAPL"})
        self.assertNotIn("SECRETNAME", json.dumps(mapped))

    def test_short_series_is_a_gap_and_sip_stays_out_of_the_path(self):
        sessions = ["2026-10-23", "2026-10-26", "2026-10-27"]

        def load(d):
            return {"SPY": {"close": 10.0 + sessions.index(d), "trades": 2}}

        def fetcher(url, headers=None, **kw):
            return FetchResult(url, "ok", 200, GDELT_BODY, None, 1, 1)

        with TempBase() as base, mock.patch("agent.daily.free_evidence._live_positions",
                                            return_value={"portfolio_id": "ALPACA-PAPER-001", "source": "alpaca_paper_positions",
                                                          "cash": 1.0, "positions": [{"symbol": "SPY", "qty": 1.0, "avg_cost": 1.0}]}), \
                mock.patch("agent.daily.free_evidence._sip_closes", return_value={"SPY": SIP}), \
                mock.patch("agent.daily.free_evidence._benzinga_items", return_value=[]):
            fe = collect_live(base, "2026-10-28", fetcher, CUT, iex_days=lambda: sessions, iex_load=load,
                              holdings={"portfolio_id": "ALPACA-PAPER-001", "source": "broker_ledger", "cash": 1.0,
                                        "positions": [{"symbol": "SPY", "qty": 1.0, "avg_cost": 1.0}]},
                              creds={"key_id": "k", "secret": "s", "base_url": "https://paper-api.alpaca.markets/v2"},
                              fed_loader=lambda c: ([], []))
        self.assertTrue(any("need at least 20" in g for g in fe["gaps"]))
        self.assertEqual(len(fe["price_series"][0]["closes"]), 3)
        self.assertNotIn(str(SIP), json.dumps(fe["price_series"]))
        self.assertEqual(fe["prices"][0]["price_validation"]["status"], "fail")
        self.assertNotIn(str(SIP), json.dumps(fe))

    def test_universe_map_is_titles_dropped_and_unresolved_without_box_env_is_a_gap(self):
        sessions = _weekdays(SERIES_MIN_DAYS, "2026-10-27")
        body = json.dumps({"0": {"cik_str": 320193, "ticker": "AAPL", "title": "SECRETNAME"}}).encode()

        def fetcher(url, headers=None, **kw):
            if "company_tickers" in url:
                return FetchResult(url, "ok", 200, body, None, 1, 1)
            return FetchResult(url, "ok", 200, GDELT_BODY, None, 1, 1)

        holdings = {"portfolio_id": "ALPACA-PAPER-001", "source": "broker_ledger", "cash": 1.0,
                    "positions": [{"symbol": "SPY", "qty": 1.0, "avg_cost": 1.0}]}
        creds = {"key_id": "k", "secret": "s", "base_url": "https://paper-api.alpaca.markets/v2"}
        with TempBase() as base, mock.patch.dict(os.environ, {"INVEST_AGENT_DAILY_BOX_ENV": "1"}), \
                mock.patch("agent.daily.free_evidence._live_positions",
                           return_value={"portfolio_id": "ALPACA-PAPER-001", "source": "x", "cash": 1.0,
                                         "positions": holdings["positions"]}), \
                mock.patch("agent.daily.free_evidence._sip_closes", return_value={}), \
                mock.patch("agent.daily.free_evidence._benzinga_items", return_value=[]):
            fe = collect_live(base, "2026-10-28", fetcher, CUT, iex_days=lambda: sessions,
                              iex_load=lambda d: {"SPY": {"close": 5.0, "trades": 1}, "AAPL": {"close": 6.0, "trades": 1}},
                              holdings=holdings, universe=[{"cik": 320193, "name": "Apple"}], creds=creds,
                              fed_loader=lambda c: ([], []), bls_fetch=lambda y: (None, "v1"))  # no BLS network/cache write
        self.assertEqual({r["symbol"] for r in fe["price_series"]}, {"AAPL", "SPY"})
        self.assertNotIn("SECRETNAME", json.dumps(fe))
        self.assertGreaterEqual(len(fe["price_series"][0]["closes"]), SERIES_MIN_DAYS)
        with TempBase() as base, mock.patch("agent.daily.free_evidence._live_positions", side_effect=RuntimeError("off")), \
                mock.patch("agent.daily.free_evidence._try_alpaca_creds", side_effect=RuntimeError("off")):
            bare = collect_live(base, "2026-10-28", fetcher, CUT, iex_days=lambda: sessions,
                                iex_load=lambda d: {"SPY": {"close": 5.0, "trades": 1}},
                                holdings=holdings, universe=[{"cik": 1, "name": "Nameless"}],
                                fed_loader=lambda c: ([], []))
        self.assertTrue(any("universe symbols unresolved" in g for g in bare["gaps"]))
        self.assertEqual([r["symbol"] for r in bare["price_series"]], ["SPY"])

    def test_macro_cite_keys_and_fed_point_in_time(self):
        from agent.adapters import ecb_fx as ECB
        from agent.adapters import treasury as TSY
        from agent.analytics import macro as MAC
        from tests.test_daily import DAYS, ecb_xml, treasury_csv
        cutoff = DAYS[-1].isoformat() + "T23:00:00+00:00"
        rates = TSY.parse(treasury_csv(), "S:t", "2026-01-01T00:00:00Z")
        fx = ECB.parse(ecb_xml(), "S:e", "2026-01-01T00:00:00Z")
        outs, _ = MAC.rates_outputs(rates, cutoff)
        fx_outs, _ = MAC.fx_outputs(fx, cutoff)
        aliases = cite_aliases(outs + fx_outs)
        self.assertTrue(any(a["output_id"].startswith("T:rates:ust:10Yr:") for a in aliases))
        self.assertTrue(any(a["output_id"].startswith("T:fx:ecb:eurusd:") and ":chg:" not in a["output_id"]
                            and not a["output_id"].endswith(":series") for a in aliases))
        series = macro_series(rates, fx, cutoff)
        ten = next(o for o in series if o["output_id"] == "T:rates:ust:series:10Yr")
        eurusd = next(o for o in series if o["output_id"] == "T:fx:ecb:eurusd:series")
        self.assertEqual(len(ten["value"]), SERIES_PREFERRED_DAYS)
        self.assertGreaterEqual(len(eurusd["value"]), SERIES_MIN_DAYS)
        rows = fed_rows({"RIFLGFCY10_N.B": {"desc": "10-year", "unit": "Percent",
                                            "obs": {"2026-10-27": 4.01, "2026-10-29": 9.99}},
                         "RIFSPFF_N.B": {"desc": "funds", "unit": "Percent", "obs": {"2026-10-27": 4.5}}},
                        "H15", CUT)
        blob = json.dumps(rows)
        self.assertIn("T:rates:fed_h15:RIFLGFCY10:2026-10-27", blob)
        self.assertIn("T:rates:fed_h15:series:RIFLGFCY10", blob)
        self.assertNotIn("9.99", blob)
        h10 = fed_rows({"JRXWTFB_N.B": {"desc": "dollar", "unit": "Index", "obs": {"2026-10-27": 120.0}}}, "H10", CUT)
        self.assertTrue(h10[0]["output_id"].startswith("T:fx:fed_h10:"))


class GdeltRetry(unittest.TestCase):
    def _collect(self, fetcher, sleep, clock):
        holdings = {"portfolio_id": "ALPACA-PAPER-001", "source": "broker_ledger", "cash": 1.0, "positions": []}
        with TempBase() as base, mock.patch("agent.daily.free_evidence._live_positions", side_effect=RuntimeError("off")), \
                mock.patch("agent.daily.free_evidence._try_alpaca_creds", side_effect=RuntimeError("off")):
            return collect_live(base, "2026-10-28", fetcher, CUT, holdings=holdings, iex_days=lambda: [],
                                fed_loader=lambda c: ([], []), gdelt_sleep=sleep, gdelt_clock=clock)

    def test_429_backoff_then_metadata_only(self):
        t = [0.0]
        slept = []

        def sleep(s):
            slept.append(s)
            t[0] += s

        calls = []
        secret = b"ARTICLEBODY-not-stored"

        def fetcher(url, headers=None, **kw):
            calls.append(kw.get("attempts"))
            if len(calls) == 1:
                return FetchResult(url, "http_error", 429, secret, "HTTP 429", 1, 1)
            return FetchResult(url, "ok", 200, GDELT_BODY, None, 1, 1)

        fe = self._collect(fetcher, sleep, lambda: t[0])
        self.assertEqual(slept, [15.0])
        self.assertEqual(calls, [1, 1])
        self.assertTrue(any(e["evidence_id"].startswith("E:news:gdelt:") for e in fe["news"]))
        blob = json.dumps(fe)
        self.assertNotIn("ARTICLEBODY-not-stored", blob)
        self.assertIn("METADATA ONLY", blob)
        self.assertNotIn("news: GDELT HTTP 429 after retries", fe["gaps"])

    def test_429_exhausted_stays_an_explicit_gap(self):
        t = [0.0]
        slept = []

        def sleep(s):
            slept.append(s)
            t[0] += s

        secret = b"ARTICLEBODY-not-stored"

        def fetcher(url, headers=None, **kw):
            return FetchResult(url, "http_error", 429, secret, "HTTP 429", 1, 1)

        fe = self._collect(fetcher, sleep, lambda: t[0])
        self.assertEqual(slept, [15.0, 30.0, 60.0, 120.0])
        self.assertIn("news: GDELT HTTP 429 after retries", fe["gaps"])
        self.assertFalse(any("gdelt" in e.get("evidence_id", "") for e in fe["news"]))
        self.assertNotIn("ARTICLEBODY-not-stored", json.dumps(fe))


class GdeltPrefetchCache(unittest.TestCase):
    """2 Nov 2026: live GDELT kept answering 429; a same-day prefetch (scripts/gdelt_prefetch.py) is cited instead."""

    def _run(self, base, fetcher, cutoff=CUT):
        holdings = {"portfolio_id": "ALPACA-PAPER-001", "source": "broker_ledger", "cash": 1.0, "positions": []}
        with mock.patch("agent.daily.free_evidence._live_positions", side_effect=RuntimeError("off")), \
                mock.patch("agent.daily.free_evidence._try_alpaca_creds", side_effect=RuntimeError("off")):
            return collect_live(base, "2026-10-28", fetcher, cutoff, holdings=holdings, iex_days=lambda: [],
                                fed_loader=lambda c: ([], []), gdelt_sleep=lambda s: None, gdelt_clock=lambda: 0.0)

    def test_live_success_writes_cache_then_429_cites_it(self):
        from agent.daily.free_evidence import latest_gdelt_cache
        ok = lambda url, headers=None, **kw: FetchResult(url, "ok", 200, GDELT_BODY, None, 1, 1)  # noqa: E731
        busy = lambda url, headers=None, **kw: FetchResult(url, "http_error", 429, b"slow down", "HTTP 429", 1, 1)  # noqa: E731
        with TempBase() as base:
            self._run(base, ok)
            cache = latest_gdelt_cache(base, "2026-10-28", CUT)
            self.assertIsNotNone(cache)
            self.assertNotIn("socialimage", json.dumps(cache))
            fe = self._run(base, busy)
        ev = [e for e in fe["news"] if e["evidence_id"].startswith("E:news:gdelt:")]
        self.assertEqual(len(ev), 1)
        self.assertIn("METADATA ONLY", json.dumps(ev))
        self.assertTrue(any("cited the same-day prefetch" in g for g in fe["gaps"]))
        self.assertNotIn("news: GDELT HTTP 429 after retries", fe["gaps"])

    def test_cache_after_cutoff_is_ignored(self):
        from agent.daily.free_evidence import latest_gdelt_cache, save_gdelt_cache
        with TempBase() as base:
            save_gdelt_cache(base, "2026-10-28", "u", GDELT_BODY, "2099-01-01T00:00:00+00:00")
            self.assertIsNone(latest_gdelt_cache(base, "2026-10-28", CUT))


class CalendarRefresh(unittest.TestCase):
    def test_commands_are_the_cleared_collectors_only(self):
        cmds = calendar_refresh_commands([320193, 789019], "/tmp/collections")
        text = " ".join(" ".join(c) for c in cmds)
        self.assertIn("sec_8k_earnings", text)
        self.assertIn("320193", text)
        for name in ("bls_release_calendar", "fed_press_rss", "ecb_press_rss", "eurostat_release_calendar"):
            self.assertIn(name, text)
        for banned in ("yahoo", "zacks", "earningswhispers", "tipranks", "nasdaq"):
            self.assertNotIn(banned, text.lower())
        self.assertTrue(text.index("sec_8k_earnings") < text.index("bls_release_calendar"))
        no_cik = calendar_refresh_commands()
        self.assertFalse(any("sec_8k_earnings" in " ".join(c) for c in no_cik))
        import subprocess
        import sys
        proc = subprocess.run([sys.executable, "scripts/refresh_dac_calendars.py", "--print", "--cik", "320193"],
                              cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("bls_release_calendar", proc.stdout)
        self.assertIn("sec_8k_earnings", proc.stdout)
        self.assertNotIn("http", proc.stdout.lower())
