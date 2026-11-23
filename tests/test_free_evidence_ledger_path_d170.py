"""D-170: free_evidence.ledger_path falls back to the repo broker ledger in a rehearsal base without AttributeError."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent.broker import ledger as broker_ledger
from agent.daily import free_evidence


class LedgerPathFallback(unittest.TestCase):
    def test_rehearsal_base_without_local_ledger_uses_repo_default(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"INVEST_AGENT_DAILY_BOX_ENV": "1"}):
            got = free_evidence.ledger_path(Path(d))
            if broker_ledger.DEFAULT.exists():
                self.assertEqual(got, broker_ledger.DEFAULT)
            else:
                self.assertIsNone(got)

    def test_without_box_env_no_fallback(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INVEST_AGENT_DAILY_BOX_ENV", None)
            self.assertIsNone(free_evidence.ledger_path(Path(d)))


if __name__ == "__main__":
    unittest.main()
