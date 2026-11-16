"""D-161: pending report is written when the pipeline waits on host answers."""
import json
import unittest
from pathlib import Path

from agent.daily.report_pending import ROLE_PT, build, write_if_missing


class PendingReport(unittest.TestCase):
    def _layout(self, root: Path, as_of: str = "2026-11-09"):
        d = root / "daily" / as_of
        d.mkdir(parents=True)
        (d / "agents").mkdir()
        (d / "manifest.json").write_text(json.dumps({
            "status": "awaiting_host_response",
            "information_cutoff": "2026-11-09T08:17:23+00:00",
            "dac_packet": f"debate/{as_of}/00_pacote.json",
            "stages": [{"stage": "inputs", "status": "ok", "wall_s": 1},
                       {"stage": "bundle", "status": "ok", "wall_s": 2},
                       {"stage": "agents", "status": "awaiting_host_response", "wall_s": 0.05}],
            "free_evidence": {"prices": 55, "news": 1, "gaps": ["news: GDELT HTTP 429 after retries"]},
        }))
        (d / "agents" / "run.json").write_text(json.dumps({
            "dag": {"roles": list(ROLE_PT)},
            "outputs": [],
        }))
        pk = root / "debate" / as_of
        pk.mkdir(parents=True)
        (pk / "00_pacote.json").write_text(json.dumps({
            "model_questions": {"questions": {
                "ust10y_vol_5d": {"p_use": 0.69, "pit_climatology": 0.49,
                                  "verdict_vs_climatology": "better", "made": "2026-11-06"}
            }}
        }))
        return d

    def test_build_marks_roles_pending_and_cites_only_existing_numbers(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._layout(root)
            text = build(root, "2026-11-09")
            self.assertIn("publicado com secções pendentes", text)
            self.assertIn("awaiting_host_response", text)
            self.assertIn("**pendente**", text)
            self.assertIn("ust10y_vol_5d", text)
            self.assertIn("0.69", text)
            self.assertIn("GDELT HTTP 429", text)
            self.assertIn("Nenhuma secção pendente foi preenchida", text)
            self.assertNotIn("Concluída", text)

    def test_write_if_missing_does_not_overwrite_a_complete_report(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = self._layout(root)
            (d / "report.md").write_text("# Relatório completo\n", encoding="utf-8")
            info = write_if_missing(root, "2026-11-09")
            self.assertFalse(info["wrote_report"])
            self.assertEqual((d / "report.md").read_text(encoding="utf-8"), "# Relatório completo\n")
            self.assertIn("pendente", (d / "report.pending.md").read_text(encoding="utf-8"))

    def test_write_if_missing_creates_report_md(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = self._layout(root)
            info = write_if_missing(root, "2026-11-09")
            self.assertTrue(info["wrote_report"])
            self.assertTrue((d / "report.md").exists())
            self.assertIn("**pendente**", (d / "report.md").read_text(encoding="utf-8"))

    def test_write_if_missing_refreshes_a_pending_report(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = self._layout(root)
            (d / "report.md").write_text(
                "# Relatório diário 2026-11-09 (publicado com secções pendentes)\n\nEstado do pipeline: failed. "
                "Corte de informação: —. Pacote do DAC: `—`.\n",
                encoding="utf-8")
            info = write_if_missing(root, "2026-11-09")
            self.assertTrue(info["wrote_report"])
            text = (d / "report.md").read_text(encoding="utf-8")
            self.assertIn("2026-11-09T08:17:23+00:00", text)
            self.assertIn("ust10y_vol_5d", text)

    def test_build_recovers_cutoff_and_holdings_from_a_thin_manifest(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / "daily" / "2026-11-10"
            d.mkdir(parents=True)
            (d / "manifest.json").write_text(json.dumps({
                "status": "failed",
                "errors": ["ValueError: tool insider not in catalog"],
            }))
            pk = root / "debate" / "2026-11-10"
            pk.mkdir(parents=True)
            (pk / "00_pacote.json").write_text(json.dumps({
                "information_cutoff": "2026-11-10T07:42:51+00:00",
                "prices": [{"output_id": "T:price:validated:iex:IEF:2026-11-09"}],
                "price_series": [],
                "rates": [],
                "fx": [],
                "fed": [],
                "policy_odds": [],
                "positioning": [],
                "news": [],
                "gaps": ["x_narrative: STALE drop from 2026-11-09"],
                "holdings": {"evidence_id": "E:portfolio:holdings",
                             "content": {"cash": 29808.37, "positions": [{"symbol": "IEF", "qty": 1}],
                                         "source": "alpaca_paper_positions"}},
                "model_questions": {"questions": {
                    "ust10y_vol_5d": {"p_use": 0.67, "pit_climatology": 0.49,
                                      "verdict_vs_climatology": "better", "made": "2026-11-09"}
                }},
            }))
            text = build(root, "2026-11-10")
            self.assertIn("2026-11-10T07:42:51+00:00", text)
            self.assertIn("debate/2026-11-10/00_pacote.json", text)
            self.assertIn("ValueError: tool insider not in catalog", text)
            self.assertIn("prices: 1", text)
            self.assertIn("posições: 1", text)
            self.assertIn("29808.37", text)
            self.assertIn("**pendente**", text)
            self.assertNotIn("Concluída", text)


if __name__ == "__main__":
    unittest.main()
