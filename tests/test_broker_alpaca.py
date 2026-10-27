"""ALPACA-PAPER-001 adapter, guards, risk gate and cycle — fully offline (fake HTTP transport)."""
import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from agent.broker import guard, risk, signals
from agent.broker.alpaca_paper import AlpacaPaper, round_limit
from agent.broker.cycle import Cycle, session_info
from agent.broker.http import Client, HTTPError
from agent.broker.ledger import BrokerLedger
from agent.broker.market_data import AlpacaData, reference_price
from agent.paper.ledger import PaperLedger

KID, SEC = "PKUNITTESTKEYID0000", "unit-test-secret-value-0000000000"
CREDS = {"key_id": KID, "secret": SEC, "base_url": "https://paper-api.alpaca.markets/v2"}
ROOT = Path(__file__).resolve().parents[1]


class FakeAlpaca:
    """Tiny in-memory Alpaca paper simulator: account, clock, assets, positions, orders, snapshots, crypto quotes."""

    def __init__(self, is_open=False, account_number="PA1UNITTEST", fill_crypto=True, reject=()):
        self.cash, self.equity0 = 100000.0, 100000.0
        self.is_open, self.account_number = is_open, account_number
        self.orders, self.positions = {}, {}
        self.fill_crypto, self.reject = fill_crypto, set(reject)
        self.calls = []
        self.prices = {"SPY": 773.13, "QQQ": 725.25, "AAA": 10.0, "BBB": 20.0, "CCC": 4.0, "DDD": 50.0, "EEE": 30.0}

    def equity(self):
        return self.cash + sum(p["qty"] * self.prices.get(s.replace("USD", "/USD") if s == "ETHUSD" else s, 2500.0) for s, p in self.positions.items())

    def __call__(self, method, url, headers, body):
        guard.check_url(url)
        assert headers["APCA-API-KEY-ID"] == KID
        self.calls.append((method, url))
        path = url.split("?")[0]
        q = dict(p.split("=", 1) for p in url.split("?")[1].split("&")) if "?" in url else {}
        if path.endswith("/v2/account"):
            return 200, {"account_number": self.account_number, "status": "ACTIVE", "currency": "USD", "cash": str(self.cash),
                         "equity": str(self.equity()), "long_market_value": str(self.equity() - self.cash), "multiplier": "4"}
        if path.endswith("/v2/clock"):
            return 200, {"is_open": self.is_open, "next_open": "2026-10-22T09:30:00-04:00", "next_close": "2026-10-22T16:00:00-04:00",
                         "timestamp": "2026-10-21T18:00:00-04:00"}
        if "/v2/assets/" in path:
            s = path.rsplit("/", 1)[1].replace("%2F", "/")
            if s == "DDD":
                return 200, {"symbol": s, "status": "inactive", "tradable": False}
            return 200, {"symbol": s, "status": "active", "tradable": True, "fractionable": s != "EEE",
                         "class": "crypto" if "/" in s else "us_equity", "min_order_size": "0.0004" if "/" in s else None}
        if path.endswith("/v2/positions") and method == "GET":
            return 200, [{"symbol": s, "qty": str(p["qty"]), "asset_class": p["cls"], "market_value": str(p["qty"] * 10), "cost_basis": str(p["cost"]),
                          "current_price": "10"} for s, p in self.positions.items()]
        if path.endswith("/v2/orders") and method == "POST":
            b = json.loads(body)
            if b["symbol"] in self.reject:
                return 422, {"message": "unit-test reject"}
            oid = f"oid-{len(self.orders) + 1}"
            o = {"id": oid, "client_order_id": b["client_order_id"], "symbol": b["symbol"], "side": b["side"], "qty": b["qty"],
                 "limit_price": b["limit_price"], "type": b["type"], "time_in_force": b["time_in_force"], "status": "accepted",
                 "filled_qty": "0", "filled_avg_price": None}
            if "/" in b["symbol"] and self.fill_crypto:
                q, px = float(b["qty"]), float(b["limit_price"]) - 1
                o.update(status="filled", filled_qty=b["qty"], filled_avg_price=str(px))
                self.cash -= q * px
                self.positions[b["symbol"].replace("/", "")] = {"qty": q * 0.9975, "cls": "crypto", "cost": q * px}   # 0.25% fee in coin
            self.orders[oid] = o
            return 200, o
        if path.endswith("/v2/orders") and method == "GET":
            return 200, [o for o in self.orders.values() if o["status"] in ("accepted", "new")]
        if path.endswith("/v2/orders") and method == "DELETE":
            for o in self.orders.values():
                if o["status"] in ("accepted", "new"):
                    o["status"] = "canceled"
            return 207, []
        if "/v2/orders/" in path and method == "GET":
            return 200, self.orders[path.rsplit("/", 1)[1]]
        if path.endswith("/v2/stocks/snapshots"):
            syms = q["symbols"].replace("%2C", ",").split(",")
            return 200, {s: {"dailyBar": {"c": self.prices[s], "t": "2026-10-21T04:00:00Z"}} for s in syms if s in self.prices}
        if path.endswith("/crypto/us/latest/quotes"):
            return 200, {"quotes": {"ETH/USD": {"ap": 2500.0, "bp": 2499.0, "t": "2026-10-21T22:00:00Z"}}}
        return 404, {"message": f"unhandled {method} {path}"}


