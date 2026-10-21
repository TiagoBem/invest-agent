import importlib.util
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("drv2", ROOT / "scripts/daily_report_v2.py")
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
HAVE = (ROOT / "daily").exists() and Path("/workspace/data-cache/cftc/parsed").exists()


@unittest.skipUnless(HAVE, "needs local daily run + COT store")
class T(unittest.TestCase):
    def test_no_opportunity_and_no_forbidden_words(self):
        md = M.build(ROOT, datetime(2026, 10, 21, 1, 0, tzinfo=ZoneInfo("Europe/Lisbon")), with_f2=False)
        self.assertIn("não há nenhuma oportunidade suficientemente suportada", md)
        self.assertFalse(M.FORBIDDEN.findall(md))
        self.assertIn("grau **C**", md)

    def test_cot_pit_cutoff(self):
        before = M.cot_snapshot("2026-10-16T19:29:59Z")
        after = M.cot_snapshot("2026-10-16T19:30:00Z")
        self.assertTrue(all(r["as_of"] == "2026-10-06" for r in before))
        self.assertTrue(all(r["as_of"] == "2026-10-13" for r in after))

    def test_transparency_sections(self):
        md = M.build(ROOT, datetime(2026, 10, 21, 10, 0, tzinfo=ZoneInfo("Europe/Lisbon")), with_f2=False)
        for k in ("## 0. Estado dos dados", "ao vivo (obtido neste run)", "Falhas de actualização neste run", "Análises afectadas",
                  "Novas neste run", "Registadas anteriormente", "[FACTO]", "[ESTIMATIVA]", "[HIPÓTESE]", "[OPINIÃO DO AGENTE]",
                  "Valuation:", "Catalisadores:", "Invalidação:", "Horizonte:", "Incerteza", "Fontes:", "Como ler uma tese"):
            self.assertIn(k, md, k)

    def test_forbidden_guard(self):
        self.assertTrue(M.FORBIDDEN.findall("Recomendamos comprar"))


if __name__ == "__main__":
    unittest.main()


class DataStatusSynthetic(unittest.TestCase):
    def test_live_cached_unavailable(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            run = Path(d) / "daily" / "2026-10-22"
            run.mkdir(parents=True)
            (run / "inputs.json").write_text(json.dumps({"information_cutoff": "2026-10-22T08:30:00+01:00", "sec_status": "configured", "fetch_failures": [{"source_key": "x"}],
                "snapshots": {"a": {"status": "ok", "snapshot_id": "S1", "source_key": "us_treasury:2026", "retrieved_at_utc": "2026-10-22T07:30:00Z"},
                              "b": {"status": "ok", "snapshot_id": "S2", "pinned_fallback": True, "fallback_reason": "http 503", "source_key": "sec_frames:R", "retrieved_at_utc": "2026-10-20T14:00:00Z"},
                              "c": {"status": "unavailable", "snapshot_id": None, "source_key": "ecb", "error": "timeout"}}}))
            (run / "manifest.json").write_text(json.dumps({"health": "degraded", "errors": []}))
            ds = M.data_status(Path(d), "2026-10-22")
            self.assertEqual([r["name"] for r in ds["live"]], ["a"])
            self.assertEqual([r["name"] for r in ds["cached"]], ["b"])
            self.assertEqual([r["name"] for r in ds["unavailable"]], ["c"])
            self.assertEqual(len(ds["fetch_failures"]), 1)
            self.assertEqual(M.lis("2026-10-22T07:30:00Z"), "2026-10-22 08:30 (Lisboa)")
