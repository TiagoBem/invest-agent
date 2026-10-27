import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent.common import config, settings


class Settings(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name) / "env"
        self.p.write_text("# c\nSEC_CONTACT_EMAIL=unittest@mail.org\nALPHAVANTAGE_API_KEY='ut-key1'\n")
        os.chmod(self.p, 0o600)

    def tearDown(self):
        self.d.cleanup()

    def test_precedence_process_env_wins(self):
        with mock.patch.dict(os.environ, {"SEC_CONTACT_EMAIL": "unittest-other@mail.org"}, clear=False):
            self.assertEqual(settings.get("SEC_CONTACT_EMAIL", self.p), ("unittest-other@mail.org", "process_env"))
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(settings.get("SEC_CONTACT_EMAIL", self.p), ("unittest@mail.org", "box_env_file"))
            self.assertEqual(settings.get("ALPHAVANTAGE_API_KEY", self.p)[0], "ut-key1")
            self.assertEqual(settings.get("NOPE", self.p), (None, "unset"))

    def test_load_exports_and_sec_ua(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(config.sec_contact_email())
            o = settings.load(p=self.p)
            self.assertEqual(o["SEC_CONTACT_EMAIL"], "box_env_file")
            self.assertIn("unittest@mail.org", config.user_agent("https://data.sec.gov/x"))
            self.assertNotIn("unittest", repr(settings.describe(p=self.p)))

    def test_insecure_file_refused(self):
        os.chmod(self.p, 0o644)
        with self.assertRaises(settings.InsecureSettingsFile):
            settings.read_file(self.p)

    def test_missing_file(self):
        self.assertEqual(settings.read_file(Path(self.d.name) / "none"), {})

    def test_daily_path_does_not_load_box_file(self):
        # D-115: only agent/cli.py may reach settings, and only via maybe_load_box_env()
        # (INVEST_AGENT_DAILY_BOX_ENV=1). agent/daily/* and the wrapper never import it.
        root = Path(__file__).resolve().parents[1]
        for f in list((root / "agent" / "daily").glob("*.py")) + [root / "scripts" / "daily_routine.sh"]:
            self.assertNotIn("settings", f.read_text().replace("SETTINGS", ""), f"{f} must not load box settings")
        cli = (root / "agent" / "cli.py").read_text()
        self.assertEqual(cli.count("from .common import settings"), 1)
        self.assertIn('INVEST_AGENT_DAILY_BOX_ENV") != "1"', cli)

    def test_automation_env_path_prefers_box_then_override(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(settings, "BOX_ENV_PATH", self.p):
            self.assertEqual(settings.automation_env_path(), self.p)
        other = Path(self.d.name) / "other.env"
        other.write_text("SEC_CONTACT_EMAIL=unittest-other@mail.org\n")
        os.chmod(other, 0o600)
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ENV_FILE": str(other)}, clear=True), mock.patch.object(settings, "BOX_ENV_PATH", self.p):
            self.assertEqual(settings.automation_env_path(), other)