def make_paper_ledger(d: Path) -> PaperLedger:
    pl = PaperLedger(d / "paper.jsonl")
    pl.open("PAPER-UT", 10000.0, {}, {})
    members = [{"symbol": s, "cik": str(i), "price": 10.0} for i, s in enumerate(["AAA", "CCC", "DDD", "BBB", "EEE"])]
    pl.enter(position_id="b", asset="BASKET:H-EV3M", side="long", qty=1, price=100, price_ccy="USD", fx_eur=1, eur_amount=500, date="d",
             label="dev_supported", sizing={"weight": 0.05}, members=members, thesis="H-EV3M")
    pl.enter(position_id="s", asset="SPY", side="long", qty=1, price=1, price_ccy="USD", fx_eur=1, eur_amount=300, date="d",
             label="exploratory", sizing={"final_weight": 0.03}, thesis="t")
    pl.enter(position_id="e", asset="ETHUSDT", side="long", qty=1, price=1, price_ccy="USD", fx_eur=1, eur_amount=176, date="d",
             label="exploratory", sizing={"final_weight": 0.0176}, thesis="t")
    return pl


class Guards(unittest.TestCase):
    def test_live_host_refused_everywhere(self):
        for u in ("https://api.alpaca.markets/v2/orders", "http://paper-api.alpaca.markets/v2", "https://paper-api.alpaca.markets.evil.com/v2",
                  "https://broker-api.alpaca.markets/v1", "https://paper-api.alpaca.markets:8443/v2", "https://user:pw" + chr(64) + "paper-api.alpaca.markets/v2"):
            with self.assertRaises(guard.LiveEndpointRefused, msg=u):
                guard.check_url(u)
        guard.check_url("https://paper-api.alpaca.markets/v2/account")
        guard.check_url("https://data.alpaca.markets/v2/stocks/snapshots")

    def test_client_never_sends_to_live_host(self):
        sent = []
        c = Client(CREDS, transport=lambda *a: sent.append(a) or (200, {}))
        with self.assertRaises(guard.LiveEndpointRefused):
            c.request("POST", "https://api.alpaca.markets/v2/orders", body={"x": 1})
        self.assertEqual(sent, [])

    def test_live_base_url_refused_at_construction(self):
        with self.assertRaises(guard.LiveEndpointRefused):
            AlpacaPaper({**CREDS, "base_url": "https://api.alpaca.markets/v2"}, transport=FakeAlpaca())

    def test_credentials_file_and_env_hygiene(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.env"
            p.write_text(f"ALPACA_PAPER_BASE_URL=https://api.alpaca.markets/v2\nALPACA_PAPER_KEY_ID={KID}\nALPACA_PAPER_SECRET_KEY={SEC}\n")
            os.chmod(p, 0o600)
            with self.assertRaises(guard.LiveEndpointRefused):
                guard.load_credentials({}, p)
            p.write_text(f"ALPACA_PAPER_KEY_ID={KID}\nALPACA_PAPER_SECRET_KEY={SEC}\n")
            c = guard.load_credentials({}, p)
            self.assertEqual(c["base_url"], "https://paper-api.alpaca.markets/v2")
            with self.assertRaises(guard.BrokerGuardError):
                guard.load_credentials({"APCA_API_BASE_URL": "https://api.alpaca.markets"}, p)
            with self.assertRaises(guard.BrokerGuardError):
                guard.load_credentials({"ALPACA_LIVE_KEY": "x"}, p)
            os.chmod(p, 0o644)
            with self.assertRaises(guard.BrokerGuardError):
                guard.load_credentials({}, p)

    def test_non_paper_account_refused(self):
        b = AlpacaPaper(CREDS, transport=FakeAlpaca(account_number="123456789"))
        with self.assertRaises(guard.BrokerGuardError):
            b.account()

    def test_redirect_refused(self):
        from agent.broker.http import _NoRedirect
        with self.assertRaises(guard.LiveEndpointRefused):
            _NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://api.alpaca.markets/v2")

    def test_secret_redacted_from_errors(self):
        c = Client(CREDS, transport=lambda *a: (403, {"message": f"bad key {KID} {SEC}"}))
        with self.assertRaises(HTTPError) as cm:
            c.request("GET", "https://paper-api.alpaca.markets/v2/account")
        self.assertNotIn(SEC, str(cm.exception))
        self.assertNotIn(KID, str(cm.exception))

    def test_no_live_host_string_in_agent_code(self):
        pat = re.compile(r"(?<![\w-])api\.alpaca\.markets")
        for f in (ROOT / "agent").rglob("*.py"):
            self.assertIsNone(pat.search(f.read_text()), f"live Alpaca host string in {f}")

    def test_kill_switch(self):
        with tempfile.TemporaryDirectory() as d:
            kf = Path(d) / "KILL"
            self.assertIsNone(guard.kill_active(kf, {}))
            self.assertIsNotNone(guard.kill_active(kf, {"INVEST_AGENT_BROKER_KILL": "1"}))
            guard.trigger_kill("unit", kf)
            self.assertIn("unit", guard.kill_active(kf, {}))


class Adapter(unittest.TestCase):
    def test_submit_is_limit_only_with_client_id(self):
        fa = FakeAlpaca()
        b = AlpacaPaper(CREDS, transport=fa)
        o = b.submit_limit("SPY", "buy", 1.234567, 776.99, "day", "cid-1")
        self.assertEqual(o["type"], "limit")
        with self.assertRaises(guard.BrokerGuardError):
            b.submit_limit("SPY", "buy", 1, 1, "day", "")
        with self.assertRaises(guard.BrokerGuardError):
            b.submit_limit("SPY", "short", 1, 1, "day", "c")

    def test_round_limit_and_reference(self):
        self.assertEqual(round_limit(776.993, "buy"), 776.99)
        self.assertEqual(round_limit(776.991, "sell"), 777.0)
        self.assertEqual(round_limit(0.123456, "buy"), 0.1234)
        self.assertEqual(reference_price({"dailyBar": {"c": 5, "t": "2026"}})[0], 5.0)
        self.assertEqual(reference_price({"latestTrade": {"p": 6, "t": "x"}})[0], 6.0)
        self.assertEqual(reference_price({})[0], None)

    def test_market_data_in_memory_only(self):
        src = (ROOT / "agent/broker/market_data.py").read_text()
        for bad in ("open(", "write_text", "write_bytes", "json.dump(", "to_csv", "sqlite"):
            self.assertNotIn(bad, src)


class RiskGate(unittest.TestCase):
    def ctx(self, **kw):
        c = {"equity": 100000, "cash_free": 100000, "gross_committed": 0, "held_qty": 0, "pending_sell_qty": 0, "orders_today": 0,
             "turnover_today": 0, "allow_list": {"SPY"}, "dd": 0.0, "killed": None, "bought_today": set(), "exploratory_after": 0.03}
        c.update(kw)
        return c

    def order(self, **kw):
        o = {"symbol": "SPY", "side": "buy", "qty": 3, "limit_price": 776.99, "ref_price": 773.13, "tier": "exploratory", "tier_weight_after": 0.023}
        o.update(kw)
        return o

    def test_ok(self):
        self.assertEqual(risk.check_order(self.order(), self.ctx()), [])

    def test_caps(self):
        chk = lambda o, c: " | ".join(risk.check_order(o, c))
        self.assertIn("leverage", chk(self.order(qty=10), self.ctx(gross_committed=95000)))
        self.assertIn("free cash", chk(self.order(), self.ctx(cash_free=100)))
        self.assertIn("10%", chk(self.order(qty=20), self.ctx()))
        self.assertIn("order cap", chk(self.order(), self.ctx(orders_today=30)))
        self.assertIn("turnover", chk(self.order(), self.ctx(turnover_today=49000)))
        self.assertIn("+0.5%", chk(self.order(limit_price=780), self.ctx()))
        self.assertIn("allow-list", chk(self.order(symbol="XYZ"), self.ctx()))
        self.assertIn("brake", chk(self.order(), self.ctx(dd=-0.21)))
        self.assertIn("tier cap", chk(self.order(tier_weight_after=0.05), self.ctx()))
        self.assertIn("exploratory total", chk(self.order(), self.ctx(exploratory_after=0.16)))
        self.assertIn("dev_supported", str(risk.LIMITS.caps))
        self.assertIn("tier cap", chk(self.order(tier="dev_supported", tier_weight_after=0.06), self.ctx()))
        self.assertIn("kill", chk(self.order(), self.ctx(killed="x")))
        self.assertIn("limit orders", chk(self.order(type="market"), self.ctx()))

    def test_no_short_and_no_round_trip(self):
        s = self.order(side="sell", limit_price=770, qty=2)
        self.assertIn("no shorting", " ".join(risk.check_order(s, self.ctx(held_qty=1))))
        self.assertIn("round trip", " ".join(risk.check_order(s, self.ctx(held_qty=5, bought_today={"SPY"}))))
        self.assertEqual(risk.check_order(s, self.ctx(held_qty=5)), [])
        self.assertIn("-0.5%", " ".join(risk.check_order({**s, "limit_price": 760}, self.ctx(held_qty=5))))


class Signals(unittest.TestCase):
    def test_basket_subset_rule(self):
        with tempfile.TemporaryDirectory() as d:
            raw = signals.raw_targets(make_paper_ledger(Path(d)))
            info = {s: {"status": "active", "tradable": True} for s in ("AAA", "BBB", "CCC", "EEE")}
            info["DDD"] = {"status": "inactive", "tradable": False}
            refs = {"AAA": (10, ""), "BBB": (20, ""), "CCC": (4, ""), "DDD": (50, ""), "EEE": (30, "")}
            t, notes = signals.expand(raw, info, refs, n_basket=2)
            basket = [x for x in t if x["thesis_id"] == "H-EV3M"]
            self.assertEqual([x["symbol"] for x in basket], ["AAA", "BBB"])        # CCC < $5, DDD not tradable
            self.assertAlmostEqual(sum(x["weight"] for x in basket), 0.05)
            self.assertEqual({x["symbol"] for x in t} - {"AAA", "BBB"}, {"SPY", "ETH/USD"})
            self.assertEqual(len(notes[0]["skipped"]), 2)
            tb, _ = signals.expand(raw, info, refs, n_basket=2, brake=True)
            self.assertAlmostEqual(sum(x["weight"] for x in tb if x["thesis_id"] == "H-EV3M"), 0.025)


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name)
        self.pl = make_paper_ledger(self.p)
        self.kill = self.p / "KILL"

    def tearDown(self):
        self.d.cleanup()

    def cycle(self, fa, submit=True, **kw):
        b = AlpacaPaper(CREDS, transport=fa)
        return Cycle(broker=b, data=AlpacaData(CREDS, transport=fa), ledger=BrokerLedger(self.p / "broker.jsonl"), paper_ledger=self.pl,
                     submit=submit, kill_file=self.kill, summary_dir=self.p / "sum", sleep=lambda s: None, basket_n=3,
                     now=lambda: datetime(2026, 10, 21, 22, 30, tzinfo=timezone.utc), **kw)

    def test_dry_run_writes_nothing(self):
        fa = FakeAlpaca()
        out = self.cycle(fa, submit=False).run()
        self.assertEqual(len(out["plan"]), 2 + 3)
        self.assertFalse((self.p / "broker.jsonl").exists())
        self.assertFalse(any(m == "POST" for m, _ in fa.calls))

    def test_submit_ledger_before_submit_reconcile_and_idempotent(self):
        fa = FakeAlpaca()
        out = self.cycle(fa).run()
        self.assertEqual(len(out["results"]), 5)
        self.assertTrue(out["recon"]["ok"], out["recon"])
        es = BrokerLedger(self.p / "broker.jsonl").entries()
        types = [e["record_type"] for e in es]
        self.assertEqual(types[0], "open")
        for cid in {e["cid"] for e in es if e["record_type"] == "ack"}:
            i_int = next(i for i, e in enumerate(es) if e["record_type"] == "intent" and e["cid"] == cid)
            i_ack = next(i for i, e in enumerate(es) if e["record_type"] == "ack" and e["cid"] == cid)
            self.assertLess(i_int, i_ack)
        self.assertIn("fill", types)                                            # ETH filled immediately
        self.assertIn("fee_adjust", types)                                      # 0.25% crypto fee booked in the coin
        st = BrokerLedger(self.p / "broker.jsonl").state()
        self.assertAlmostEqual(st["positions"]["ETHUSD"]["qty"], fa.positions["ETHUSD"]["qty"], places=9)
        eth = next(r for r in out["results"] if r["symbol"] == "ETH/USD")
        self.assertEqual(eth["tif"], "gtc")
        self.assertTrue(all(r["tif"] == "day" for r in out["results"] if r["symbol"] != "ETH/USD"))
        posts = sum(1 for m, _ in fa.calls if m == "POST")
        out2 = self.cycle(fa).run()                                             # same trading date + phase -> no new orders
        self.assertTrue(out2["done_before"])
        self.assertEqual(sum(1 for m, _ in fa.calls if m == "POST"), posts)
        self.assertTrue(BrokerLedger(self.p / "broker.jsonl").verify().ok)
        gross = sum(r["qty"] * r["limit"] for r in out["results"])
        self.assertLessEqual(gross, 100000 * 0.10)
        self.assertTrue((self.p / "sum").exists())

    def test_kill_file_blocks_orders(self):
        self.kill.write_text("PARA\n")
        fa = FakeAlpaca()
        out = self.cycle(fa).run()
        self.assertTrue(out["killed"])
        self.assertFalse(any(m == "POST" for m, _ in fa.calls))

    def test_three_rejects_trigger_kill(self):
        fa = FakeAlpaca(reject={"SPY", "AAA", "BBB", "EEE"})
        out = self.cycle(fa).run()
        self.assertTrue(self.kill.exists())
        self.assertEqual(sum(1 for r in out["results"] if r["status"] == "rejected"), 3)

    def test_reconciliation_mismatch_triggers_kill(self):
        fa = FakeAlpaca()
        fa.positions["ZZZ"] = {"qty": 5, "cls": "us_equity", "cost": 50}
        out = self.cycle(fa).run()
        self.assertTrue(out["killed"])
        self.assertFalse(any(m == "POST" for m, _ in fa.calls))

    def test_dry_run_late_fill_is_not_a_false_kill(self):
        """26 Oct incident: a fill that landed after --submit must not kill a later --dry-run."""
        fa = FakeAlpaca()
        first = self.cycle(fa, submit=True).run()
        self.assertFalse(first["killed"], first["recon"])
        oid = next(i for i, o in fa.orders.items() if o["symbol"] == "SPY")
        o = fa.orders[oid]
        qty, px = float(o["qty"]), float(o["limit_price"])
        o.update(status="filled", filled_qty=o["qty"], filled_avg_price=o["limit_price"])
        fa.cash -= qty * px
        fa.positions["SPY"] = {"qty": qty, "cls": "us_equity", "cost": qty * px}
        dry = self.cycle(fa, submit=False).run()
        self.assertFalse(dry["killed"], dry["recon"])
        self.assertTrue(dry["recon"]["ok"], dry["recon"])
        self.assertGreaterEqual(dry["recon"].get("unsynced_fills") or 0, 1)
        self.assertFalse(self.kill.exists())
        spy_fills = [e for e in BrokerLedger(self.p / "broker.jsonl").entries()
                     if e["record_type"] == "fill" and e.get("symbol") == "SPY"]
        self.assertEqual(spy_fills, [])

    def test_drawdown_stop_flattens(self):
        fa = FakeAlpaca()
        self.cycle(fa).run()
        fa.cash -= 40000                                                        # simulate a -40% loss
        fa.positions.clear(); fa.cash = 60000
        led = BrokerLedger(self.p / "broker.jsonl")
        # ledger replay must agree with the broker for this synthetic check: rebuild a ledger with a high peak only
        led2 = BrokerLedger(self.p / "b2.jsonl")
        led2.append({"record_type": "open", "start_cash": 60000.0, "start_equity": 60000.0})
        led2.append({"record_type": "mark", "equity": 100000.0, "trading_date": "x"})
        fa2 = FakeAlpaca(); fa2.cash = 60000.0
        b = AlpacaPaper(CREDS, transport=fa2)
        out = Cycle(broker=b, data=AlpacaData(CREDS, transport=fa2), ledger=led2, paper_ledger=self.pl, submit=True, kill_file=self.kill,
                    summary_dir=self.p / "sum", sleep=lambda s: None, basket_n=3).run()
        self.assertTrue(out["killed"])
        self.assertTrue(self.kill.exists())
        self.assertFalse(any(m == "POST" for m, _ in fa2.calls))

    def test_session_info(self):
        s = session_info({"is_open": True, "next_open": "2026-10-23T09:30:00-04:00", "next_close": "2026-10-22T16:00:00-04:00"},
                         datetime(2026, 10, 22, 13, 40, tzinfo=timezone.utc))
        self.assertEqual(s["trading_date"], "2026-10-22")
        self.assertAlmostEqual(s["mins_since_open"], 10)


class PublicationGate(unittest.TestCase):
    def test_alpaca_secret_values_scanned(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("bp", ROOT / "scripts/build_publication.py")
        bp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bp)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.env"
            p.write_text(f"ALPACA_PAPER_KEY_ID={KID}\nALPACA_PAPER_SECRET_KEY={SEC}\n")
            os.chmod(p, 0o600)
            with mock.patch.dict(
                os.environ,
                {
                    "INVEST_AGENT_ALPACA_ENV_FILE": str(p),
                    "ALPACA_PAPER_KEY_ID": "",
                    "ALPACA_PAPER_SECRET_KEY": "",
                },
                clear=False,
            ):
                # Drop empty overrides so the 0600 file wins over a live shell env.
                for k in ("ALPACA_PAPER_KEY_ID", "ALPACA_PAPER_SECRET_KEY"):
                    if not os.environ.get(k):
                        os.environ.pop(k, None)
                vals = bp.secret_values()
        self.assertEqual(vals.get("ALPACA_PAPER_KEY_ID"), KID)
        self.assertEqual(vals.get("ALPACA_PAPER_SECRET_KEY"), SEC)


if __name__ == "__main__":
    unittest.main()
