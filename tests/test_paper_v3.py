"""Paper ledger (hash chain, replay), half-Kelly sizing with drawdown brake, perspectives consensus."""
import tempfile, unittest
from pathlib import Path

from agent.paper import sizing as SZ
from agent.paper.ledger import PaperLedger
from agent.views import perspectives as PV


class TestSizing(unittest.TestCase):
    def test_half_kelly_and_caps(self):
        s = SZ.size(0.02, 0.20, "exploratory")
        self.assertAlmostEqual(s["full_kelly"], 0.5); self.assertAlmostEqual(s["half_kelly"], 0.25)
        self.assertEqual(s["weight"], SZ.CAPS["exploratory"])
        self.assertTrue(s["notes"])

    def test_brakes(self):
        self.assertAlmostEqual(SZ.size(0.02, 0.2, "exploratory", -0.21)["weight"], SZ.CAPS["exploratory"] * 0.5)
        self.assertEqual(SZ.size(0.02, 0.2, "exploratory", -0.31)["weight"], 0.0)

    def test_total_exploratory_cap(self):
        w = SZ.scale_exploratory({k: 0.03 for k in "abcdefgh"})
        self.assertAlmostEqual(sum(w.values()), SZ.EXPLORATORY_TOTAL)

    def test_edge_shrink(self):
        self.assertAlmostEqual(SZ.exploratory_edge(2.0, 0.2), 0.5 * 0.25 * 0.2)


class TestLedger(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            L = PaperLedger(Path(d) / "l.jsonl")
            L.open("P1", 10000.0, {}, {})
            L.enter(position_id="p1", asset="SPY", side="long", qty=2.0, price=500.0, price_ccy="USD", fx_eur=0.9, eur_amount=900.0, date="2026-10-20")
            with self.assertRaises(ValueError):
                L.enter(position_id="p2", asset="QQQ", side="long", qty=1, price=1, price_ccy="USD", fx_eur=1, eur_amount=99999, date="x")
            L.mark("2026-10-21", {"SPY": 550.0}, {"USD": 0.9}, None)
            st = L.state()
            self.assertAlmostEqual(st["equity_eur"], 9100 + 2 * 550 * 0.9)
            L.exit("p1", "2026-10-22", 450.0, 0.9, "test")
            st = L.state()
            self.assertAlmostEqual(st["closed"][0]["exit"]["pnl_eur"], 2 * 450 * 0.9 - 900)
            self.assertAlmostEqual(st["equity_eur"], 10000 - 90)
            self.assertTrue(L.verify().ok)
            with self.assertRaises(ValueError):
                L.open("P2", 1, {}, {})


class TestPerspectives(unittest.TestCase):
    def test_price_views_and_consensus(self):
        ms = [(f"2025-{m:02d}-28", 100 * 1.02 ** m) for m in range(1, 13)] + [("2026-01-30", 130.0), ("2026-02-27", 131.0)]
        v = PV.price_views(ms)
        self.assertGreater(v["momentum"][0], 0); self.assertEqual(v["trend"][0], 1.0)
        c = PV.consensus({k: x for k, x in v.items() if not k.startswith("_")})
        self.assertGreaterEqual(c["bulls"], 2)

    def test_theory_evidence_strings(self):
        self.assertIn("rejeitada", PV.theory_evidence("carry", {"H-F2R": "rejected_in_development"}))
        self.assertEqual(PV.theory_evidence("sentiment", {}), "não testada por nós")


if __name__ == "__main__":
    unittest.main()
