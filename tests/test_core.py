"""Multi-asset core: contracts/licence enforcement, instruments, observations,
validation, point-in-time leakage guard."""
import unittest
from pathlib import Path

from agent.core import contracts as C
from agent.core.instruments import ASSET_CLASSES, ASSET_CLASS_STATUS, Instrument, InstrumentError, fx_pair
from agent.core.observations import Observation, ObservationError
from agent.core.pit import LeakageError, PointInTimeStore
from agent.core.validation import dedupe_exact, validate_series
from agent.snapshots import SnapshotStore
from tests.helpers import FakeFetcher, TempBase


def obs(t="2025-01-02", v=1.0, pub=None, sid="S", **kw):
    ot = f"{t}T17:00:00+00:00"
    return Observation(sid, "close", v, "USD", "USD", "daily", ot, pub or ot, ot, None, "synthetic", None, **kw)


class Licence(unittest.TestCase):
    def test_permission_matrix(self):
        self.assertEqual(C.require("sec_edgar", "storage")["decision"], "allowed")
        self.assertEqual(C.require("us_treasury", "redistribution")["decision"], "allowed")
        for perm in ("storage", "redistribution", "ai_use"):
            with self.assertRaises(C.LicenceError):
                C.require("fred", perm)
            with self.assertRaises(C.LicenceError):     # False can't be overridden
                C.require("fred", perm, override_reason="please")
        with self.assertRaises(C.LicenceError):
            C.require("yahoo_chart", "storage")          # unknown -> refused without override
        self.assertEqual(C.require("yahoo_chart", "storage", "local research")["decision"], "allowed_terms_unverified")
        with self.assertRaises(C.LicenceError):
            C.require("yahoo_chart", "redistribution", "x")
        with self.assertRaises(C.LicenceError):
            C.require("no_such_source", "storage")

    def test_snapshot_store_refuses_fred_before_network(self):
        calls = []

        def fetcher(url, **kw):
            calls.append(url)
            raise AssertionError("must not fetch")
        with TempBase() as d:
            st = SnapshotStore(d)
            with self.assertRaises(C.LicenceError):
                st.fetch_and_store("fred:DGS10", "https://fred.stlouisfed.org/x", "csv", fetcher=fetcher)
            with self.assertRaises(C.LicenceError):
                st.fetch_and_store("yahoo_chart:X", "https://example.invalid/y", "json", fetcher=fetcher)
            self.assertEqual(calls, [])
            self.assertFalse((Path(d) / "data" / "snapshots" / "fred_DGS10").exists())
            e = st.fetch_and_store("yahoo_chart:X", "u", "json", fetcher=FakeFetcher({"u": b"{}"}), licence_override="test")
            self.assertEqual(e["licence_decision"]["decision"], "allowed_terms_unverified")

    def test_every_contract_complete(self):
        for c in C.CONTRACTS.values():
            self.assertIn(c.terms_status, ("read", "partially_read", "not_read"))
            for p in C.PERMISSIONS:
                self.assertIn(getattr(c, p), (True, False, None))
            if c.terms_status == "not_read":
                self.assertIsNot(c.allowed_redistribution, True, c.source_id)


class Instruments(unittest.TestCase):
    def test_required_fields_per_class(self):
        self.assertEqual(set(ASSET_CLASSES), set(ASSET_CLASS_STATUS))
        Instrument("EQ:AAPL", "equity", "Apple", currency="USD", identifiers={"sec_cik": "0000320193"})
        Instrument("GB:UST2035", "govt_bond", "UST", currency="USD", issuer="US Treasury", maturity="2035-08-15")
        with self.assertRaises(InstrumentError):
            Instrument("GB:X", "govt_bond", "no maturity", currency="USD", issuer="X")
        with self.assertRaises(InstrumentError):
            Instrument("CB:X", "corp_bond", "no coupon", currency="USD", issuer="X", maturity="2030-01-01")
        Instrument("CB:Z", "corp_bond", "zero coupon", currency="USD", issuer="X", maturity="2030-01-01", coupon_rate=0.0)
        with self.assertRaises(InstrumentError):
            Instrument("X", "derivative", "?")
        with self.assertRaises(InstrumentError):
            fx_pair("EUR", "EUR")
        self.assertEqual(fx_pair("EUR", "USD").instrument_id, "FX:EURUSD")
        Instrument("CR:BTCUSD", "crypto", "Bitcoin", base_currency="BTC", quote_currency="USD")
        with self.assertRaises(InstrumentError):
            Instrument("CM:GOLD", "commodity", "Gold", currency="USD")   # unit required


