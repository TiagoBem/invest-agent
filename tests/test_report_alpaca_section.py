"""Read-only Alpaca paper section of the daily v3 report (agent/broker/report_section.py) and the v3 no-re-entry fix (D-105)."""
import re, unittest
from datetime import datetime, timezone
from pathlib import Path

from agent.broker import report_section as RS

ROOT = Path(__file__).resolve().parents[1]


class FakeBroker:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def _c(self, n):
        self.calls.append(n)
        if self.fail == n:
            raise RuntimeError("boom PKSECRETSECRETSECRET")

    def account(self):
        self._c("account")
        return {"equity": "99951.30", "last_equity": "100000", "cash": "98235.56", "long_market_value": "1715.74", "status": "ACTIVE"}

    def positions(self):
        self._c("positions")
        return [{"symbol": "ETHUSD", "qty": "0.706646157", "avg_entry_price": "2490.685", "current_price": "2428.008",
                 "market_value": "1715.742522", "unrealized_pl": "-44.290462", "unrealized_plpc": "-0.02516"}]

    def orders(self, status="open", **kw):
        self._c(f"orders:{status}")
        return [{"symbol": "SPY", "side": "buy", "qty": "3.88033", "limit_price": "776.99", "notional": None},
                {"symbol": "KROS", "side": "buy", "qty": "17.905102", "limit_price": "11.22", "notional": None}]

    def clock(self):
        self._c("clock")
        return {"is_open": False, "next_open": "2026-10-22T09:30:00-04:00"}

    def __getattr__(self, name):  # any write method would be a bug
        raise AssertionError(f"write/unknown call {name}")


NOW = datetime(2026, 10, 22, 7, 45, tzinfo=timezone.utc)


class TestAlpacaSection(unittest.TestCase):
    def test_content_and_read_only(self):
        b = FakeBroker()
        L = RS.section_pt(b, start_equity=100000.0, now=NOW, heading="## 7.")
        t = "\n".join(L)
        self.assertEqual(L[0], "## 7. Conta de testes Alpaca (dinheiro fictício, só leitura)")
        self.assertEqual(b.calls, ["account", "positions", "orders:open", "clock"])
        self.assertIn("08:45 de Lisboa", t)
        self.assertIn("99 951.30 USD", t); self.assertIn("−48.70 USD, −0.05% desde o início", t)
        self.assertIn("ETHUSD 0.706646 un.", t); self.assertIn("−44.29 USD / −2.52%", t)
        self.assertIn("2 de compra", t); self.assertIn("22/10 14:30 de Lisboa", t)
        self.assertIn("SPY ≈3 015", t)

    def test_failure_degrades_and_redacts(self):
        from agent.broker import guard
        saved = guard.secret_values
        guard.secret_values = lambda path=None: {"ALPACA_PAPER_KEY_ID": "PKSECRETSECRETSECRET"}
        try:
            L = RS.section_pt(FakeBroker(fail="positions"), now=NOW)
        finally:
            guard.secret_values = saved
        t = "\n".join(L)
        self.assertIn("Indisponível agora", t)
        self.assertNotIn("PKSECRETSECRETSECRET", t)

    def test_empty_account(self):
        class E(FakeBroker):
            def positions(self):
                return []
            def orders(self, status="open", **kw):
                return []
        t = "\n".join(RS.section_pt(E(), now=NOW))
        self.assertIn("**Posições:** nenhuma", t); self.assertIn("**Ordens em aberto:** nenhuma", t)

    def test_section_module_has_no_write_calls(self):
        src = (ROOT / "agent/broker/report_section.py").read_text()
        self.assertIsNone(re.search(r"\.(submit_limit|cancel|cancel_all|close_position|trigger_kill|write_text|write_bytes)\(|BrokerLedger\([^)]*\)\.append", src))
        self.assertNotIn('open(', src.replace("o.get(", "").replace('"open"', "").replace("st[\"open\"]", ""))


class TestV3NoReentry(unittest.TestCase):
    def test_generator_skips_held_assets(self):
        src = (ROOT / "scripts/daily_report_v3.py").read_text()
        self.assertRegex(src, r"if hp:\n\s+continue")
        self.assertIn("RS.section_pt(", src)
        self.assertIn("--no-alpaca", src)


if __name__ == "__main__":
    unittest.main()
