"""D-072 / D-115: the daily CLI loads SEC_CONTACT_EMAIL only when the box-env opt-in is set."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent import cli
from agent.common import config


class DailySecEnv(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name) / "env"
        self.p.write_text("SEC_CONTACT_EMAIL=unittest@mail.org\n")
        os.chmod(self.p, 0o600)

    def tearDown(self):
        self.d.cleanup()

    def test_default_off_keeps_pinned_behaviour(self):
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ENV_FILE": str(self.p)}, clear=True):
            self.assertEqual(cli.maybe_load_box_env(), "not_loaded")
            self.assertIsNone(config.sec_contact_email())
            self.assertTrue(config.sec_status().startswith("blocked_config"))

    def test_opt_in_loads_from_box_file(self):
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ENV_FILE": str(self.p), "INVEST_AGENT_DAILY_BOX_ENV": "1"}, clear=True):
            self.assertEqual(cli.maybe_load_box_env(), "box_env_file")
            self.assertEqual(config.sec_status(), "configured")

    def test_process_env_wins_and_insecure_refused(self):
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ENV_FILE": str(self.p), "INVEST_AGENT_DAILY_BOX_ENV": "1",
                                          "SEC_CONTACT_EMAIL": "unittest-other@mail.org"}, clear=True):
            self.assertEqual(cli.maybe_load_box_env(), "process_env")
        os.chmod(self.p, 0o644)
        with mock.patch.dict(os.environ, {"INVEST_AGENT_ENV_FILE": str(self.p), "INVEST_AGENT_DAILY_BOX_ENV": "1"}, clear=True):
            self.assertEqual(cli.maybe_load_box_env(), "refused_insecure_file")
            self.assertIsNone(config.sec_contact_email())

    def test_opt_in_uses_home_box_path_when_present(self):
        with mock.patch.dict(os.environ, {"INVEST_AGENT_DAILY_BOX_ENV": "1"}, clear=True), \
                mock.patch("agent.common.settings.BOX_ENV_PATH", self.p):
            self.assertEqual(cli.maybe_load_box_env(), "box_env_file")
            self.assertEqual(config.sec_contact_email(), "unittest@mail.org")


if __name__ == "__main__":
    unittest.main()