class Observations(unittest.TestCase):
    def test_rules(self):
        with self.assertRaises(ObservationError):
            obs(v=None)                                   # missing needs a reason
        obs(v=None, missing_reason="holiday")
        with self.assertRaises(ObservationError):
            obs(v=float("nan"))
        with self.assertRaises(ObservationError):
            obs(pub="2025-01-01T00:00:00+00:00")          # published before observed
        with self.assertRaises(ObservationError):
            Observation("S", "c", 1.0, "USD", "USD", "daily", "2025-01-02T00:00:00", "2025-01-02T00:00:00",
                        "2025-01-02T00:00:00", None, "synthetic", None)   # naive time
        with self.assertRaises(ObservationError):
            obs(kind="model_estimate")                    # estimate needs model + inputs
        with self.assertRaises(ObservationError):
            obs(model_version="m1", inputs=("x",))         # observed can't carry model fields
        e = obs(kind="model_estimate", model_version="m0", inputs=("S|close|t",))
        t = e.transformed(2.0, "x2")
        self.assertEqual(t.transformations, ("x2",))

    def test_validation_and_dedup(self):
        a, b, c = obs("2025-01-02", 1.0), obs("2025-01-02", 1.0), obs("2025-01-03", 2.0)
        conflict = obs("2025-01-03", 2.5)
        gap = obs("2025-01-20", 3.0)
        res = validate_series([a, b, c, conflict, gap], max_gap_days=5)
        kinds = {(r["check"], r["status"]) for r in res}
        self.assertIn(("duplicate", "warn"), kinds)
        self.assertIn(("duplicate", "fail"), kinds)
        self.assertIn(("gap", "warn"), kinds)
        self.assertEqual(len(dedupe_exact([a, b, c, conflict])), 3)   # conflict kept for a human
        eur = Observation("S", "close", 1.0, "EUR", "EUR", "daily", a.observation_time, a.publication_time,
                          a.effective_time, None, "synthetic", None)
        self.assertIn("unit_consistency", {r["check"] for r in validate_series([a, eur])})


class PointInTime(unittest.TestCase):
    def setUp(self):
        self.s = PointInTimeStore([
            obs("2025-01-02", 100.0, pub="2025-01-03T00:00:00+00:00"),
            obs("2025-01-02", 101.0, pub="2025-02-01T00:00:00+00:00"),   # revision
            obs("2025-01-03", 102.0, pub="2025-01-04T00:00:00+00:00"),
        ])

    def test_leakage_guard(self):
        v = self.s.view("2025-01-03T12:00:00+00:00")
        self.assertEqual(v.get("S", "close", "2025-01-02T17:00:00+00:00").value, 100.0)
        with self.assertRaises(LeakageError):
            v.get("S", "close", "2025-01-03T17:00:00+00:00")
        self.assertEqual([o.value for o in v.history("S", "close")], [100.0])
        self.assertEqual(v.latest("S", "close").value, 100.0)

    def test_revisions_respect_vintage(self):
        self.assertEqual(self.s.view("2025-03-01T00:00:00+00:00").get("S", "close", "2025-01-02T17:00:00+00:00").value, 101.0)
        with self.assertRaises(LeakageError):
            self.s.view("2025-01-01T00:00:00+00:00").latest("S", "close")


if __name__ == "__main__":
    unittest.main()


class SecUserAgent(unittest.TestCase):
    def test_sec_fails_closed_without_contact(self):
        import os
        from unittest import mock
        from agent.common import config, fetch
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": ""}):
            r = fetch.fetch("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json")
            self.assertEqual(r.status, "blocked_config")
            self.assertEqual(r.attempts, 0)
            self.assertIn("SEC_CONTACT_EMAIL", r.error)
            self.assertNotIn("example", config.user_agent("https://home.treasury.gov/x"))
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "pilot@example.invalid"}):
            self.assertIsNone(config.sec_contact_email())       # placeholder never accepted as valid
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest@mail.org"}):
            self.assertIn("unittest@mail.org", config.user_agent("https://www.sec.gov/x"))
