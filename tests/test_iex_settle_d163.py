"""D-163: IEX HIST ensure_day + settlement of non-traded theses once the bar exists."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent.evaluation import bot_board as BB
from agent.prices import iex_hist as IH


class EnsureDay(unittest.TestCase):
    def test_ensure_day_reports_pending_when_unpublished(self):
        with mock.patch.object(IH, "bar_path", return_value=Path("/tmp/missing-iex-day.csv.gz")), \
             mock.patch.object(IH, "index", return_value={}), \
             mock.patch.object(IH, "available_days", return_value=["2026-11-06"]), \
             mock.patch.object(IH, "build_day") as built:
            doc = IH.ensure_day("2026-11-09", fetch=True)
        self.assertEqual(doc["status"], "pending")
        built.assert_not_called()

    def test_ensure_day_builds_when_published_and_missing(self):
        with mock.patch.object(IH, "bar_path", return_value=Path("/tmp/missing-iex-day.csv.gz")), \
             mock.patch.object(IH, "index", return_value={"20261109": []}), \
             mock.patch.object(IH, "available_days", return_value=["2026-11-09"]), \
             mock.patch.object(IH, "build_day") as built:
            doc = IH.ensure_day("2026-11-09", fetch=True)
        self.assertEqual(doc["status"], "built")
        built.assert_called_once()


class IexBarFetch(unittest.TestCase):
    def test_iex_bar_fetches_then_reads(self):
        bars = {"IEF": {"open": 91.5, "high": 91.8, "low": 91.4, "close": 91.7, "volume": 100}}
        with mock.patch.object(IH, "load_day", side_effect=[{}, bars]) as load, \
             mock.patch.object(IH, "ensure_day", return_value={"status": "built", "day": "2026-11-09"}) as ens:
            got = BB.iex_bar("2026-11-09", "IEF", fetch=True)
        self.assertEqual(got["close"], 91.7)
        ens.assert_called_once_with("2026-11-09", fetch=True)
        self.assertEqual(load.call_count, 2)

    def test_iex_bar_does_not_fetch_by_default(self):
        with mock.patch.object(IH, "load_day", return_value={}) as load, \
             mock.patch.object(IH, "ensure_day") as ens:
            self.assertIsNone(BB.iex_bar("2026-11-09", "IEF"))
        load.assert_called_once()
        ens.assert_not_called()


class SettleFromBar(unittest.TestCase):
    def test_non_traded_thesis_settles_when_bar_appears(self):
        # Minimal hash-chained forecast row; settle() only needs kind/fid/family/date/symbol/p/ref_p/direction.
        rec = {
            "kind": "forecast", "fid": "live:QNT-2026-11-09-r0-IEF-long:pre", "context": "live",
            "bot": "QNT", "family": "thesis_pre", "date": "2026-11-09", "symbol": "IEF",
            "direction": "long", "p": 0.53, "ref_p": 0.5054, "thesis_id": "QNT-2026-11-09-r0-IEF-long",
            "entry_hash": "0" * 64,
        }
        bar = {"open": 91.50, "high": 91.80, "low": 91.40, "close": 91.70, "volume": 200, "trades": 10}
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "debate" / "placar").mkdir(parents=True)
            # empty broker ledger so trade_outcome returns None
            (base / "studies" / "paper").mkdir(parents=True)
            (base / "studies" / "paper" / "broker_ALPACA-PAPER-001.jsonl").write_text("", encoding="utf-8")
            with mock.patch.object(BB, "read_ledger", return_value=[rec]), \
                 mock.patch.object(BB, "iex_bar", return_value=bar):
                out = BB.settle(base)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["kind"], "settle")
        self.assertEqual(out[0]["y"], 1)  # close 91.70 > open 91.50
        self.assertIn("IEX day bar", out[0]["source"])


if __name__ == "__main__":
    unittest.main()
