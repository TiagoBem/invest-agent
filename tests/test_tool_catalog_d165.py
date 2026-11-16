"""D-165: every role tool exists in its catalog; every emitted tool output is catalogued."""
import json
import unittest
from datetime import date, timedelta
from pathlib import Path

from agent.adapters import nowcasts_d153 as NC
from agent.agents import specs as SP
from agent.agents.context import tools_for
from agent.agents.tools import ToolRegistry
from agent.daily.bundle import TOOL_CATALOG, _apply_free


class RoleToolsInCatalog(unittest.TestCase):
    def test_daily_role_allowed_tools_exist_in_daily_catalog(self):
        missing = {}
        for role in SP.DAILY:
            unknown = set(SP.load(role)["allowed_tools"]) - set(TOOL_CATALOG)
            if unknown:
                missing[role] = sorted(unknown)
        self.assertEqual(missing, {})

    def test_equity_role_allowed_tools_exist_in_tool_registry(self):
        missing = {}
        for role in SP.ORDER:
            unknown = set(SP.load(role)["allowed_tools"]) - set(ToolRegistry.TOOLS)
            if unknown:
                missing[role] = sorted(unknown)
        self.assertEqual(missing, {})


class EmittedToolsCatalogued(unittest.TestCase):
    def test_insider_and_nowcast_outputs_are_in_catalog(self):
        with __import__("tempfile").TemporaryDirectory() as td:
            agg = Path(td) / "agg"
            agg.mkdir()
            (agg / "gdpnow.json").write_text(json.dumps({"vintages": [
                {"date": "2026-11-02", "quarter_end": "2026-12-31", "gdp": 3.2}]}))
            (agg / "cle_nowcast.json").write_text(json.dumps({"rows": []}))
            start = date(2025, 1, 2)
            rows = [{"obs": (start + timedelta(days=i)).isoformat(),
                     "buy_issuers": 10 + i % 7, "sell_issuers": 8} for i in range(280)]
            (agg / "sec_insider.json").write_text(json.dumps({"rows": rows}))
            _block, outs, _gaps = NC.build("2026-11-10T08:00:00+00:00", cache=Path(td))
            tools = {o["tool"] for o in outs}
            self.assertIn("nowcast", tools)
            self.assertIn("insider", tools)
            _o, _ev, cat = _apply_free({"extra_outputs": outs}, "2026-11-10T08:00:00+00:00")
            missing = tools - set(TOOL_CATALOG) - set(cat)
            self.assertEqual(missing, set(), missing)
            tools_for({"kind": "precomputed", "tool_catalog": {**TOOL_CATALOG, **cat},
                       "tool_outputs": outs})


if __name__ == "__main__":
    unittest.main()
