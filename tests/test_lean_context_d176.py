import json
import re
import tempfile
import unittest
from pathlib import Path

from agent.debate import lean_context as L
from agent.debate.node_contracts import validate

REPO = Path(__file__).resolve().parents[1]


def packet():
    return {"schema": "dac_packet/1", "as_of": "2026-11-17", "note": "small",
            "price_series": [{"symbol": f"S{i}", "closes": list(range(200))} for i in range(20)],
            "model_questions": {"rule": "r", "questions": {"q1": {"p_use": 0.5, "verdict": "worse", "x": "y" * 5000}},
                                "channels": {"questions": {"eurusd_dir_5d": {"rf": {"promoted": False}}}}}}


class Lean(unittest.TestCase):
    def test_split_is_lossless_and_small(self):
        p = packet()
        core, sec = L.split(p)
        self.assertTrue(L.verify_split(p, core, sec))
        self.assertIn("price_series", sec)
        self.assertIn("note", core["inline"])
        self.assertEqual(validate("dac_core_packet/1", core), [])
        self.assertEqual(core["model_questions_digest"]["questions"]["q1"]["p_use"], 0.5)
        m = L.measure(p)
        self.assertGreater(m["reduction_pct"], 50)
        self.assertTrue(m["lossless"])

    def test_write_split_files_hash_match(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "00_pacote.json"
            src.write_text(json.dumps(packet()))
            out = L.write_split(src, Path(d) / "lean")
            core = json.loads((Path(d) / "lean" / "00_core.json").read_text())
            for e in core["ondemand"]:
                body = (Path(d) / "lean" / e["path"]).read_text()
                self.assertEqual(L._sha(body), e["sha256"])
            self.assertTrue(out["lossless"])

    def test_core_doctrine_short_and_covers_every_section(self):
        core = (REPO / "docs" / "doctrine" / "CORE_DOCTRINE.md").read_text()
        full = (REPO / "docs" / "doctrine" / "DAC_DOCTRINE.md").read_text()
        self.assertLess(len(core), 0.5 * len(full))
        ver = re.search(r"version (\S+) -->", full).group(1)
        self.assertIn(ver, core)  # core is tied to the doctrine version it summarises
        moved = (REPO / "docs" / "doctrine" / "CORE_DOCTRINE_MAP.md").read_text()
        for h in re.findall(r"^## (.+)$", full, re.M):
            self.assertIn(h.split(" (")[0], moved)


if __name__ == "__main__":
    unittest.main()
